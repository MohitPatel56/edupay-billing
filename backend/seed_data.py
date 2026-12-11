"""Realistic academic demonstration seed data for EduPay Billing."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from decimal import Decimal

from backend.db import dec, log_audit, recompute_assignment_statuses, transaction
from backend.security import hash_password


def _month_day(months_ago: int, day: int = 12) -> str:
    today = date.today()
    year = today.year
    month = today.month - months_ago
    while month <= 0:
        month += 12
        year -= 1
    safe_day = min(day, 28)
    return date(year, month, safe_day).isoformat()


def seed_initial_data(conn: sqlite3.Connection) -> None:
    today = date.today()
    today_str = today.isoformat()
    yesterday_str = (today - timedelta(days=1)).isoformat()
    two_days_ago_str = (today - timedelta(days=2)).isoformat()
    past_due_1 = (today - timedelta(days=25)).isoformat()
    past_due_2 = (today - timedelta(days=12)).isoformat()
    upcoming_1 = (today + timedelta(days=10)).isoformat()
    upcoming_2 = (today + timedelta(days=24)).isoformat()
    academic_year = "2026-27"

    with transaction(conn):
        # 1. School settings
        conn.execute(
            """
            INSERT INTO school_settings (
                id, school_name, school_address, school_phone, school_email,
                academic_year, currency_symbol, receipt_prefix
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "EduPay Academy & Public School",
                "42 Knowledge Park, Sector 18, Ahmedabad, Gujarat 380015",
                "+91 79 2640 8821",
                "billing@edupay.edu",
                academic_year,
                "₹",
                "EDU-RCPT",
            ),
        )

        # 2. Users (Demo Accounts)
        users = [
            ("Mohit Patel", "admin@edupay.edu", "Admin@123", "Super Admin", "Active"),
            ("Priya Sharma", "priya.admin@edupay.edu", "Admin@123", "Admin", "Active"),
            ("Rakesh Verma", "accounts@edupay.edu", "Accounts@123", "Accountant", "Active"),
            ("Sneha Joshi", "viewer@edupay.edu", "Viewer@123", "Viewer", "Active"),
        ]
        user_ids = {}
        for name, email, pw, role, status in users:
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash, role, status) VALUES (?, ?, ?, ?, ?)",
                (name, email, hash_password(pw), role, status),
            )
            user_ids[email] = cur.lastrowid

        admin_id = user_ids["admin@edupay.edu"]
        accountant_id = user_ids["accounts@edupay.edu"]

        # 3. Classes & Sections
        class_defs = [
            ("Nursery", 1, ["A", "B"]),
            ("LKG", 2, ["A", "B"]),
            ("UKG", 3, ["A", "B"]),
            ("Class 1", 4, ["A", "B"]),
            ("Class 3", 5, ["A", "B"]),
            ("Class 5", 6, ["A", "B"]),
            ("Class 8", 7, ["A", "B"]),
            ("Class 10", 8, ["A", "B"]),
            ("Class 12", 9, ["A", "B"]),
        ]
        class_ids = {}
        section_ids = {}
        for cname, order, secs in class_defs:
            cur = conn.execute(
                "INSERT INTO classes (class_name, sort_order) VALUES (?, ?)",
                (cname, order),
            )
            cid = cur.lastrowid
            class_ids[cname] = cid
            for sname in secs:
                scur = conn.execute(
                    "INSERT INTO sections (section_name, class_id) VALUES (?, ?)",
                    (sname, cid),
                )
                section_ids[(cname, sname)] = scur.lastrowid

        # 4. Fee Categories (All 8 required categories)
        categories = [
            ("Admission Fee", "One-time enrollment and registration charges"),
            ("Tuition Fee", "Core academic instruction and classroom fee"),
            ("Examination Fee", "Term assessments, report cards, and board prep"),
            ("Library Fee", "Library membership, books, and digital archives"),
            ("Transport Fee", "School bus commute and GPS safety service"),
            ("Laboratory Fee", "Science, computer, and robotics lab usage"),
            ("Sports Fee", "Athletics, indoor games, and physical education"),
            ("Other Charges", "ID card, diary, annual day, and miscellaneous"),
        ]
        cat_ids = {}
        for cname, desc in categories:
            cur = conn.execute(
                "INSERT INTO fee_categories (category_name, description) VALUES (?, ?)",
                (cname, desc),
            )
            cat_ids[cname] = cur.lastrowid

        # 5. Fee Structures per Class
        # Tuple: (class_name, category_name, amount, frequency, due_date)
        structure_defs = [
            # Nursery & LKG & UKG
            ("Nursery", "Tuition Fee", "18000.00", "Yearly", past_due_1),
            ("Nursery", "Sports Fee", "2500.00", "Yearly", upcoming_1),
            ("Nursery", "Other Charges", "1500.00", "Yearly", upcoming_2),
            ("LKG", "Tuition Fee", "19500.00", "Yearly", past_due_1),
            ("LKG", "Transport Fee", "6000.00", "Half-Yearly", upcoming_1),
            ("LKG", "Other Charges", "1500.00", "Yearly", upcoming_2),
            ("UKG", "Tuition Fee", "21000.00", "Yearly", past_due_2),
            ("UKG", "Examination Fee", "1800.00", "Yearly", upcoming_1),
            ("UKG", "Sports Fee", "2500.00", "Yearly", upcoming_2),
            # Class 1
            ("Class 1", "Tuition Fee", "24000.00", "Yearly", past_due_1),
            ("Class 1", "Library Fee", "2000.00", "Yearly", upcoming_1),
            ("Class 1", "Examination Fee", "2200.00", "Yearly", upcoming_2),
            ("Class 1", "Transport Fee", "7500.00", "Half-Yearly", upcoming_1),
            # Class 3
            ("Class 3", "Tuition Fee", "26000.00", "Yearly", past_due_1),
            ("Class 3", "Library Fee", "2200.00", "Yearly", upcoming_1),
            ("Class 3", "Examination Fee", "2500.00", "Yearly", upcoming_2),
            ("Class 3", "Sports Fee", "3000.00", "Yearly", upcoming_1),
            # Class 5
            ("Class 5", "Tuition Fee", "30000.00", "Yearly", past_due_1),
            ("Class 5", "Laboratory Fee", "3500.00", "Yearly", past_due_2),
            ("Class 5", "Library Fee", "2500.00", "Yearly", upcoming_1),
            ("Class 5", "Examination Fee", "2800.00", "Yearly", upcoming_2),
            # Class 8
            ("Class 8", "Tuition Fee", "36000.00", "Yearly", past_due_1),
            ("Class 8", "Laboratory Fee", "5000.00", "Yearly", past_due_2),
            ("Class 8", "Library Fee", "3000.00", "Yearly", upcoming_1),
            ("Class 8", "Examination Fee", "3500.00", "Yearly", upcoming_2),
            # Class 10
            ("Class 10", "Tuition Fee", "42000.00", "Yearly", past_due_1),
            ("Class 10", "Laboratory Fee", "6500.00", "Yearly", past_due_2),
            ("Class 10", "Examination Fee", "4500.00", "Yearly", upcoming_1),
            ("Class 10", "Library Fee", "3000.00", "Yearly", upcoming_2),
            # Class 12
            ("Class 12", "Admission Fee", "8000.00", "One-Time", past_due_1),
            ("Class 12", "Tuition Fee", "48000.00", "Yearly", past_due_2),
            ("Class 12", "Laboratory Fee", "8500.00", "Yearly", upcoming_1),
            ("Class 12", "Examination Fee", "5500.00", "Yearly", upcoming_2),
        ]
        structures_by_class = {}
        for cname, cat_name, amt, freq, ddate in structure_defs:
            cur = conn.execute(
                """
                INSERT INTO fee_structures (
                    class_id, fee_category_id, amount, frequency, academic_year, due_date
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (class_ids[cname], cat_ids[cat_name], amt, freq, academic_year, ddate),
            )
            structures_by_class.setdefault(cname, []).append(
                {
                    "id": cur.lastrowid,
                    "category": cat_name,
                    "amount": dec(amt),
                    "due_date": ddate,
                }
            )

        # 6. 24 Realistic Fictional Students
        students_data = [
            # (adm_no, name, father, mother, gender, dob, phone, email, address, class, sec, adm_date, status, pay_profile)
            ("ADM-2026-001", "Aarav Mehta", "Rajesh Mehta", "Kavita Mehta", "Male", "2021-04-12", "9825011001", "rajesh.mehta@example.com", "14 Navrangpura, Ahmedabad", "Nursery", "A", "2026-04-02", "Active", "full"),
            ("ADM-2026-002", "Ananya Desai", "Kiran Desai", "Meera Desai", "Female", "2021-08-19", "9825011002", "kiran.desai@example.com", "22 Satellite Road, Ahmedabad", "Nursery", "B", "2026-04-05", "Active", "partial"),
            ("ADM-2026-003", "Vivaan Shah", "Nikhil Shah", "Pooja Shah", "Male", "2020-02-14", "9825011003", "nikhil.shah@example.com", "9 Prahlad Nagar, Ahmedabad", "LKG", "A", "2026-04-03", "Active", "full"),
            ("ADM-2026-004", "Diya Nair", "Suresh Nair", "Lakshmi Nair", "Female", "2020-06-25", "9825011004", "suresh.nair@example.com", "5 Bopal Cross Rd, Ahmedabad", "LKG", "B", "2026-04-08", "Active", "overdue"),
            ("ADM-2026-005", "Reyansh Kulkarni", "Amit Kulkarni", "Snehal Kulkarni", "Male", "2019-09-03", "9825011005", "amit.k@example.com", "31 Bodakdev, Ahmedabad", "UKG", "A", "2026-04-04", "Active", "full"),
            ("ADM-2026-006", "Myra Kapoor", "Vikram Kapoor", "Neha Kapoor", "Female", "2019-11-17", "9825011006", "vikram.kapoor@example.com", "72 Vastrapur, Ahmedabad", "UKG", "B", "2026-04-10", "Active", "unpaid"),
            ("ADM-2026-007", "Ishaan Verma", "Manoj Verma", "Sunita Verma", "Male", "2019-01-28", "9825011007", "manoj.verma@example.com", "18 Thaltej, Ahmedabad", "Class 1", "A", "2026-04-01", "Active", "full_today"),
            ("ADM-2026-008", "Saanvi Iyer", "Ramesh Iyer", "Divya Iyer", "Female", "2019-03-11", "9825011008", "ramesh.iyer@example.com", "64 Gurukul Road, Ahmedabad", "Class 1", "A", "2026-04-02", "Active", "partial"),
            ("ADM-2026-009", "Kabir Malhotra", "Sanjay Malhotra", "Ritu Malhotra", "Male", "2018-12-09", "9825011009", "sanjay.m@example.com", "3 Memnagar, Ahmedabad", "Class 1", "B", "2026-04-06", "Active", "overdue"),
            ("ADM-2026-010", "Advika Joshi", "Prakash Joshi", "Anjali Joshi", "Female", "2017-05-22", "9825011010", "prakash.joshi@example.com", "45 Paldi, Ahmedabad", "Class 3", "A", "2026-04-01", "Active", "full"),
            ("ADM-2026-011", "Arjun Reddy", "Venkat Reddy", "Padma Reddy", "Male", "2017-07-15", "9825011011", "venkat.reddy@example.com", "11 Chandkheda, Ahmedabad", "Class 3", "B", "2026-04-09", "Active", "partial_today"),
            ("ADM-2026-012", "Kiara Bansal", "Deepak Bansal", "Shweta Bansal", "Female", "2017-10-04", "9825011012", "deepak.b@example.com", "29 Gota, Ahmedabad", "Class 3", "A", "2026-04-12", "Active", "unpaid"),
            ("ADM-2026-013", "Vihaan Choudhary", "Harish Choudhary", "Rekha Choudhary", "Male", "2015-03-30", "9825011013", "harish.c@example.com", "88 Maninagar, Ahmedabad", "Class 5", "A", "2026-04-01", "Active", "full"),
            ("ADM-2026-014", "Ira Sengupta", "Subhash Sengupta", "Moumita Sengupta", "Female", "2015-06-18", "9825011014", "subhash.s@example.com", "19 Ambawadi, Ahmedabad", "Class 5", "A", "2026-04-03", "Active", "partial"),
            ("ADM-2026-015", "Dhruv Tiwari", "Alok Tiwari", "Archana Tiwari", "Male", "2015-09-21", "9825011015", "alok.tiwari@example.com", "53 Naroda, Ahmedabad", "Class 5", "B", "2026-04-15", "Active", "overdue"),
            ("ADM-2026-016", "Prisha Agarwal", "Nitin Agarwal", "Komal Agarwal", "Female", "2012-04-07", "9825011016", "nitin.a@example.com", "102 Sindhu Bhavan, Ahmedabad", "Class 8", "A", "2026-04-01", "Active", "full"),
            ("ADM-2026-017", "Shaurya Chauhan", "Mahendra Chauhan", "Geeta Chauhan", "Male", "2012-08-14", "9825011017", "mahendra.c@example.com", "27 SG Highway, Ahmedabad", "Class 8", "B", "2026-04-05", "Active", "partial_today"),
            ("ADM-2026-018", "Tara Menon", "Gopal Menon", "Asha Menon", "Female", "2012-11-29", "9825011018", "gopal.menon@example.com", "81 Drive-In Road, Ahmedabad", "Class 8", "A", "2026-04-11", "Active", "overdue"),
            ("ADM-2026-019", "Aditya Mishra", "Raghav Mishra", "Seema Mishra", "Male", "2010-02-19", "9825011019", "raghav.m@example.com", "16 Science City, Ahmedabad", "Class 10", "A", "2026-04-01", "Active", "full"),
            ("ADM-2026-020", "Nandini Rao", "Srinivas Rao", "Kavya Rao", "Female", "2010-05-08", "9825011020", "srinivas.rao@example.com", "39 Usmanpura, Ahmedabad", "Class 10", "B", "2026-04-04", "Active", "partial"),
            ("ADM-2026-021", "Rohan Bhatia", "Tarun Bhatia", "Nidhi Bhatia", "Male", "2010-12-01", "9825011021", "tarun.b@example.com", "61 Ellisbridge, Ahmedabad", "Class 10", "A", "2026-04-18", "Active", "unpaid"),
            ("ADM-2026-022", "Aanya Gupta", "Sandeep Gupta", "Pallavi Gupta", "Female", "2008-03-23", "9825011022", "sandeep.g@example.com", "7 South Bopal, Ahmedabad", "Class 12", "A", "2026-04-01", "Active", "full"),
            ("ADM-2026-023", "Devansh Trivedi", "Bhavesh Trivedi", "Hetal Trivedi", "Male", "2008-07-10", "9825011023", "bhavesh.t@example.com", "44 Sabarmati, Ahmedabad", "Class 12", "B", "2026-04-07", "Active", "partial"),
            ("ADM-2026-024", "Riya Solanki", "Pravin Solanki", "Jagruti Solanki", "Female", "2008-10-16", "9825011024", "pravin.s@example.com", "90 Nikol, Ahmedabad", "Class 12", "A", yesterday_str, "Active", "overdue"),
        ]

        receipt_seq = 1
        payment_methods = ["UPI", "Bank Transfer", "Card", "Cash"]

        def add_payment(student_id: int, pdate: str, method: str, ref: str, allocations: list[tuple[int, Decimal]], by_user: int, remarks: str = ""):
            nonlocal receipt_seq
            total = sum((amt for _, amt in allocations), Decimal("0.00"))
            if total <= Decimal("0.00"):
                return
            receipt_no = f"EDU-RCPT-{today.year}-{receipt_seq:04d}"
            receipt_seq += 1
            pcur = conn.execute(
                """
                INSERT INTO payments (
                    student_id, payment_date, total_amount, payment_method,
                    transaction_reference, receipt_no, received_by, status, remarks
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Completed', ?)
                """,
                (student_id, pdate, str(total), method, ref, receipt_no, by_user, remarks),
            )
            pid = pcur.lastrowid
            for sfa_id, amt in allocations:
                conn.execute(
                    """
                    INSERT INTO payment_allocations (payment_id, student_fee_assignment_id, amount_allocated)
                    VALUES (?, ?, ?)
                    """,
                    (pid, sfa_id, str(amt)),
                )

        for idx, st in enumerate(students_data):
            (
                adm_no, name, father, mother, gender, dob, phone, email,
                address, cname, sname, adm_date, status, pay_profile
            ) = st
            # Make last 3 recently registered so "Recently Registered Students" shows current dates
            if idx >= 21:
                adm_date = (today - timedelta(days=(24 - idx) * 2)).isoformat()

            scur = conn.execute(
                """
                INSERT INTO students (
                    admission_no, name, father_name, mother_name, gender, dob,
                    phone, email, address, class_id, section_id, admission_date, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    adm_no, name, father, mother, gender, dob, phone, email,
                    address, class_ids[cname], section_ids[(cname, sname)], adm_date, status,
                ),
            )
            sid = scur.lastrowid

            # Assign all class fee structures to student
            assignments = []
            for fstruct in structures_by_class[cname]:
                # Keep 'unpaid' and 'partial' demo profiles with upcoming due dates on unpaid balances
                # so all 4 statuses (Paid, Partially Paid, Unpaid, Overdue) are distinctly represented.
                assign_due = fstruct["due_date"]
                if pay_profile in ("unpaid", "partial", "partial_today") and assign_due < today_str:
                    assign_due = upcoming_1
                acur = conn.execute(
                    """
                    INSERT INTO student_fee_assignments (
                        student_id, fee_structure_id, total_amount, academic_year, due_date, status
                    ) VALUES (?, ?, ?, ?, ?, 'Unpaid')
                    """,
                    (sid, fstruct["id"], str(fstruct["amount"]), academic_year, assign_due),
                )
                assignments.append((acur.lastrowid, fstruct["amount"], fstruct["category"]))

            method = payment_methods[idx % len(payment_methods)]
            hist_date_1 = _month_day((idx % 6) + 1, 10 + (idx % 12))
            hist_date_2 = _month_day(idx % 3, 18) if (idx % 3) > 0 else yesterday_str

            if pay_profile == "full":
                # Pay in 2 installments across different months for rich trend data
                first_allocs = [(assignments[0][0], assignments[0][1])]
                add_payment(
                    sid, hist_date_1, method, f"TXN-{1000 + idx}A",
                    first_allocs, admin_id, "First installment payment"
                )
                if len(assignments) > 1:
                    rest_allocs = [(aid, amt) for aid, amt, _ in assignments[1:]]
                    add_payment(
                        sid, hist_date_2, payment_methods[(idx + 1) % 4], f"TXN-{1000 + idx}B",
                        rest_allocs, accountant_id, "Final settlement of annual fees"
                    )
            elif pay_profile == "full_today":
                all_allocs = [(aid, amt) for aid, amt, _ in assignments]
                add_payment(
                    sid, today_str, "UPI", f"UPI-{today.strftime('%Y%m%d')}-{idx:03d}",
                    all_allocs, admin_id, "Full annual fee paid at counter"
                )
            elif pay_profile == "partial":
                # Pay 60% of first fee assignment so it's partially paid / installment
                aid, amt, _ = assignments[0]
                part_amt = (amt * Decimal("0.60")).quantize(Decimal("0.01"))
                add_payment(
                    sid, two_days_ago_str if idx % 2 == 0 else hist_date_1,
                    method, f"TXN-PART-{idx:03d}", [(aid, part_amt)],
                    accountant_id, "Partial tuition installment"
                )
            elif pay_profile == "partial_today":
                aid, amt, _ = assignments[0]
                part_amt = (amt * Decimal("0.50")).quantize(Decimal("0.01"))
                add_payment(
                    sid, today_str, "Card", f"CARD-{today.strftime('%m%d')}-{idx:03d}",
                    [(aid, part_amt)], admin_id, "Today's partial installment"
                )
            elif pay_profile == "overdue":
                # Pay small amount on second item or leave first past-due item unpaid
                if len(assignments) > 2:
                    aid, amt, _ = assignments[2]
                    add_payment(
                        sid, hist_date_1, "Cash", f"CASH-{idx:03d}",
                        [(aid, amt)], accountant_id, "Activity fee paid; tuition pending"
                    )
            elif pay_profile == "unpaid":
                # No payments yet; if structure due date isn't past due, ensure at least upcoming shows unpaid
                pass

        recompute_assignment_statuses(conn)

        log_audit(
            conn,
            admin_id,
            "SYSTEM_SEED",
            "database",
            None,
            "Initialized EduPay Billing database with 24 students, 9 classes, 8 fee categories, and sample transactions.",
        )
