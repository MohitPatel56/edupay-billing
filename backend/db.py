"""Relational database connection, transaction manager, and domain helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Iterator, Optional

from backend.config import Config

CENT = Decimal("0.01")


def dec(value) -> Decimal:
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    target = db_path or Config.SQLITE_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=30.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Run an atomic ACID transaction using BEGIN IMMEDIATE."""
    conn.execute("BEGIN IMMEDIATE;")
    try:
        yield conn
        conn.execute("COMMIT;")
    except Exception:
        conn.execute("ROLLBACK;")
        raise


def log_audit(
    conn: sqlite3.Connection,
    user_id: Optional[int],
    action: str,
    entity_type: str,
    entity_id: Optional[int],
    details: str,
) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (user_id, action, entity_type, entity_id, details)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, action, entity_type, entity_id, details),
    )


def recompute_assignment_statuses(
    conn: sqlite3.Connection,
    student_id: Optional[int] = None,
) -> None:
    """Recompute student_fee_assignments.status from completed payment_allocations."""
    today_str = date.today().isoformat()
    where_clause = "WHERE sfa.student_id = ?" if student_id is not None else ""
    params = (student_id,) if student_id is not None else ()

    rows = conn.execute(
        f"""
        SELECT
            sfa.id,
            sfa.total_amount,
            sfa.due_date,
            COALESCE(SUM(CASE WHEN p.status = 'Completed' THEN pa.amount_allocated ELSE 0 END), 0) AS paid_amount
        FROM student_fee_assignments sfa
        LEFT JOIN payment_allocations pa ON pa.student_fee_assignment_id = sfa.id
        LEFT JOIN payments p ON p.id = pa.payment_id
        {where_clause}
        GROUP BY sfa.id
        """,
        params,
    ).fetchall()

    for row in rows:
        total = dec(row["total_amount"])
        paid = dec(row["paid_amount"])
        due_date = row["due_date"]
        if paid >= total:
            new_status = "Paid"
        elif paid > Decimal("0.00"):
            new_status = "Overdue" if due_date < today_str else "Partially Paid"
        else:
            new_status = "Overdue" if due_date < today_str else "Unpaid"

        conn.execute(
            "UPDATE student_fee_assignments SET status = ? WHERE id = ?",
            (new_status, row["id"]),
        )


def generate_receipt_no(conn: sqlite3.Connection) -> str:
    """Generate a unique sequential receipt number like EDU-RCPT-2026-0001."""
    settings = conn.execute("SELECT receipt_prefix FROM school_settings WHERE id = 1").fetchone()
    prefix = settings["receipt_prefix"] if settings else "EDU-RCPT"
    year = date.today().year
    pattern = f"{prefix}-{year}-%"
    row = conn.execute(
        "SELECT receipt_no FROM payments WHERE receipt_no LIKE ? ORDER BY id DESC LIMIT 1",
        (pattern,),
    ).fetchone()
    next_seq = 1
    if row:
        try:
            next_seq = int(row["receipt_no"].rsplit("-", 1)[-1]) + 1
        except ValueError:
            count_row = conn.execute("SELECT COUNT(*) AS c FROM payments").fetchone()
            next_seq = int(count_row["c"]) + 1
    while True:
        candidate = f"{prefix}-{year}-{next_seq:04d}"
        exists = conn.execute("SELECT 1 FROM payments WHERE receipt_no = ?", (candidate,)).fetchone()
        if not exists:
            return candidate
        next_seq += 1


def init_database(db_path: Optional[Path] = None) -> None:
    """Create schema if missing and seed demo records when database is empty."""
    conn = get_connection(db_path)
    try:
        schema_sql = Config.SCHEMA_SQL_PATH.read_text(encoding="utf-8")
        conn.executescript(schema_sql)
        user_count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        if user_count == 0:
            from backend.seed_data import seed_initial_data

            seed_initial_data(conn)
        else:
            # Ensure overdue statuses stay accurate on startup
            with transaction(conn):
                recompute_assignment_statuses(conn)
    finally:
        conn.close()
