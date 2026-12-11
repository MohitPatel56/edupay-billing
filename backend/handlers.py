"""REST API handlers for all EduPay Billing modules."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from backend.db import (
    dec,
    generate_receipt_no,
    get_connection,
    log_audit,
    recompute_assignment_statuses,
    transaction,
)
from backend.pdf_export import (
    generate_csv_bytes,
    generate_excel_bytes,
    generate_receipt_pdf,
    generate_report_pdf,
)
from backend.security import create_jwt, hash_password, verify_password
from backend.validators import (
    ValidationError,
    optional_str,
    require_date,
    require_email,
    require_enum,
    require_int,
    require_phone,
    require_positive_decimal,
    require_str,
)


class HttpError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


ADMIN_ROLES = ("Super Admin", "Admin")
COLLECTOR_ROLES = ("Super Admin", "Admin", "Accountant")


def require_role(user: Dict[str, Any], allowed: Tuple[str, ...]) -> None:
    if user.get("role") not in allowed:
        raise HttpError(403, "You do not have permission to perform this action.")


def _get_school_settings(conn: sqlite3.Connection) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM school_settings WHERE id = 1").fetchone()
    if not row:
        return {
            "school_name": "EduPay Academy & Public School",
            "school_address": "42 Knowledge Park, Ahmedabad",
            "school_phone": "+91 79 2640 8821",
            "school_email": "billing@edupay.edu",
            "academic_year": "2026-27",
            "currency_symbol": "₹",
            "receipt_prefix": "EDU-RCPT",
        }
    return dict(row)


def _student_fee_summary(conn: sqlite3.Connection, student_id: int) -> Dict[str, Any]:
    rows = conn.execute(
        """
        SELECT
            sfa.id,
            sfa.fee_structure_id,
            sfa.total_amount,
            sfa.academic_year,
            sfa.due_date,
            sfa.status,
            fc.id AS fee_category_id,
            fc.category_name,
            fs.frequency,
            COALESCE(SUM(CASE WHEN p.status = 'Completed' THEN pa.amount_allocated ELSE 0 END), 0) AS paid_amount
        FROM student_fee_assignments sfa
        JOIN fee_structures fs ON fs.id = sfa.fee_structure_id
        JOIN fee_categories fc ON fc.id = fs.fee_category_id
        LEFT JOIN payment_allocations pa ON pa.student_fee_assignment_id = sfa.id
        LEFT JOIN payments p ON p.id = pa.payment_id
        WHERE sfa.student_id = ?
        GROUP BY sfa.id
        ORDER BY sfa.due_date ASC, fc.category_name ASC
        """,
        (student_id,),
    ).fetchall()

    assignments = []
    total_fees = Decimal("0.00")
    total_paid = Decimal("0.00")
    for r in rows:
        tot = dec(r["total_amount"])
        paid = dec(r["paid_amount"])
        pending = max(Decimal("0.00"), tot - paid)
        total_fees += tot
        total_paid += paid
        item = dict(r)
        item["total_amount"] = float(tot)
        item["paid_amount"] = float(paid)
        item["pending_amount"] = float(pending)
        assignments.append(item)

    remaining = max(Decimal("0.00"), total_fees - total_paid)
    return {
        "total_fees": float(total_fees),
        "paid_amount": float(total_paid),
        "remaining_balance": float(remaining),
        "assignments": assignments,
    }


def _build_receipt_payload(conn: sqlite3.Connection, payment_id: int) -> Dict[str, Any]:
    payment = conn.execute(
        """
        SELECT
            p.*,
            s.admission_no,
            s.name AS student_name,
            s.father_name,
            s.phone AS student_phone,
            c.class_name,
            sec.section_name,
            u.name AS received_by_name
        FROM payments p
        JOIN students s ON s.id = p.student_id
        JOIN classes c ON c.id = s.class_id
        JOIN sections sec ON sec.id = s.section_id
        JOIN users u ON u.id = p.received_by
        WHERE p.id = ?
        """,
        (payment_id,),
    ).fetchone()
    if not payment:
        raise HttpError(404, "Receipt not found.")

    alloc_rows = conn.execute(
        """
        SELECT
            pa.amount_allocated,
            sfa.id AS assignment_id,
            sfa.total_amount AS assignment_total,
            sfa.due_date,
            fc.category_name,
            fs.frequency
        FROM payment_allocations pa
        JOIN student_fee_assignments sfa ON sfa.id = pa.student_fee_assignment_id
        JOIN fee_structures fs ON fs.id = sfa.fee_structure_id
        JOIN fee_categories fc ON fc.id = fs.fee_category_id
        WHERE pa.payment_id = ?
        ORDER BY sfa.due_date ASC
        """,
        (payment_id,),
    ).fetchall()

    summary = _student_fee_summary(conn, payment["student_id"])
    total_fees = dec(summary["total_fees"])
    total_paid_now_and_before = dec(summary["paid_amount"])
    current_amount = dec(payment["total_amount"])

    # Previously paid excludes this payment if it is Completed (and all payments after it if viewing older receipt)
    prev_row = conn.execute(
        """
        SELECT COALESCE(SUM(total_amount), 0) AS prev_sum
        FROM payments
        WHERE student_id = ?
          AND status = 'Completed'
          AND (payment_date < ? OR (payment_date = ? AND id < ?))
        """,
        (payment["student_id"], payment["payment_date"], payment["payment_date"], payment["id"]),
    ).fetchone()
    previously_paid = dec(prev_row["prev_sum"])
    if payment["status"] == "Completed":
        paid_up_to_this = previously_paid + current_amount
    else:
        paid_up_to_this = previously_paid

    remaining_after = max(Decimal("0.00"), total_fees - total_paid_now_and_before)

    data = dict(payment)
    data["total_amount"] = float(current_amount)
    data["student_total_fees"] = float(total_fees)
    data["previously_paid"] = float(previously_paid)
    data["paid_including_this"] = float(paid_up_to_this)
    data["remaining_balance"] = float(remaining_after)
    data["allocations"] = [
        {
            "assignment_id": r["assignment_id"],
            "category_name": r["category_name"],
            "frequency": r["frequency"],
            "due_date": r["due_date"],
            "assignment_total": float(dec(r["assignment_total"])),
            "amount_allocated": float(dec(r["amount_allocated"])),
        }
        for r in alloc_rows
    ]
    data["school"] = _get_school_settings(conn)
    return data


# ---------------------------------------------------------------------------
# AUTHENTICATION
# ---------------------------------------------------------------------------
def handle_login(body: Dict[str, Any]) -> Dict[str, Any]:
    email = require_email(body, "email")
    password = require_str(body, "password", "Password", min_len=1, max_len=128)
    remember = bool(body.get("remember", False))

    conn = get_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE lower(email) = ?", (email,)).fetchone()
        if not user or not verify_password(password, user["password_hash"]):
            raise HttpError(401, "Invalid email or password.")
        if user["status"] != "Active":
            raise HttpError(403, "This user account is inactive. Contact an administrator.")

        hours = 168 if remember else None
        token = create_jwt(user["id"], user["email"], user["name"], user["role"], expiry_hours=hours)

        with transaction(conn):
            log_audit(conn, user["id"], "LOGIN", "users", user["id"], f"User {user['email']} logged in.")

        return {
            "token": token,
            "user": {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"],
                "role": user["role"],
                "status": user["status"],
            },
            "settings": _get_school_settings(conn),
        }
    finally:
        conn.close()


def handle_logout(user: Dict[str, Any]) -> Dict[str, Any]:
    conn = get_connection()
    try:
        with transaction(conn):
            log_audit(conn, user["id"], "LOGOUT", "users", user["id"], f"User {user['email']} logged out.")
        return {"message": "Logged out successfully."}
    finally:
        conn.close()


def handle_me(user: Dict[str, Any]) -> Dict[str, Any]:
    conn = get_connection()
    try:
        db_user = conn.execute(
            "SELECT id, name, email, role, status, created_at FROM users WHERE id = ?",
            (user["id"],),
        ).fetchone()
        if not db_user:
            raise HttpError(401, "User session is no longer valid.")
        return {
            "user": dict(db_user),
            "settings": _get_school_settings(conn),
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# DASHBOARD & GLOBAL SEARCH
# ---------------------------------------------------------------------------
def handle_dashboard() -> Dict[str, Any]:
    conn = get_connection()
    try:
        today_str = date.today().isoformat()
        total_students = conn.execute("SELECT COUNT(*) AS c FROM students WHERE status = 'Active'").fetchone()["c"]

        collected_row = conn.execute(
            "SELECT COALESCE(SUM(total_amount), 0) AS total, COUNT(*) AS tx_count FROM payments WHERE status = 'Completed'"
        ).fetchone()
        total_collected = dec(collected_row["total"])
        total_transactions = collected_row["tx_count"]

        todays_row = conn.execute(
            "SELECT COALESCE(SUM(total_amount), 0) AS total FROM payments WHERE status = 'Completed' AND payment_date = ?",
            (today_str,),
        ).fetchone()
        todays_collection = dec(todays_row["total"])

        billed_row = conn.execute(
            """
            SELECT COALESCE(SUM(sfa.total_amount), 0) AS total_billed
            FROM student_fee_assignments sfa
            JOIN students s ON s.id = sfa.student_id
            WHERE s.status = 'Active'
            """
        ).fetchone()
        total_billed = dec(billed_row["total_billed"])
        total_pending = max(Decimal("0.00"), total_billed - total_collected)

        # Students with pending payments & breakdown for Paid vs Unpaid donut
        student_balances = conn.execute(
            """
            SELECT
                s.id,
                COALESCE(SUM(sfa.total_amount), 0) AS billed,
                COALESCE((
                    SELECT SUM(p.total_amount) FROM payments p
                    WHERE p.student_id = s.id AND p.status = 'Completed'
                ), 0) AS paid,
                MAX(CASE WHEN sfa.status = 'Overdue' THEN 1 ELSE 0 END) AS has_overdue
            FROM students s
            LEFT JOIN student_fee_assignments sfa ON sfa.student_id = s.id
            WHERE s.status = 'Active'
            GROUP BY s.id
            """
        ).fetchall()

        students_with_pending = 0
        paid_count = 0
        partial_count = 0
        unpaid_count = 0
        overdue_count = 0
        for sb in student_balances:
            billed = dec(sb["billed"])
            paid = dec(sb["paid"])
            if billed <= Decimal("0.00"):
                continue
            if paid >= billed:
                paid_count += 1
            else:
                students_with_pending += 1
                if sb["has_overdue"]:
                    overdue_count += 1
                elif paid > Decimal("0.00"):
                    partial_count += 1
                else:
                    unpaid_count += 1

        # Monthly collection & trend (last 8 months)
        month_rows = conn.execute(
            """
            SELECT
                strftime('%Y-%m', payment_date) AS ym,
                COALESCE(SUM(total_amount), 0) AS total,
                COUNT(*) AS cnt
            FROM payments
            WHERE status = 'Completed'
            GROUP BY ym
            ORDER BY ym ASC
            """
        ).fetchall()
        month_map = {r["ym"]: (float(dec(r["total"])), r["cnt"]) for r in month_rows}

        monthly_series = []
        cur_y, cur_m = date.today().year, date.today().month
        months_list = []
        for i in range(7, -1, -1):
            y = cur_y
            m = cur_m - i
            while m <= 0:
                m += 12
                y -= 1
            months_list.append((y, m))
        month_names = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        for y, m in months_list:
            key = f"{y}-{m:02d}"
            amt, cnt = month_map.get(key, (0.0, 0))
            monthly_series.append({"month": key, "label": f"{month_names[m]} {str(y)[2:]}", "amount": amt, "count": cnt})

        # Class-wise collection
        class_rows = conn.execute(
            """
            SELECT
                c.class_name,
                COALESCE(SUM(sfa.total_amount), 0) AS billed,
                COALESCE(SUM(alloc.paid), 0) AS collected
            FROM classes c
            LEFT JOIN students s ON s.class_id = c.id AND s.status = 'Active'
            LEFT JOIN student_fee_assignments sfa ON sfa.student_id = s.id
            LEFT JOIN (
                SELECT pa.student_fee_assignment_id, SUM(pa.amount_allocated) AS paid
                FROM payment_allocations pa
                JOIN payments p ON p.id = pa.payment_id
                WHERE p.status = 'Completed'
                GROUP BY pa.student_fee_assignment_id
            ) alloc ON alloc.student_fee_assignment_id = sfa.id
            GROUP BY c.id
            ORDER BY c.sort_order ASC, c.id ASC
            """
        ).fetchall()
        class_wise = []
        for cr in class_rows:
            b = dec(cr["billed"])
            col = dec(cr["collected"])
            class_wise.append(
                {
                    "class_name": cr["class_name"],
                    "billed": float(b),
                    "collected": float(col),
                    "pending": float(max(Decimal("0.00"), b - col)),
                }
            )

        # Recent payment transactions
        recent_tx = [
            dict(r)
            for r in conn.execute(
                """
                SELECT p.id, p.receipt_no, p.payment_date, p.total_amount, p.payment_method, p.status,
                       s.id AS student_id, s.name AS student_name, s.admission_no, c.class_name
                FROM payments p
                JOIN students s ON s.id = p.student_id
                JOIN classes c ON c.id = s.class_id
                ORDER BY p.payment_date DESC, p.id DESC
                LIMIT 6
                """
            ).fetchall()
        ]
        for tx in recent_tx:
            tx["total_amount"] = float(dec(tx["total_amount"]))

        # Recently registered students
        recent_students = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.id, s.admission_no, s.name, s.admission_date, s.status, c.class_name, sec.section_name
                FROM students s
                JOIN classes c ON c.id = s.class_id
                JOIN sections sec ON sec.id = s.section_id
                ORDER BY s.admission_date DESC, s.id DESC
                LIMIT 6
                """
            ).fetchall()
        ]

        # Upcoming / Overdue fee due dates
        upcoming_dues = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    sfa.id, sfa.due_date, sfa.total_amount, sfa.status,
                    s.id AS student_id, s.name AS student_name, s.admission_no,
                    c.class_name, fc.category_name,
                    COALESCE(SUM(CASE WHEN p.status = 'Completed' THEN pa.amount_allocated ELSE 0 END), 0) AS paid_amount
                FROM student_fee_assignments sfa
                JOIN students s ON s.id = sfa.student_id
                JOIN classes c ON c.id = s.class_id
                JOIN fee_structures fs ON fs.id = sfa.fee_structure_id
                JOIN fee_categories fc ON fc.id = fs.fee_category_id
                LEFT JOIN payment_allocations pa ON pa.student_fee_assignment_id = sfa.id
                LEFT JOIN payments p ON p.id = pa.payment_id
                WHERE sfa.status != 'Paid' AND s.status = 'Active'
                GROUP BY sfa.id
                ORDER BY sfa.due_date ASC
                LIMIT 6
                """
            ).fetchall()
        ]
        for ud in upcoming_dues:
            tot = dec(ud["total_amount"])
            paid = dec(ud["paid_amount"])
            ud["total_amount"] = float(tot)
            ud["pending_amount"] = float(max(Decimal("0.00"), tot - paid))

        return {
            "stats": {
                "total_students": total_students,
                "total_collected": float(total_collected),
                "total_pending": float(total_pending),
                "total_transactions": total_transactions,
                "students_with_pending": students_with_pending,
                "todays_collection": float(todays_collection),
                "overdue_students": overdue_count,
                "total_billed": float(total_billed),
            },
            "charts": {
                "monthly_collection": monthly_series,
                "paid_vs_unpaid": {
                    "paid": paid_count,
                    "partially_paid": partial_count,
                    "unpaid": unpaid_count,
                    "overdue": overdue_count,
                },
                "class_wise_collection": class_wise,
                "revenue_trends": monthly_series,
            },
            "recent_transactions": recent_tx,
            "recent_students": recent_students,
            "upcoming_dues": upcoming_dues,
        }
    finally:
        conn.close()


def handle_global_search(query_params: Dict[str, List[str]]) -> Dict[str, Any]:
    q = (query_params.get("q", [""])[0] or "").strip()
    if not q:
        return {"students": [], "receipts": []}
    like = f"%{q}%"
    conn = get_connection()
    try:
        students = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.id, s.admission_no, s.name, c.class_name, sec.section_name, s.status
                FROM students s
                JOIN classes c ON c.id = s.class_id
                JOIN sections sec ON sec.id = s.section_id
                WHERE s.name LIKE ? OR s.admission_no LIKE ? OR s.phone LIKE ?
                ORDER BY s.name ASC
                LIMIT 6
                """,
                (like, like, like),
            ).fetchall()
        ]
        receipts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT p.id, p.receipt_no, p.payment_date, p.total_amount, s.name AS student_name, s.admission_no
                FROM payments p
                JOIN students s ON s.id = p.student_id
                WHERE p.receipt_no LIKE ? OR s.name LIKE ? OR s.admission_no LIKE ?
                ORDER BY p.id DESC
                LIMIT 6
                """,
                (like, like, like),
            ).fetchall()
        ]
        for r in receipts:
            r["total_amount"] = float(dec(r["total_amount"]))
        return {"students": students, "receipts": receipts}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# STUDENTS
# ---------------------------------------------------------------------------
def handle_list_students(query_params: Dict[str, List[str]]) -> Dict[str, Any]:
    search = (query_params.get("search", [""])[0] or "").strip()
    class_id = query_params.get("class_id", [""])[0].strip()
    section_id = query_params.get("section_id", [""])[0].strip()
    status = query_params.get("status", [""])[0].strip()
    sort_by = query_params.get("sort_by", ["id"])[0].strip()
    sort_dir = query_params.get("sort_dir", ["desc"])[0].strip().lower()
    page = max(1, int(query_params.get("page", ["1"])[0] or 1))
    limit = min(100, max(1, int(query_params.get("limit", ["12"])[0] or 12)))

    sort_columns = {
        "id": "s.id",
        "name": "s.name",
        "admission_no": "s.admission_no",
        "admission_date": "s.admission_date",
        "class_name": "c.sort_order",
        "status": "s.status",
    }
    order_col = sort_columns.get(sort_by, "s.id")
    order_dir = "ASC" if sort_dir == "asc" else "DESC"

    clauses = ["1=1"]
    params: List[Any] = []
    if search:
        like = f"%{search}%"
        clauses.append("(s.name LIKE ? OR s.admission_no LIKE ? OR s.phone LIKE ? OR s.father_name LIKE ?)")
        params.extend([like, like, like, like])
    if class_id:
        clauses.append("s.class_id = ?")
        params.append(int(class_id))
    if section_id:
        clauses.append("s.section_id = ?")
        params.append(int(section_id))
    if status:
        clauses.append("s.status = ?")
        params.append(status)

    where_sql = " AND ".join(clauses)
    offset = (page - 1) * limit

    conn = get_connection()
    try:
        total_row = conn.execute(
            f"SELECT COUNT(*) AS total FROM students s WHERE {where_sql}",
            tuple(params),
        ).fetchone()
        total = total_row["total"]

        rows = conn.execute(
            f"""
            SELECT
                s.*,
                c.class_name,
                sec.section_name,
                COALESCE((SELECT SUM(sfa.total_amount) FROM student_fee_assignments sfa WHERE sfa.student_id = s.id), 0) AS total_fees,
                COALESCE((SELECT SUM(p.total_amount) FROM payments p WHERE p.student_id = s.id AND p.status = 'Completed'), 0) AS paid_amount
            FROM students s
            JOIN classes c ON c.id = s.class_id
            JOIN sections sec ON sec.id = s.section_id
            WHERE {where_sql}
            ORDER BY {order_col} {order_dir}, s.id DESC
            LIMIT ? OFFSET ?
            """,
            tuple(params) + (limit, offset),
        ).fetchall()

        items = []
        for r in rows:
            item = dict(r)
            tf = dec(item["total_fees"])
            pa = dec(item["paid_amount"])
            item["total_fees"] = float(tf)
            item["paid_amount"] = float(pa)
            item["pending_balance"] = float(max(Decimal("0.00"), tf - pa))
            items.append(item)

        return {
            "items": items,
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": max(1, (total + limit - 1) // limit),
        }
    finally:
        conn.close()


def handle_get_student(student_id: int) -> Dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT s.*, c.class_name, sec.section_name
            FROM students s
            JOIN classes c ON c.id = s.class_id
            JOIN sections sec ON sec.id = s.section_id
            WHERE s.id = ?
            """,
            (student_id,),
        ).fetchone()
        if not row:
            raise HttpError(404, "Student not found.")

        summary = _student_fee_summary(conn, student_id)
        payments = [
            dict(p)
            for p in conn.execute(
                """
                SELECT p.*, u.name AS received_by_name
                FROM payments p
                JOIN users u ON u.id = p.received_by
                WHERE p.student_id = ?
                ORDER BY p.payment_date DESC, p.id DESC
                """,
                (student_id,),
            ).fetchall()
        ]
        for p in payments:
            p["total_amount"] = float(dec(p["total_amount"]))

        return {
            "student": dict(row),
            "fee_summary": summary,
            "payments": payments,
        }
    finally:
        conn.close()


def handle_create_student(user: Dict[str, Any], body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    admission_no = require_str(body, "admission_no", "Admission Number", min_len=2, max_len=40).upper()
    name = require_str(body, "name", "Full Name", min_len=2, max_len=140)
    father_name = require_str(body, "father_name", "Father's Name", min_len=2, max_len=140)
    mother_name = require_str(body, "mother_name", "Mother's Name", min_len=2, max_len=140)
    gender = require_enum(body, "gender", ("Male", "Female", "Other"), "Gender")
    dob = require_date(body, "dob", "Date of Birth")
    phone = require_phone(body, "phone")
    email = require_email(body, "email", required=False)
    address = require_str(body, "address", "Address", min_len=3, max_len=500)
    class_id = require_int(body, "class_id", "Class")
    section_id = require_int(body, "section_id", "Section")
    admission_date = require_date(body, "admission_date", "Admission Date")
    status = require_enum(body, "status", ("Active", "Inactive"), "Status") if body.get("status") else "Active"
    auto_assign_fees = bool(body.get("auto_assign_fees", True))

    conn = get_connection()
    try:
        if conn.execute("SELECT 1 FROM students WHERE admission_no = ?", (admission_no,)).fetchone():
            raise HttpError(409, f"Admission Number '{admission_no}' already exists.")
        sec = conn.execute(
            "SELECT id, class_id FROM sections WHERE id = ? AND class_id = ?",
            (section_id, class_id),
        ).fetchone()
        if not sec:
            raise ValidationError("Selected section does not belong to the selected class.")

        with transaction(conn):
            cur = conn.execute(
                """
                INSERT INTO students (
                    admission_no, name, father_name, mother_name, gender, dob,
                    phone, email, address, class_id, section_id, admission_date, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    admission_no, name, father_name, mother_name, gender, dob,
                    phone, email, address, class_id, section_id, admission_date, status,
                ),
            )
            sid = cur.lastrowid

            if auto_assign_fees:
                settings = _get_school_settings(conn)
                structs = conn.execute(
                    "SELECT id, amount, academic_year, due_date FROM fee_structures WHERE class_id = ? AND academic_year = ?",
                    (class_id, settings["academic_year"]),
                ).fetchall()
                for fs in structs:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO student_fee_assignments (
                            student_id, fee_structure_id, total_amount, academic_year, due_date, status
                        ) VALUES (?, ?, ?, ?, ?, 'Unpaid')
                        """,
                        (sid, fs["id"], str(dec(fs["amount"])), fs["academic_year"], fs["due_date"]),
                    )
                recompute_assignment_statuses(conn, sid)

            log_audit(conn, user["id"], "STUDENT_CREATED", "students", sid, f"Created student {name} ({admission_no}).")

        return handle_get_student(sid)
    finally:
        conn.close()


def handle_update_student(user: Dict[str, Any], student_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not existing:
            raise HttpError(404, "Student not found.")

        admission_no = require_str(body, "admission_no", "Admission Number", min_len=2, max_len=40).upper()
        name = require_str(body, "name", "Full Name", min_len=2, max_len=140)
        father_name = require_str(body, "father_name", "Father's Name", min_len=2, max_len=140)
        mother_name = require_str(body, "mother_name", "Mother's Name", min_len=2, max_len=140)
        gender = require_enum(body, "gender", ("Male", "Female", "Other"), "Gender")
        dob = require_date(body, "dob", "Date of Birth")
        phone = require_phone(body, "phone")
        email = require_email(body, "email", required=False)
        address = require_str(body, "address", "Address", min_len=3, max_len=500)
        class_id = require_int(body, "class_id", "Class")
        section_id = require_int(body, "section_id", "Section")
        admission_date = require_date(body, "admission_date", "Admission Date")
        status = require_enum(body, "status", ("Active", "Inactive"), "Status")

        dup = conn.execute(
            "SELECT 1 FROM students WHERE admission_no = ? AND id != ?",
            (admission_no, student_id),
        ).fetchone()
        if dup:
            raise HttpError(409, f"Admission Number '{admission_no}' is already assigned to another student.")

        sec = conn.execute(
            "SELECT 1 FROM sections WHERE id = ? AND class_id = ?",
            (section_id, class_id),
        ).fetchone()
        if not sec:
            raise ValidationError("Selected section does not belong to the selected class.")

        with transaction(conn):
            conn.execute(
                """
                UPDATE students SET
                    admission_no = ?, name = ?, father_name = ?, mother_name = ?,
                    gender = ?, dob = ?, phone = ?, email = ?, address = ?,
                    class_id = ?, section_id = ?, admission_date = ?, status = ?
                WHERE id = ?
                """,
                (
                    admission_no, name, father_name, mother_name,
                    gender, dob, phone, email, address,
                    class_id, section_id, admission_date, status, student_id,
                ),
            )
            log_audit(conn, user["id"], "STUDENT_UPDATED", "students", student_id, f"Updated student {name} ({admission_no}).")

        return handle_get_student(student_id)
    finally:
        conn.close()


def handle_delete_student(user: Dict[str, Any], student_id: int) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    conn = get_connection()
    try:
        student = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not student:
            raise HttpError(404, "Student not found.")

        pay_cnt = conn.execute("SELECT COUNT(*) AS c FROM payments WHERE student_id = ?", (student_id,)).fetchone()["c"]
        if pay_cnt > 0:
            raise HttpError(
                409,
                "Cannot permanently delete a student with financial payment records. Mark the student Inactive instead.",
            )

        with transaction(conn):
            conn.execute("DELETE FROM student_fee_assignments WHERE student_id = ?", (student_id,))
            conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
            log_audit(
                conn,
                user["id"],
                "STUDENT_DELETED",
                "students",
                student_id,
                f"Deleted student {student['name']} ({student['admission_no']}).",
            )
        return {"message": f"Student {student['name']} deleted successfully."}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CLASSES & SECTIONS
# ---------------------------------------------------------------------------
def handle_list_classes() -> Dict[str, Any]:
    conn = get_connection()
    try:
        classes = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    c.*,
                    (SELECT COUNT(*) FROM students s WHERE s.class_id = c.id AND s.status = 'Active') AS student_count,
                    COALESCE((SELECT SUM(fs.amount) FROM fee_structures fs WHERE fs.class_id = c.id), 0) AS total_fee
                FROM classes c
                ORDER BY c.sort_order ASC, c.id ASC
                """
            ).fetchall()
        ]
        sections = [
            dict(s)
            for s in conn.execute(
                """
                SELECT sec.*, (SELECT COUNT(*) FROM students s WHERE s.section_id = sec.id) AS student_count
                FROM sections sec
                ORDER BY sec.section_name ASC
                """
            ).fetchall()
        ]
        sec_by_class: Dict[int, List[Dict[str, Any]]] = {}
        for sec in sections:
            sec_by_class.setdefault(sec["class_id"], []).append(sec)

        for c in classes:
            c["total_fee"] = float(dec(c["total_fee"]))
            c["sections"] = sec_by_class.get(c["id"], [])
        return {"items": classes}
    finally:
        conn.close()


def handle_create_class(user: Dict[str, Any], body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    class_name = require_str(body, "class_name", "Class Name", min_len=1, max_len=60)
    sort_order = int(body.get("sort_order") or 0)
    raw_sections = body.get("sections") or ["A"]
    if isinstance(raw_sections, str):
        raw_sections = [s.strip() for s in raw_sections.split(",") if s.strip()]
    sections = [str(s).strip().upper()[:30] for s in raw_sections if str(s).strip()] or ["A"]

    conn = get_connection()
    try:
        if conn.execute("SELECT 1 FROM classes WHERE lower(class_name) = lower(?)", (class_name,)).fetchone():
            raise HttpError(409, f"Class '{class_name}' already exists.")

        with transaction(conn):
            if sort_order == 0:
                max_order = conn.execute("SELECT COALESCE(MAX(sort_order), 0) AS m FROM classes").fetchone()["m"]
                sort_order = int(max_order) + 1
            cur = conn.execute(
                "INSERT INTO classes (class_name, sort_order) VALUES (?, ?)",
                (class_name, sort_order),
            )
            cid = cur.lastrowid
            for sec_name in dict.fromkeys(sections):
                conn.execute(
                    "INSERT INTO sections (section_name, class_id) VALUES (?, ?)",
                    (sec_name, cid),
                )
            log_audit(conn, user["id"], "CLASS_CREATED", "classes", cid, f"Created class {class_name} with sections {sections}.")
        return handle_list_classes()
    finally:
        conn.close()


def handle_update_class(user: Dict[str, Any], class_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    class_name = require_str(body, "class_name", "Class Name", min_len=1, max_len=60)
    sort_order = int(body.get("sort_order") or 0)

    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
        if not existing:
            raise HttpError(404, "Class not found.")
        dup = conn.execute(
            "SELECT 1 FROM classes WHERE lower(class_name) = lower(?) AND id != ?",
            (class_name, class_id),
        ).fetchone()
        if dup:
            raise HttpError(409, f"Class '{class_name}' already exists.")

        with transaction(conn):
            conn.execute(
                "UPDATE classes SET class_name = ?, sort_order = ? WHERE id = ?",
                (class_name, sort_order or existing["sort_order"], class_id),
            )
            log_audit(conn, user["id"], "CLASS_UPDATED", "classes", class_id, f"Updated class to {class_name}.")
        return handle_list_classes()
    finally:
        conn.close()


def handle_delete_class(user: Dict[str, Any], class_id: int) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    conn = get_connection()
    try:
        cls = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
        if not cls:
            raise HttpError(404, "Class not found.")
        stu_cnt = conn.execute("SELECT COUNT(*) AS c FROM students WHERE class_id = ?", (class_id,)).fetchone()["c"]
        if stu_cnt > 0:
            raise HttpError(409, f"Cannot delete '{cls['class_name']}' because {stu_cnt} student(s) are enrolled in it.")
        fs_cnt = conn.execute("SELECT COUNT(*) AS c FROM fee_structures WHERE class_id = ?", (class_id,)).fetchone()["c"]
        if fs_cnt > 0:
            raise HttpError(409, f"Cannot delete '{cls['class_name']}' because fee structures are attached to it.")

        with transaction(conn):
            conn.execute("DELETE FROM sections WHERE class_id = ?", (class_id,))
            conn.execute("DELETE FROM classes WHERE id = ?", (class_id,))
            log_audit(conn, user["id"], "CLASS_DELETED", "classes", class_id, f"Deleted class {cls['class_name']}.")
        return {"message": f"Class '{cls['class_name']}' deleted."}
    finally:
        conn.close()


def handle_add_section(user: Dict[str, Any], class_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    section_name = require_str(body, "section_name", "Section Name", min_len=1, max_len=30).upper()
    conn = get_connection()
    try:
        if not conn.execute("SELECT 1 FROM classes WHERE id = ?", (class_id,)).fetchone():
            raise HttpError(404, "Class not found.")
        if conn.execute(
            "SELECT 1 FROM sections WHERE class_id = ? AND upper(section_name) = ?",
            (class_id, section_name),
        ).fetchone():
            raise HttpError(409, f"Section '{section_name}' already exists in this class.")
        with transaction(conn):
            cur = conn.execute(
                "INSERT INTO sections (section_name, class_id) VALUES (?, ?)",
                (section_name, class_id),
            )
            log_audit(conn, user["id"], "SECTION_CREATED", "sections", cur.lastrowid, f"Added section {section_name} to class #{class_id}.")
        return handle_list_classes()
    finally:
        conn.close()


def handle_delete_section(user: Dict[str, Any], section_id: int) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    conn = get_connection()
    try:
        sec = conn.execute("SELECT * FROM sections WHERE id = ?", (section_id,)).fetchone()
        if not sec:
            raise HttpError(404, "Section not found.")
        cnt = conn.execute("SELECT COUNT(*) AS c FROM students WHERE section_id = ?", (section_id,)).fetchone()["c"]
        if cnt > 0:
            raise HttpError(409, f"Cannot delete section '{sec['section_name']}' because {cnt} student(s) are assigned to it.")
        with transaction(conn):
            conn.execute("DELETE FROM sections WHERE id = ?", (section_id,))
            log_audit(conn, user["id"], "SECTION_DELETED", "sections", section_id, f"Deleted section {sec['section_name']}.")
        return handle_list_classes()
    finally:
        conn.close()


def handle_assign_student_to_class(user: Dict[str, Any], class_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    student_id = require_int(body, "student_id", "Student")
    section_id = require_int(body, "section_id", "Section")
    conn = get_connection()
    try:
        if not conn.execute("SELECT 1 FROM students WHERE id = ?", (student_id,)).fetchone():
            raise HttpError(404, "Student not found.")
        if not conn.execute("SELECT 1 FROM sections WHERE id = ? AND class_id = ?", (section_id, class_id)).fetchone():
            raise ValidationError("Selected section does not belong to this class.")
        with transaction(conn):
            conn.execute(
                "UPDATE students SET class_id = ?, section_id = ? WHERE id = ?",
                (class_id, section_id, student_id),
            )
            log_audit(conn, user["id"], "STUDENT_REASSIGNED", "students", student_id, f"Assigned student #{student_id} to class #{class_id}, section #{section_id}.")
        return {"message": "Student assigned to class & section successfully."}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# FEE CATEGORIES & FEE STRUCTURES
# ---------------------------------------------------------------------------
def handle_list_fee_categories() -> Dict[str, Any]:
    conn = get_connection()
    try:
        items = [dict(r) for r in conn.execute("SELECT * FROM fee_categories ORDER BY id ASC").fetchall()]
        return {"items": items}
    finally:
        conn.close()


def handle_create_fee_category(user: Dict[str, Any], body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    name = require_str(body, "category_name", "Category Name", min_len=2, max_len=100)
    desc = optional_str(body, "description", max_len=255)
    conn = get_connection()
    try:
        if conn.execute("SELECT 1 FROM fee_categories WHERE lower(category_name) = lower(?)", (name,)).fetchone():
            raise HttpError(409, f"Fee category '{name}' already exists.")
        with transaction(conn):
            cur = conn.execute(
                "INSERT INTO fee_categories (category_name, description) VALUES (?, ?)",
                (name, desc),
            )
            log_audit(conn, user["id"], "FEE_CATEGORY_CREATED", "fee_categories", cur.lastrowid, f"Created category {name}.")
        return handle_list_fee_categories()
    finally:
        conn.close()


def handle_list_fee_structures(query_params: Dict[str, List[str]]) -> Dict[str, Any]:
    class_id = query_params.get("class_id", [""])[0].strip()
    academic_year = query_params.get("academic_year", [""])[0].strip()

    clauses = ["1=1"]
    params: List[Any] = []
    if class_id:
        clauses.append("fs.class_id = ?")
        params.append(int(class_id))
    if academic_year:
        clauses.append("fs.academic_year = ?")
        params.append(academic_year)

    conn = get_connection()
    try:
        rows = conn.execute(
            f"""
            SELECT
                fs.*,
                c.class_name,
                fc.category_name,
                (SELECT COUNT(*) FROM student_fee_assignments sfa WHERE sfa.fee_structure_id = fs.id) AS assigned_count
            FROM fee_structures fs
            JOIN classes c ON c.id = fs.class_id
            JOIN fee_categories fc ON fc.id = fs.fee_category_id
            WHERE {' AND '.join(clauses)}
            ORDER BY c.sort_order ASC, fc.category_name ASC
            """,
            tuple(params),
        ).fetchall()

        items = []
        class_totals: Dict[str, Decimal] = {}
        for r in rows:
            item = dict(r)
            amt = dec(item["amount"])
            item["amount"] = float(amt)
            items.append(item)
            class_totals[item["class_name"]] = class_totals.get(item["class_name"], Decimal("0.00")) + amt

        return {
            "items": items,
            "class_totals": {k: float(v) for k, v in class_totals.items()},
        }
    finally:
        conn.close()


def handle_create_fee_structure(user: Dict[str, Any], body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    class_id = require_int(body, "class_id", "Class")
    fee_category_id = require_int(body, "fee_category_id", "Fee Category")
    amount = require_positive_decimal(body, "amount", "Fee Amount")
    frequency = require_enum(body, "frequency", ("Monthly", "Quarterly", "Half-Yearly", "Yearly", "One-Time"), "Frequency")
    academic_year = require_str(body, "academic_year", "Academic Year", min_len=4, max_len=20)
    due_date = require_date(body, "due_date", "Due Date")
    assign_existing = bool(body.get("assign_to_students", True))

    conn = get_connection()
    try:
        if not conn.execute("SELECT 1 FROM classes WHERE id = ?", (class_id,)).fetchone():
            raise HttpError(404, "Class not found.")
        if not conn.execute("SELECT 1 FROM fee_categories WHERE id = ?", (fee_category_id,)).fetchone():
            raise HttpError(404, "Fee category not found.")

        dup = conn.execute(
            """
            SELECT 1 FROM fee_structures
            WHERE class_id = ? AND fee_category_id = ? AND academic_year = ? AND frequency = ?
            """,
            (class_id, fee_category_id, academic_year, frequency),
        ).fetchone()
        if dup:
            raise HttpError(409, "A fee structure with this Class, Category, Academic Year, and Frequency already exists.")

        with transaction(conn):
            cur = conn.execute(
                """
                INSERT INTO fee_structures (
                    class_id, fee_category_id, amount, frequency, academic_year, due_date
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (class_id, fee_category_id, str(amount), frequency, academic_year, due_date),
            )
            fs_id = cur.lastrowid
            assigned = 0
            if assign_existing:
                students = conn.execute(
                    "SELECT id FROM students WHERE class_id = ? AND status = 'Active'",
                    (class_id,),
                ).fetchall()
                for st in students:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO student_fee_assignments (
                            student_id, fee_structure_id, total_amount, academic_year, due_date, status
                        ) VALUES (?, ?, ?, ?, ?, 'Unpaid')
                        """,
                        (st["id"], fs_id, str(amount), academic_year, due_date),
                    )
                    assigned += 1
                recompute_assignment_statuses(conn)

            log_audit(
                conn,
                user["id"],
                "FEE_STRUCTURE_CREATED",
                "fee_structures",
                fs_id,
                f"Created fee structure #{fs_id} ({amount} {frequency}) and assigned to {assigned} student(s).",
            )
        return {"id": fs_id, "assigned_students": assigned, "message": "Fee structure created successfully."}
    finally:
        conn.close()


def handle_update_fee_structure(user: Dict[str, Any], fs_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    amount = require_positive_decimal(body, "amount", "Fee Amount")
    frequency = require_enum(body, "frequency", ("Monthly", "Quarterly", "Half-Yearly", "Yearly", "One-Time"), "Frequency")
    academic_year = require_str(body, "academic_year", "Academic Year", min_len=4, max_len=20)
    due_date = require_date(body, "due_date", "Due Date")

    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM fee_structures WHERE id = ?", (fs_id,)).fetchone()
        if not existing:
            raise HttpError(404, "Fee structure not found.")

        with transaction(conn):
            conn.execute(
                """
                UPDATE fee_structures
                SET amount = ?, frequency = ?, academic_year = ?, due_date = ?
                WHERE id = ?
                """,
                (str(amount), frequency, academic_year, due_date, fs_id),
            )
            # Safely update unpaid/non-allocated assignments' amounts & due dates
            conn.execute(
                """
                UPDATE student_fee_assignments
                SET total_amount = ?, academic_year = ?, due_date = ?
                WHERE fee_structure_id = ?
                  AND id NOT IN (
                      SELECT pa.student_fee_assignment_id
                      FROM payment_allocations pa
                      JOIN payments p ON p.id = pa.payment_id
                      WHERE p.status = 'Completed'
                  )
                """,
                (str(amount), academic_year, due_date, fs_id),
            )
            recompute_assignment_statuses(conn)
            log_audit(conn, user["id"], "FEE_STRUCTURE_UPDATED", "fee_structures", fs_id, f"Updated fee structure #{fs_id} to {amount}.")
        return {"message": "Fee structure updated successfully."}
    finally:
        conn.close()


def handle_delete_fee_structure(user: Dict[str, Any], fs_id: int) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    conn = get_connection()
    try:
        fs = conn.execute("SELECT * FROM fee_structures WHERE id = ?", (fs_id,)).fetchone()
        if not fs:
            raise HttpError(404, "Fee structure not found.")
        alloc_cnt = conn.execute(
            """
            SELECT COUNT(*) AS c
            FROM payment_allocations pa
            JOIN student_fee_assignments sfa ON sfa.id = pa.student_fee_assignment_id
            WHERE sfa.fee_structure_id = ?
            """,
            (fs_id,),
        ).fetchone()["c"]
        if alloc_cnt > 0:
            raise HttpError(409, "Cannot delete fee structure because payments have already been allocated against it.")

        with transaction(conn):
            conn.execute("DELETE FROM student_fee_assignments WHERE fee_structure_id = ?", (fs_id,))
            conn.execute("DELETE FROM fee_structures WHERE id = ?", (fs_id,))
            log_audit(conn, user["id"], "FEE_STRUCTURE_DELETED", "fee_structures", fs_id, f"Deleted fee structure #{fs_id}.")
        return {"message": "Fee structure deleted successfully."}
    finally:
        conn.close()


def handle_assign_class_fees(user: Dict[str, Any], body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    class_id = require_int(body, "class_id", "Class")
    academic_year = optional_str(body, "academic_year")

    conn = get_connection()
    try:
        if not academic_year:
            academic_year = _get_school_settings(conn)["academic_year"]
        structs = conn.execute(
            "SELECT * FROM fee_structures WHERE class_id = ? AND academic_year = ?",
            (class_id, academic_year),
        ).fetchall()
        if not structs:
            raise HttpError(404, f"No fee structures defined for this class in academic year {academic_year}.")

        students = conn.execute(
            "SELECT id FROM students WHERE class_id = ? AND status = 'Active'",
            (class_id,),
        ).fetchall()
        if not students:
            raise HttpError(404, "No active students found in this class.")

        created_count = 0
        with transaction(conn):
            for st in students:
                for fs in structs:
                    cur = conn.execute(
                        """
                        INSERT OR IGNORE INTO student_fee_assignments (
                            student_id, fee_structure_id, total_amount, academic_year, due_date, status
                        ) VALUES (?, ?, ?, ?, ?, 'Unpaid')
                        """,
                        (st["id"], fs["id"], str(dec(fs["amount"])), fs["academic_year"], fs["due_date"]),
                    )
                    created_count += cur.rowcount
            recompute_assignment_statuses(conn)
            log_audit(
                conn,
                user["id"],
                "CLASS_FEES_ASSIGNED",
                "classes",
                class_id,
                f"Assigned fee structures for {academic_year} to class #{class_id} ({created_count} new assignments).",
            )
        return {"new_assignments": created_count, "message": f"Assigned fees to students ({created_count} new assignment(s) added)."}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# FEE COLLECTION & BILLING
# ---------------------------------------------------------------------------
def handle_get_student_billing(student_id: int) -> Dict[str, Any]:
    return handle_get_student(student_id)


def handle_collect_payment(user: Dict[str, Any], body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, COLLECTOR_ROLES)
    student_id = require_int(body, "student_id", "Student")
    amount = require_positive_decimal(body, "amount", "Payment Amount")
    payment_date = require_date(body, "payment_date", "Payment Date")
    payment_method = require_enum(body, "payment_method", ("Cash", "UPI", "Card", "Bank Transfer"), "Payment Method")
    transaction_reference = optional_str(body, "transaction_reference", max_len=120)
    remarks = optional_str(body, "remarks", max_len=255)
    assignment_id_raw = body.get("student_fee_assignment_id")

    conn = get_connection()
    try:
        student = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not student:
            raise HttpError(404, "Student not found.")

        if transaction_reference:
            dup_ref = conn.execute(
                """
                SELECT receipt_no FROM payments
                WHERE student_id = ? AND transaction_reference = ? AND payment_date = ?
                  AND total_amount = ? AND status = 'Completed'
                """,
                (student_id, transaction_reference, payment_date, str(amount)),
            ).fetchone()
            if dup_ref:
                raise HttpError(
                    409,
                    f"Duplicate transaction detected (already recorded under Receipt {dup_ref['receipt_no']}).",
                )

        with transaction(conn):
            if assignment_id_raw:
                aid = int(assignment_id_raw)
                rows = conn.execute(
                    """
                    SELECT
                        sfa.id, sfa.total_amount, sfa.due_date,
                        COALESCE(SUM(CASE WHEN p.status = 'Completed' THEN pa.amount_allocated ELSE 0 END), 0) AS paid_amount
                    FROM student_fee_assignments sfa
                    LEFT JOIN payment_allocations pa ON pa.student_fee_assignment_id = sfa.id
                    LEFT JOIN payments p ON p.id = pa.payment_id
                    WHERE sfa.id = ? AND sfa.student_id = ?
                    GROUP BY sfa.id
                    """,
                    (aid, student_id),
                ).fetchall()
                if not rows:
                    raise HttpError(404, "Selected fee assignment not found for this student.")
            else:
                rows = conn.execute(
                    """
                    SELECT
                        sfa.id, sfa.total_amount, sfa.due_date,
                        COALESCE(SUM(CASE WHEN p.status = 'Completed' THEN pa.amount_allocated ELSE 0 END), 0) AS paid_amount
                    FROM student_fee_assignments sfa
                    LEFT JOIN payment_allocations pa ON pa.student_fee_assignment_id = sfa.id
                    LEFT JOIN payments p ON p.id = pa.payment_id
                    WHERE sfa.student_id = ?
                    GROUP BY sfa.id
                    ORDER BY sfa.due_date ASC, sfa.id ASC
                    """,
                    (student_id,),
                ).fetchall()

            pending_items = []
            total_pending = Decimal("0.00")
            for r in rows:
                pend = max(Decimal("0.00"), dec(r["total_amount"]) - dec(r["paid_amount"]))
                if pend > Decimal("0.00"):
                    pending_items.append((r["id"], pend))
                    total_pending += pend

            if total_pending <= Decimal("0.00"):
                raise ValidationError("There is no pending balance for the selected fee item(s).")

            if amount > total_pending:
                raise ValidationError(
                    f"Overpayment prevented: payment amount ({amount}) exceeds remaining balance ({total_pending})."
                )

            receipt_no = generate_receipt_no(conn)
            pcur = conn.execute(
                """
                INSERT INTO payments (
                    student_id, payment_date, total_amount, payment_method,
                    transaction_reference, receipt_no, received_by, status, remarks
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Completed', ?)
                """,
                (
                    student_id,
                    payment_date,
                    str(amount),
                    payment_method,
                    transaction_reference,
                    receipt_no,
                    user["id"],
                    remarks,
                ),
            )
            payment_id = pcur.lastrowid

            remaining_to_allocate = amount
            for aid, pend in pending_items:
                if remaining_to_allocate <= Decimal("0.00"):
                    break
                alloc = min(remaining_to_allocate, pend)
                conn.execute(
                    """
                    INSERT INTO payment_allocations (payment_id, student_fee_assignment_id, amount_allocated)
                    VALUES (?, ?, ?)
                    """,
                    (payment_id, aid, str(alloc)),
                )
                remaining_to_allocate -= alloc

            recompute_assignment_statuses(conn, student_id)
            log_audit(
                conn,
                user["id"],
                "PAYMENT_COLLECTED",
                "payments",
                payment_id,
                f"Collected {amount} via {payment_method} for {student['name']} ({student['admission_no']}), Receipt {receipt_no}.",
            )

        return {"receipt": _build_receipt_payload(conn, payment_id), "message": "Payment recorded successfully."}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# PENDING FEES
# ---------------------------------------------------------------------------
def handle_pending_fees(query_params: Dict[str, List[str]]) -> Dict[str, Any]:
    class_id = query_params.get("class_id", [""])[0].strip()
    status_filter = query_params.get("status", [""])[0].strip()
    search = (query_params.get("search", [""])[0] or "").strip().lower()

    conn = get_connection()
    try:
        clauses = ["s.status = 'Active'"]
        params: List[Any] = []
        if class_id:
            clauses.append("s.class_id = ?")
            params.append(int(class_id))

        rows = conn.execute(
            f"""
            SELECT
                s.id AS student_id,
                s.admission_no,
                s.name AS student_name,
                s.phone,
                c.id AS class_id,
                c.class_name,
                sec.section_name,
                COALESCE(SUM(sfa.total_amount), 0) AS total_fees,
                MIN(CASE WHEN sfa.status != 'Paid' THEN sfa.due_date END) AS next_due_date,
                MAX(CASE WHEN sfa.status = 'Overdue' THEN 1 ELSE 0 END) AS has_overdue,
                COALESCE((
                    SELECT SUM(p.total_amount) FROM payments p
                    WHERE p.student_id = s.id AND p.status = 'Completed'
                ), 0) AS paid_amount
            FROM students s
            JOIN classes c ON c.id = s.class_id
            JOIN sections sec ON sec.id = s.section_id
            LEFT JOIN student_fee_assignments sfa ON sfa.student_id = s.id
            WHERE {' AND '.join(clauses)}
            GROUP BY s.id
            HAVING total_fees > 0
            ORDER BY c.sort_order ASC, s.name ASC
            """,
            tuple(params),
        ).fetchall()

        items = []
        for r in rows:
            total = dec(r["total_fees"])
            paid = dec(r["paid_amount"])
            pending = max(Decimal("0.00"), total - paid)
            if pending <= Decimal("0.00"):
                st_status = "Paid"
            elif r["has_overdue"]:
                st_status = "Overdue"
            elif paid > Decimal("0.00"):
                st_status = "Partially Paid"
            else:
                st_status = "Unpaid"

            if status_filter:
                if status_filter == "PendingOnly":
                    if st_status == "Paid":
                        continue
                elif st_status != status_filter:
                    continue
            else:
                # Default pending fees page shows unpaid/partially paid/overdue
                if st_status == "Paid":
                    continue

            if search and search not in r["student_name"].lower() and search not in r["admission_no"].lower():
                continue

            items.append(
                {
                    "student_id": r["student_id"],
                    "admission_no": r["admission_no"],
                    "student_name": r["student_name"],
                    "phone": r["phone"],
                    "class_id": r["class_id"],
                    "class_name": r["class_name"],
                    "section_name": r["section_name"],
                    "total_fees": float(total),
                    "paid_amount": float(paid),
                    "pending_amount": float(pending),
                    "due_date": r["next_due_date"] or "-",
                    "status": st_status,
                }
            )
        return {"items": items}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# PAYMENT HISTORY & REVERSAL
# ---------------------------------------------------------------------------
def _query_payments(conn: sqlite3.Connection, query_params: Dict[str, List[str]]):
    search = (query_params.get("search", [""])[0] or "").strip()
    method = query_params.get("method", [""])[0].strip()
    status = query_params.get("status", [""])[0].strip()
    date_from = query_params.get("date_from", [""])[0].strip()
    date_to = query_params.get("date_to", [""])[0].strip()

    clauses = ["1=1"]
    params: List[Any] = []
    if search:
        like = f"%{search}%"
        clauses.append("(p.receipt_no LIKE ? OR s.name LIKE ? OR s.admission_no LIKE ? OR p.transaction_reference LIKE ?)")
        params.extend([like, like, like, like])
    if method:
        clauses.append("p.payment_method = ?")
        params.append(method)
    if status:
        clauses.append("p.status = ?")
        params.append(status)
    if date_from:
        clauses.append("p.payment_date >= ?")
        params.append(date_from)
    if date_to:
        clauses.append("p.payment_date <= ?")
        params.append(date_to)

    return " AND ".join(clauses), params


def handle_list_payments(query_params: Dict[str, List[str]]) -> Dict[str, Any]:
    page = max(1, int(query_params.get("page", ["1"])[0] or 1))
    limit = min(100, max(1, int(query_params.get("limit", ["15"])[0] or 15)))
    offset = (page - 1) * limit

    conn = get_connection()
    try:
        where_sql, params = _query_payments(conn, query_params)
        total = conn.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM payments p
            JOIN students s ON s.id = p.student_id
            WHERE {where_sql}
            """,
            tuple(params),
        ).fetchone()["total"]

        rows = conn.execute(
            f"""
            SELECT
                p.*,
                s.admission_no,
                s.name AS student_name,
                c.class_name,
                sec.section_name,
                u.name AS received_by_name
            FROM payments p
            JOIN students s ON s.id = p.student_id
            JOIN classes c ON c.id = s.class_id
            JOIN sections sec ON sec.id = s.section_id
            JOIN users u ON u.id = p.received_by
            WHERE {where_sql}
            ORDER BY p.payment_date DESC, p.id DESC
            LIMIT ? OFFSET ?
            """,
            tuple(params) + (limit, offset),
        ).fetchall()

        items = []
        for r in rows:
            d = dict(r)
            d["total_amount"] = float(dec(d["total_amount"]))
            items.append(d)

        return {
            "items": items,
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": max(1, (total + limit - 1) // limit),
        }
    finally:
        conn.close()


def handle_export_payments_csv(query_params: Dict[str, List[str]]) -> bytes:
    conn = get_connection()
    try:
        where_sql, params = _query_payments(conn, query_params)
        rows = conn.execute(
            f"""
            SELECT
                p.id, p.receipt_no, s.name AS student_name, s.admission_no,
                c.class_name, p.payment_date, p.total_amount, p.payment_method,
                p.transaction_reference, p.status, u.name AS received_by
            FROM payments p
            JOIN students s ON s.id = p.student_id
            JOIN classes c ON c.id = s.class_id
            JOIN users u ON u.id = p.received_by
            WHERE {where_sql}
            ORDER BY p.payment_date DESC, p.id DESC
            """,
            tuple(params),
        ).fetchall()
        cols = [
            "Transaction ID", "Receipt Number", "Student Name", "Admission No",
            "Class", "Payment Date", "Amount", "Method", "Reference", "Status", "Received By"
        ]
        data = [
            [
                r["id"], r["receipt_no"], r["student_name"], r["admission_no"],
                r["class_name"], r["payment_date"], f"{float(dec(r['total_amount'])):.2f}",
                r["payment_method"], r["transaction_reference"] or "-", r["status"], r["received_by"]
            ]
            for r in rows
        ]
        return generate_csv_bytes(cols, data)
    finally:
        conn.close()


def handle_get_payment_detail(payment_id: int) -> Dict[str, Any]:
    conn = get_connection()
    try:
        receipt = _build_receipt_payload(conn, payment_id)
        audits = [
            dict(a)
            for a in conn.execute(
                """
                SELECT a.*, u.name AS user_name
                FROM audit_logs a
                LEFT JOIN users u ON u.id = a.user_id
                WHERE a.entity_type = 'payments' AND a.entity_id = ?
                ORDER BY a.id DESC
                """,
                (payment_id,),
            ).fetchall()
        ]
        return {"payment": receipt, "audit_logs": audits}
    finally:
        conn.close()


def handle_reverse_payment(user: Dict[str, Any], payment_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    reason = require_str(body, "reason", "Reversal Reason", min_len=4, max_len=240)

    conn = get_connection()
    try:
        payment = conn.execute("SELECT * FROM payments WHERE id = ?", (payment_id,)).fetchone()
        if not payment:
            raise HttpError(404, "Payment transaction not found.")
        if payment["status"] == "Reversed":
            raise HttpError(409, "This payment has already been reversed.")

        with transaction(conn):
            new_remarks = f"{payment['remarks'] + ' | ' if payment['remarks'] else ''}REVERSED: {reason}"
            conn.execute(
                "UPDATE payments SET status = 'Reversed', remarks = ? WHERE id = ?",
                (new_remarks[:255], payment_id),
            )
            recompute_assignment_statuses(conn, payment["student_id"])
            log_audit(
                conn,
                user["id"],
                "PAYMENT_REVERSED",
                "payments",
                payment_id,
                f"Reversed Receipt {payment['receipt_no']} (Amount: {payment['total_amount']}). Reason: {reason}",
            )
        return {"message": f"Receipt {payment['receipt_no']} reversed and balances recalculated."}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# RECEIPTS
# ---------------------------------------------------------------------------
def handle_list_receipts(query_params: Dict[str, List[str]]) -> Dict[str, Any]:
    search = (query_params.get("search", [""])[0] or "").strip()
    conn = get_connection()
    try:
        clauses = ["1=1"]
        params: List[Any] = []
        if search:
            like = f"%{search}%"
            clauses.append("(p.receipt_no LIKE ? OR s.name LIKE ? OR s.admission_no LIKE ?)")
            params.extend([like, like, like])
        rows = conn.execute(
            f"""
            SELECT
                p.id, p.receipt_no, p.payment_date, p.total_amount, p.payment_method,
                p.status, s.name AS student_name, s.admission_no, c.class_name, sec.section_name
            FROM payments p
            JOIN students s ON s.id = p.student_id
            JOIN classes c ON c.id = s.class_id
            JOIN sections sec ON sec.id = s.section_id
            WHERE {' AND '.join(clauses)}
            ORDER BY p.id DESC
            LIMIT 100
            """,
            tuple(params),
        ).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            d["total_amount"] = float(dec(d["total_amount"]))
            items.append(d)
        return {"items": items}
    finally:
        conn.close()


def handle_get_receipt(payment_id: int) -> Dict[str, Any]:
    conn = get_connection()
    try:
        return {"receipt": _build_receipt_payload(conn, payment_id)}
    finally:
        conn.close()


def handle_get_receipt_pdf(payment_id: int) -> Tuple[bytes, str]:
    conn = get_connection()
    try:
        receipt = _build_receipt_payload(conn, payment_id)
        pdf_bytes = generate_receipt_pdf(receipt)
        return pdf_bytes, f"{receipt['receipt_no']}.pdf"
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# REPORTS & ANALYTICS
# ---------------------------------------------------------------------------
def _build_report_data(conn: sqlite3.Connection, query_params: Dict[str, List[str]]) -> Dict[str, Any]:
    report_type = query_params.get("type", ["monthly"])[0].strip()
    date_from = query_params.get("date_from", [""])[0].strip()
    date_to = query_params.get("date_to", [""])[0].strip()
    class_id = query_params.get("class_id", [""])[0].strip()

    today = date.today()
    if report_type == "daily" and not date_from and not date_to:
        date_from = today.isoformat()
        date_to = today.isoformat()
    elif report_type == "weekly" and not date_from and not date_to:
        date_from = (today - timedelta(days=7)).isoformat()
        date_to = today.isoformat()

    p_clauses = ["p.status = 'Completed'"]
    p_params: List[Any] = []
    if date_from:
        p_clauses.append("p.payment_date >= ?")
        p_params.append(date_from)
    if date_to:
        p_clauses.append("p.payment_date <= ?")
        p_params.append(date_to)
    if class_id:
        p_clauses.append("s.class_id = ?")
        p_params.append(int(class_id))
    p_where = " AND ".join(p_clauses)

    if report_type in ("daily", "weekly"):
        title = "Daily Fee Collection Report" if report_type == "daily" else "Weekly Fee Collection Report"
        columns = ["Receipt No", "Date", "Student Name", "Admission No", "Class", "Method", "Amount"]
        rows = conn.execute(
            f"""
            SELECT p.receipt_no, p.payment_date, s.name, s.admission_no, c.class_name, p.payment_method, p.total_amount
            FROM payments p
            JOIN students s ON s.id = p.student_id
            JOIN classes c ON c.id = s.class_id
            WHERE {p_where}
            ORDER BY p.payment_date DESC, p.id DESC
            """,
            tuple(p_params),
        ).fetchall()
        formatted = [
            [r["receipt_no"], r["payment_date"], r["name"], r["admission_no"], r["class_name"], r["payment_method"], float(dec(r["total_amount"]))]
            for r in rows
        ]
        total_amt = sum(row[6] for row in formatted)
    elif report_type == "monthly":
        title = "Monthly Fee Collection Report"
        columns = ["Month", "Transactions", "Total Collected"]
        rows = conn.execute(
            f"""
            SELECT strftime('%Y-%m', p.payment_date) AS period, COUNT(*) AS tx_count, SUM(p.total_amount) AS total
            FROM payments p
            JOIN students s ON s.id = p.student_id
            WHERE {p_where}
            GROUP BY period
            ORDER BY period DESC
            """,
            tuple(p_params),
        ).fetchall()
        formatted = [[r["period"], r["tx_count"], float(dec(r["total"]))] for r in rows]
        total_amt = sum(row[2] for row in formatted)
    elif report_type == "yearly":
        title = "Yearly Fee Collection Report"
        columns = ["Year", "Transactions", "Total Collected"]
        rows = conn.execute(
            f"""
            SELECT strftime('%Y', p.payment_date) AS period, COUNT(*) AS tx_count, SUM(p.total_amount) AS total
            FROM payments p
            JOIN students s ON s.id = p.student_id
            WHERE {p_where}
            GROUP BY period
            ORDER BY period DESC
            """,
            tuple(p_params),
        ).fetchall()
        formatted = [[r["period"], r["tx_count"], float(dec(r["total"]))] for r in rows]
        total_amt = sum(row[2] for row in formatted)
    elif report_type == "class_wise":
        title = "Class-Wise Fee Collection Report"
        columns = ["Class", "Active Students", "Total Billed", "Total Collected", "Pending Balance"]
        c_clause = "WHERE c.id = ?" if class_id else ""
        c_params = (int(class_id),) if class_id else ()
        rows = conn.execute(
            f"""
            SELECT
                c.class_name,
                (SELECT COUNT(*) FROM students st WHERE st.class_id = c.id AND st.status = 'Active') AS student_cnt,
                COALESCE(SUM(sfa.total_amount), 0) AS billed,
                COALESCE(SUM(alloc.paid), 0) AS collected
            FROM classes c
            LEFT JOIN students s ON s.class_id = c.id AND s.status = 'Active'
            LEFT JOIN student_fee_assignments sfa ON sfa.student_id = s.id
            LEFT JOIN (
                SELECT pa.student_fee_assignment_id, SUM(pa.amount_allocated) AS paid
                FROM payment_allocations pa
                JOIN payments p ON p.id = pa.payment_id
                WHERE p.status = 'Completed'
                GROUP BY pa.student_fee_assignment_id
            ) alloc ON alloc.student_fee_assignment_id = sfa.id
            {c_clause}
            GROUP BY c.id
            ORDER BY c.sort_order ASC
            """,
            c_params,
        ).fetchall()
        formatted = []
        total_amt = 0.0
        for r in rows:
            b = float(dec(r["billed"]))
            col = float(dec(r["collected"]))
            pend = max(0.0, round(b - col, 2))
            total_amt += col
            formatted.append([r["class_name"], r["student_cnt"], b, col, pend])
    elif report_type == "student_wise":
        title = "Student-Wise Fee Report"
        columns = ["Admission No", "Student Name", "Class", "Total Fees", "Paid Amount", "Pending Balance", "Status"]
        s_clauses = ["s.status = 'Active'"]
        s_params: List[Any] = []
        if class_id:
            s_clauses.append("s.class_id = ?")
            s_params.append(int(class_id))
        rows = conn.execute(
            f"""
            SELECT
                s.admission_no, s.name, c.class_name,
                COALESCE(SUM(sfa.total_amount), 0) AS billed,
                MAX(CASE WHEN sfa.status = 'Overdue' THEN 1 ELSE 0 END) AS has_overdue,
                COALESCE((SELECT SUM(p.total_amount) FROM payments p WHERE p.student_id = s.id AND p.status = 'Completed'), 0) AS paid
            FROM students s
            JOIN classes c ON c.id = s.class_id
            LEFT JOIN student_fee_assignments sfa ON sfa.student_id = s.id
            WHERE {' AND '.join(s_clauses)}
            GROUP BY s.id
            ORDER BY c.sort_order ASC, s.name ASC
            """,
            tuple(s_params),
        ).fetchall()
        formatted = []
        total_amt = 0.0
        for r in rows:
            b = float(dec(r["billed"]))
            paid = float(dec(r["paid"]))
            pend = max(0.0, round(b - paid, 2))
            st = "Paid" if pend == 0 and b > 0 else ("Overdue" if r["has_overdue"] else ("Partially Paid" if paid > 0 else "Unpaid"))
            total_amt += paid
            formatted.append([r["admission_no"], r["name"], r["class_name"], b, paid, pend, st])
    elif report_type == "pending":
        title = "Pending & Overdue Fee Report"
        columns = ["Admission No", "Student Name", "Class", "Total Fees", "Paid Amount", "Pending Amount", "Due Date", "Status"]
        pending_res = handle_pending_fees({"class_id": [class_id] if class_id else [""], "status": ["PendingOnly"]})
        formatted = [
            [
                it["admission_no"], it["student_name"], f"{it['class_name']}-{it['section_name']}",
                it["total_fees"], it["paid_amount"], it["pending_amount"], it["due_date"], it["status"]
            ]
            for it in pending_res["items"]
        ]
        total_amt = sum(it["pending_amount"] for it in pending_res["items"])
    elif report_type == "payment_method":
        title = "Payment Method Breakdown Report"
        columns = ["Payment Method", "Transaction Count", "Total Collected", "Average Payment"]
        rows = conn.execute(
            f"""
            SELECT p.payment_method, COUNT(*) AS cnt, SUM(p.total_amount) AS total, AVG(p.total_amount) AS avg_amt
            FROM payments p
            JOIN students s ON s.id = p.student_id
            WHERE {p_where}
            GROUP BY p.payment_method
            ORDER BY total DESC
            """,
            tuple(p_params),
        ).fetchall()
        formatted = [
            [r["payment_method"], r["cnt"], float(dec(r["total"])), float(dec(r["avg_amt"]))]
            for r in rows
        ]
        total_amt = sum(row[2] for row in formatted)
    else:
        raise ValidationError("Unsupported report type.")

    return {
        "report_type": report_type,
        "title": title,
        "date_from": date_from or "All Time",
        "date_to": date_to or "Present",
        "columns": columns,
        "rows": formatted,
        "summary_total": round(total_amt, 2),
        "record_count": len(formatted),
    }


def handle_get_report(query_params: Dict[str, List[str]]) -> Dict[str, Any]:
    conn = get_connection()
    try:
        return _build_report_data(conn, query_params)
    finally:
        conn.close()


def handle_export_report(query_params: Dict[str, List[str]]) -> Tuple[bytes, str, str]:
    fmt = query_params.get("format", ["csv"])[0].strip().lower()
    conn = get_connection()
    try:
        report = _build_report_data(conn, query_params)
        slug = f"edupay_{report['report_type']}_report"
        if fmt == "pdf":
            sub = f"Range: {report['date_from']} to {report['date_to']}   |   Records: {report['record_count']}"
            return generate_report_pdf(report["title"], sub, report["columns"], report["rows"]), "application/pdf", f"{slug}.pdf"
        if fmt == "xlsx":
            return (
                generate_excel_bytes(report["title"], report["columns"], report["rows"]),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                f"{slug}.xlsx",
            )
        return generate_csv_bytes(report["columns"], report["rows"]), "text/csv; charset=utf-8", f"{slug}.csv"
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# USER MANAGEMENT, AUDIT LOGS & SETTINGS
# ---------------------------------------------------------------------------
def handle_list_users(user: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    conn = get_connection()
    try:
        users = [
            dict(r)
            for r in conn.execute(
                "SELECT id, name, email, role, status, created_at FROM users ORDER BY id ASC"
            ).fetchall()
        ]
        return {"items": users}
    finally:
        conn.close()


def handle_create_user(user: Dict[str, Any], body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    name = require_str(body, "name", "Full Name", min_len=2, max_len=120)
    email = require_email(body, "email")
    password = require_str(body, "password", "Password", min_len=6, max_len=128)
    role = require_enum(body, "role", ("Super Admin", "Admin", "Accountant", "Viewer"), "Role")
    status = require_enum(body, "status", ("Active", "Inactive"), "Status") if body.get("status") else "Active"

    conn = get_connection()
    try:
        if conn.execute("SELECT 1 FROM users WHERE lower(email) = ?", (email,)).fetchone():
            raise HttpError(409, f"User with email '{email}' already exists.")
        with transaction(conn):
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash, role, status) VALUES (?, ?, ?, ?, ?)",
                (name, email, hash_password(password), role, status),
            )
            log_audit(conn, user["id"], "USER_CREATED", "users", cur.lastrowid, f"Created user {email} ({role}).")
        return handle_list_users(user)
    finally:
        conn.close()


def handle_update_user(user: Dict[str, Any], target_id: int, body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    name = require_str(body, "name", "Full Name", min_len=2, max_len=120)
    role = require_enum(body, "role", ("Super Admin", "Admin", "Accountant", "Viewer"), "Role")
    status = require_enum(body, "status", ("Active", "Inactive"), "Status")
    new_password = optional_str(body, "password", max_len=128)

    if target_id == user["id"] and status != "Active":
        raise ValidationError("You cannot deactivate your own active account.")

    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM users WHERE id = ?", (target_id,)).fetchone()
        if not existing:
            raise HttpError(404, "User not found.")

        with transaction(conn):
            if new_password:
                conn.execute(
                    "UPDATE users SET name = ?, role = ?, status = ?, password_hash = ? WHERE id = ?",
                    (name, role, status, hash_password(new_password), target_id),
                )
            else:
                conn.execute(
                    "UPDATE users SET name = ?, role = ?, status = ? WHERE id = ?",
                    (name, role, status, target_id),
                )
            log_audit(conn, user["id"], "USER_UPDATED", "users", target_id, f"Updated user {existing['email']} ({role}, {status}).")
        return handle_list_users(user)
    finally:
        conn.close()


def handle_list_audit_logs(user: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    conn = get_connection()
    try:
        logs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT a.*, u.name AS user_name, u.email AS user_email
                FROM audit_logs a
                LEFT JOIN users u ON u.id = a.user_id
                ORDER BY a.id DESC
                LIMIT 100
                """
            ).fetchall()
        ]
        return {"items": logs}
    finally:
        conn.close()


def handle_get_settings() -> Dict[str, Any]:
    conn = get_connection()
    try:
        return {"settings": _get_school_settings(conn)}
    finally:
        conn.close()


def handle_update_settings(user: Dict[str, Any], body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(user, ADMIN_ROLES)
    school_name = require_str(body, "school_name", "School Name", min_len=2, max_len=160)
    school_address = require_str(body, "school_address", "School Address", min_len=3, max_len=500)
    school_phone = require_phone(body, "school_phone")
    school_email = require_email(body, "school_email")
    academic_year = require_str(body, "academic_year", "Academic Year", min_len=4, max_len=20)
    currency_symbol = require_str(body, "currency_symbol", "Currency Symbol", min_len=1, max_len=10)
    receipt_prefix = require_str(body, "receipt_prefix", "Receipt Prefix", min_len=2, max_len=20).upper()

    conn = get_connection()
    try:
        with transaction(conn):
            conn.execute(
                """
                UPDATE school_settings
                SET school_name = ?, school_address = ?, school_phone = ?, school_email = ?,
                    academic_year = ?, currency_symbol = ?, receipt_prefix = ?, updated_at = datetime('now')
                WHERE id = 1
                """,
                (school_name, school_address, school_phone, school_email, academic_year, currency_symbol, receipt_prefix),
            )
            log_audit(conn, user["id"], "SETTINGS_UPDATED", "school_settings", 1, "Updated school billing settings.")
        return {"settings": _get_school_settings(conn), "message": "Settings updated successfully."}
    finally:
        conn.close()
