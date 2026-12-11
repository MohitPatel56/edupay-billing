"""End-to-end automated API, DBMS integrity, and export verification tests for EduPay Billing."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import Config
from backend.db import init_database
from backend.server import EduPayRequestHandler


class EduPayEndToEndTest(unittest.TestCase):
    server: ThreadingHTTPServer
    thread: threading.Thread
    base_url: str
    temp_dir: tempfile.TemporaryDirectory

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls._orig_db_path = Config.SQLITE_DB_PATH
        Config.SQLITE_DB_PATH = Path(cls.temp_dir.name) / "test_edupay.db"
        init_database(Config.SQLITE_DB_PATH)

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), EduPayRequestHandler)
        port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        Config.SQLITE_DB_PATH = cls._orig_db_path
        cls.temp_dir.cleanup()

    def _req(self, method: str, path: str, body=None, token: str = ""):
        url = f"{self.base_url}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = Request(url, data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=15) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                if "application/json" in ctype:
                    return resp.status, json.loads(raw.decode("utf-8")), ctype
                return resp.status, raw, ctype
        except HTTPError as err:
            raw = err.read().decode("utf-8")
            return err.code, json.loads(raw), err.headers.get("Content-Type", "")

    def _login(self, email: str, password: str) -> str:
        status, data, _ = self._req("POST", "/api/auth/login", {"email": email, "password": password})
        self.assertEqual(status, 200, f"Login failed for {email}: {data}")
        return data["token"]

    def test_01_auth_and_rbac(self) -> None:
        # Unauthenticated rejected
        st, _, _ = self._req("GET", "/api/dashboard")
        self.assertEqual(st, 401)

        # Invalid password rejected
        st, _, _ = self._req("POST", "/api/auth/login", {"email": "admin@edupay.edu", "password": "WrongPassword"})
        self.assertEqual(st, 401)

        # Admin & Viewer logins succeed
        admin_tok = self._login("admin@edupay.edu", "Admin@123")
        viewer_tok = self._login("viewer@edupay.edu", "Viewer@123")

        # Viewer cannot create student
        st, _, _ = self._req(
            "POST",
            "/api/students",
            {
                "admission_no": "ADM-TEST-999",
                "name": "Test Viewer Block",
                "father_name": "Father",
                "mother_name": "Mother",
                "gender": "Male",
                "dob": "2015-01-01",
                "phone": "9999999999",
                "address": "Test Address",
                "class_id": 1,
                "section_id": 1,
                "admission_date": date.today().isoformat(),
            },
            token=viewer_tok,
        )
        self.assertEqual(st, 403)

        # Logout works
        st, data, _ = self._req("POST", "/api/auth/logout", {}, token=admin_tok)
        self.assertEqual(st, 200)
        self.assertIn("Logged out", data["message"])

    def test_02_dashboard_and_seed_data(self) -> None:
        tok = self._login("admin@edupay.edu", "Admin@123")
        st, dash, _ = self._req("GET", "/api/dashboard", token=tok)
        self.assertEqual(st, 200)
        self.assertGreaterEqual(dash["stats"]["total_students"], 24)
        self.assertGreater(dash["stats"]["total_collected"], 0)
        self.assertGreater(dash["stats"]["total_pending"], 0)
        self.assertGreater(dash["stats"]["todays_collection"], 0)
        self.assertEqual(len(dash["charts"]["monthly_collection"]), 8)

        # Global search
        st, gs, _ = self._req("GET", "/api/search?q=ADM-2026-001", token=tok)
        self.assertEqual(st, 200)
        self.assertEqual(len(gs["students"]), 1)

    def test_03_student_crud_and_constraints(self) -> None:
        tok = self._login("admin@edupay.edu", "Admin@123")
        st, cls_res, _ = self._req("GET", "/api/classes", token=tok)
        self.assertEqual(st, 200)
        cls1 = cls_res["items"][0]
        sec1 = cls1["sections"][0]

        # Create student
        st, created, _ = self._req(
            "POST",
            "/api/students",
            {
                "admission_no": "ADM-TEST-101",
                "name": "Karan Patel",
                "father_name": "Mahesh Patel",
                "mother_name": "Bhavna Patel",
                "gender": "Male",
                "dob": "2018-04-15",
                "phone": "9876543210",
                "email": "karan.p@example.com",
                "address": "10 College Road, Ahmedabad",
                "class_id": cls1["id"],
                "section_id": sec1["id"],
                "admission_date": date.today().isoformat(),
                "status": "Active",
                "auto_assign_fees": True,
            },
            token=tok,
        )
        self.assertEqual(st, 201)
        sid = created["student"]["id"]
        self.assertGreater(created["fee_summary"]["total_fees"], 0)

        # Duplicate admission_no rejected
        st, _, _ = self._req(
            "POST",
            "/api/students",
            {
                "admission_no": "ADM-TEST-101",
                "name": "Duplicate Kid",
                "father_name": "Father Name",
                "mother_name": "Mother Name",
                "gender": "Male",
                "dob": "2018-04-15",
                "phone": "9876543210",
                "address": "Test Address",
                "class_id": cls1["id"],
                "section_id": sec1["id"],
                "admission_date": date.today().isoformat(),
            },
            token=tok,
        )
        self.assertEqual(st, 409)

        # Update student
        st, updated, _ = self._req(
            "PUT",
            f"/api/students/{sid}",
            {
                "admission_no": "ADM-TEST-101",
                "name": "Karan M. Patel",
                "father_name": "Mahesh Patel",
                "mother_name": "Bhavna Patel",
                "gender": "Male",
                "dob": "2018-04-15",
                "phone": "9876543211",
                "email": "karan.p@example.com",
                "address": "10 College Road, Ahmedabad",
                "class_id": cls1["id"],
                "section_id": sec1["id"],
                "admission_date": date.today().isoformat(),
                "status": "Active",
            },
            token=tok,
        )
        self.assertEqual(st, 200)
        self.assertEqual(updated["student"]["name"], "Karan M. Patel")

        # Delete student (no payments yet -> allowed)
        st, del_res, _ = self._req("DELETE", f"/api/students/{sid}", token=tok)
        self.assertEqual(st, 200)

    def test_04_installment_billing_receipt_pdf_and_reversal(self) -> None:
        tok = self._login("admin@edupay.edu", "Admin@123")
        # Find an unpaid student (Myra Kapoor ADM-2026-006)
        st, stu_list, _ = self._req("GET", "/api/students?search=ADM-2026-006", token=tok)
        self.assertEqual(st, 200)
        myra = stu_list["items"][0]
        sid = myra["id"]
        initial_pending = myra["pending_balance"]
        self.assertGreater(initial_pending, 1000)

        # Overpayment must be rejected
        st, err, _ = self._req(
            "POST",
            "/api/payments",
            {
                "student_id": sid,
                "amount": initial_pending + 500,
                "payment_date": date.today().isoformat(),
                "payment_method": "UPI",
            },
            token=tok,
        )
        self.assertEqual(st, 400)
        self.assertIn("Overpayment", err["error"])

        # Installment 1: 5000 via UPI
        st, pay1, _ = self._req(
            "POST",
            "/api/payments",
            {
                "student_id": sid,
                "amount": "5000.00",
                "payment_date": date.today().isoformat(),
                "payment_method": "UPI",
                "transaction_reference": "TEST-UTR-5000",
                "remarks": "First installment",
            },
            token=tok,
        )
        self.assertEqual(st, 201)
        rc1 = pay1["receipt"]
        self.assertAlmostEqual(rc1["remaining_balance"], initial_pending - 5000.0, places=2)

        # Duplicate transaction_reference same student/date/amount blocked
        st, _, _ = self._req(
            "POST",
            "/api/payments",
            {
                "student_id": sid,
                "amount": "5000.00",
                "payment_date": date.today().isoformat(),
                "payment_method": "UPI",
                "transaction_reference": "TEST-UTR-5000",
            },
            token=tok,
        )
        self.assertEqual(st, 409)

        # Installment 2: 2000 via Cash
        st, pay2, _ = self._req(
            "POST",
            "/api/payments",
            {
                "student_id": sid,
                "amount": "2000.00",
                "payment_date": date.today().isoformat(),
                "payment_method": "Cash",
                "remarks": "Second installment",
            },
            token=tok,
        )
        self.assertEqual(st, 201)
        rc2 = pay2["receipt"]
        self.assertAlmostEqual(rc2["previously_paid"], 5000.0, places=2)
        self.assertAlmostEqual(rc2["remaining_balance"], initial_pending - 7000.0, places=2)

        # Receipt PDF generation
        st, pdf_bytes, ctype = self._req("GET", f"/api/receipts/{rc2['id']}/pdf", token=tok)
        self.assertEqual(st, 200)
        self.assertIn("application/pdf", ctype)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))

        # Reverse installment 2 and verify balance restores
        st, rev_res, _ = self._req(
            "POST",
            f"/api/payments/{rc2['id']}/reverse",
            {"reason": "Test reversal verification"},
            token=tok,
        )
        self.assertEqual(st, 200)

        st, billing_after, _ = self._req("GET", f"/api/billing/student/{sid}", token=tok)
        self.assertEqual(st, 200)
        self.assertAlmostEqual(billing_after["fee_summary"]["remaining_balance"], initial_pending - 5000.0, places=2)

    def test_05_reports_and_exports(self) -> None:
        tok = self._login("admin@edupay.edu", "Admin@123")
        for rtype in ("daily", "weekly", "monthly", "yearly", "class_wise", "student_wise", "pending", "payment_method"):
            st, rep, _ = self._req("GET", f"/api/reports?type={rtype}", token=tok)
            self.assertEqual(st, 200, f"Report {rtype} failed")
            self.assertIn("columns", rep)
            self.assertIn("rows", rep)

        # PDF, XLSX, CSV report exports
        st, pdf_b, ctype = self._req("GET", "/api/reports/export?type=class_wise&format=pdf", token=tok)
        self.assertEqual(st, 200)
        self.assertTrue(pdf_b.startswith(b"%PDF"))

        st, xlsx_b, ctype = self._req("GET", "/api/reports/export?type=class_wise&format=xlsx", token=tok)
        self.assertEqual(st, 200)
        self.assertTrue(xlsx_b.startswith(b"PK"))

        st, csv_b, ctype = self._req("GET", "/api/reports/export?type=class_wise&format=csv", token=tok)
        self.assertEqual(st, 200)
        self.assertIn("Class", csv_b.decode("utf-8"))

        # Payment history CSV export
        st, pcsv_b, _ = self._req("GET", "/api/payments/export", token=tok)
        self.assertEqual(st, 200)
        self.assertIn("Receipt Number", pcsv_b.decode("utf-8"))

    def test_06_classes_fee_structures_users_and_settings(self) -> None:
        tok = self._login("admin@edupay.edu", "Admin@123")

        # Create class & section & delete
        st, cls_res, _ = self._req("POST", "/api/classes", {"class_name": "Class 11", "sections": ["A", "B"]}, token=tok)
        self.assertEqual(st, 201)
        new_cls = next(c for c in cls_res["items"] if c["class_name"] == "Class 11")

        # Create fee structure for new class
        st, fs_res, _ = self._req(
            "POST",
            "/api/fee-structures",
            {
                "class_id": new_cls["id"],
                "fee_category_id": 2,
                "amount": "45000.00",
                "frequency": "Yearly",
                "academic_year": "2026-27",
                "due_date": "2026-12-30",
            },
            token=tok,
        )
        self.assertEqual(st, 201)
        st, _ = self._req("DELETE", f"/api/fee-structures/{fs_res['id']}", token=tok)[:2]
        self.assertEqual(st, 200)
        st, _ = self._req("DELETE", f"/api/classes/{new_cls['id']}", token=tok)[:2]
        self.assertEqual(st, 200)

        # Settings read & update
        st, s_res, _ = self._req("GET", "/api/settings", token=tok)
        self.assertEqual(st, 200)
        s = s_res["settings"]
        st, s_upd, _ = self._req("PUT", "/api/settings", s, token=tok)
        self.assertEqual(st, 200)

        # Users list & audit logs
        st, u_res, _ = self._req("GET", "/api/users", token=tok)
        self.assertEqual(st, 200)
        self.assertGreaterEqual(len(u_res["items"]), 4)
        st, a_res, _ = self._req("GET", "/api/audit-logs", token=tok)
        self.assertEqual(st, 200)
        self.assertGreater(len(a_res["items"]), 0)

        # Frontend static HTML & 1080p intro video + Range streaming
        st, html_bytes, ctype = self._req("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"edupay-intro-1080p.webm", html_bytes)

        st, poster_bytes, p_ctype = self._req("GET", "/assets/edupay-intro-poster.jpg")
        self.assertEqual(st, 200)
        self.assertIn("image/jpeg", p_ctype)
        self.assertGreater(len(poster_bytes), 10000)

        range_req = Request(f"{self.base_url}/assets/edupay-intro-1080p.webm", headers={"Range": "bytes=0-1023"})
        with urlopen(range_req, timeout=15) as rresp:
            self.assertEqual(rresp.status, 206)
            self.assertIn("video/webm", rresp.headers.get("Content-Type", ""))
            self.assertTrue(rresp.headers.get("Content-Range", "").startswith("bytes 0-1023/"))
            self.assertEqual(len(rresp.read()), 1024)


if __name__ == "__main__":
    unittest.main(verbosity=2)
