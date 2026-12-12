"""HTTP server for EduPay Billing (REST API + Static Frontend)."""

from __future__ import annotations

import json
import mimetypes
import os
import re
import sqlite3
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

# Ensure package root is on sys.path when executed as `python backend/server.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import Config, FRONTEND_DIR
from backend.db import get_connection, init_database
from backend.handlers import (
    HttpError,
    handle_add_section,
    handle_assign_class_fees,
    handle_assign_student_to_class,
    handle_collect_payment,
    handle_create_class,
    handle_create_fee_category,
    handle_create_fee_structure,
    handle_create_student,
    handle_create_user,
    handle_dashboard,
    handle_delete_class,
    handle_delete_fee_structure,
    handle_delete_section,
    handle_delete_student,
    handle_export_payments_csv,
    handle_export_report,
    handle_get_payment_detail,
    handle_get_receipt,
    handle_get_receipt_pdf,
    handle_get_report,
    handle_get_settings,
    handle_get_student,
    handle_get_student_billing,
    handle_global_search,
    handle_list_audit_logs,
    handle_list_classes,
    handle_list_fee_categories,
    handle_list_fee_structures,
    handle_list_payments,
    handle_list_receipts,
    handle_list_students,
    handle_list_users,
    handle_login,
    handle_logout,
    handle_me,
    handle_pending_fees,
    handle_reverse_payment,
    handle_update_class,
    handle_update_fee_structure,
    handle_update_settings,
    handle_update_student,
    handle_update_user,
)
from backend.security import decode_jwt
from backend.validators import ValidationError

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("video/webm", ".webm")
mimetypes.add_type("image/jpeg", ".jpg")


class EduPayRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        # Keep console output clean and readable
        sys.stderr.write(f"[EduPay] {self.address_string()} - {format % args}\n")

    def _send_json(self, status: int, payload: Any) -> None:
        raw = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(self, status: int, data: bytes, content_type: str, filename: Optional[str] = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        if length > 2 * 1024 * 1024:
            raise HttpError(413, "Request payload too large.")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValidationError("JSON body must be an object.")
            return data
        except json.JSONDecodeError as exc:
            raise ValidationError("Invalid JSON request body.") from exc

    def _authenticate(self, query_params: Dict[str, list[str]]) -> Dict[str, Any]:
        auth_header = self.headers.get("Authorization", "")
        token = ""
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
        elif "token" in query_params and query_params["token"]:
            token = query_params["token"][0].strip()

        payload = decode_jwt(token)
        if not payload:
            raise HttpError(401, "Authentication required. Please log in again.")

        conn = get_connection()
        try:
            user = conn.execute(
                "SELECT id, name, email, role, status FROM users WHERE id = ?",
                (payload["sub"],),
            ).fetchone()
            if not user or user["status"] != "Active":
                raise HttpError(401, "Account is inactive or no longer exists.")
            return dict(user)
        finally:
            conn.close()

    def _serve_static(self, rel_path: str) -> None:
        clean = rel_path.lstrip("/")
        if not clean:
            clean = "index.html"
        target = (FRONTEND_DIR / clean).resolve()
        if not str(target).startswith(str(FRONTEND_DIR.resolve())):
            self._send_json(403, {"error": "Forbidden"})
            return
        if not target.exists() or target.is_dir():
            target = FRONTEND_DIR / "index.html"
        data = target.read_bytes()
        total_len = len(data)
        ctype, _ = mimetypes.guess_type(str(target))
        content_type = ctype or "application/octet-stream"

        range_header = self.headers.get("Range")
        if range_header and range_header.startswith("bytes="):
            try:
                spec = range_header.replace("bytes=", "", 1).split(",")[0].strip()
                start_s, end_s = spec.split("-", 1)
                start = int(start_s) if start_s else 0
                end = int(end_s) if end_s else total_len - 1
                start = max(0, min(start, total_len - 1))
                end = max(start, min(end, total_len - 1))
                chunk = data[start : end + 1]
                self.send_response(206)
                self.send_header("Content-Type", content_type)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{total_len}")
                self.send_header("Content-Length", str(len(chunk)))
                self.end_headers()
                self.wfile.write(chunk)
                return
            except Exception:
                pass

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(total_len))
        self.end_headers()
        self.wfile.write(data)

    def _dispatch(self, method: str) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if not path.startswith("/api/"):
            if method == "GET":
                self._serve_static(path)
            else:
                self._send_json(405, {"error": "Method not allowed."})
            return

        try:
            # Public endpoints
            if path == "/api/health" and method == "GET":
                self._send_json(200, {"status": "ok", "app": Config.APP_NAME})
                return
            if path == "/api/auth/login" and method == "POST":
                body = self._read_json_body()
                self._send_json(200, handle_login(body))
                return

            # Protected endpoints
            user = self._authenticate(query)

            if path == "/api/auth/logout" and method == "POST":
                self._send_json(200, handle_logout(user))
                return
            if path == "/api/auth/me" and method == "GET":
                self._send_json(200, handle_me(user))
                return

            if path == "/api/dashboard" and method == "GET":
                self._send_json(200, handle_dashboard())
                return
            if path == "/api/search" and method == "GET":
                self._send_json(200, handle_global_search(query))
                return

            # Students
            if path == "/api/students":
                if method == "GET":
                    self._send_json(200, handle_list_students(query))
                    return
                if method == "POST":
                    self._send_json(201, handle_create_student(user, self._read_json_body()))
                    return
            m = re.fullmatch(r"/api/students/(\d+)", path)
            if m:
                sid = int(m.group(1))
                if method == "GET":
                    self._send_json(200, handle_get_student(sid))
                    return
                if method == "PUT":
                    self._send_json(200, handle_update_student(user, sid, self._read_json_body()))
                    return
                if method == "DELETE":
                    self._send_json(200, handle_delete_student(user, sid))
                    return

            # Classes & Sections
            if path == "/api/classes":
                if method == "GET":
                    self._send_json(200, handle_list_classes())
                    return
                if method == "POST":
                    self._send_json(201, handle_create_class(user, self._read_json_body()))
                    return
            m = re.fullmatch(r"/api/classes/(\d+)", path)
            if m:
                cid = int(m.group(1))
                if method == "PUT":
                    self._send_json(200, handle_update_class(user, cid, self._read_json_body()))
                    return
                if method == "DELETE":
                    self._send_json(200, handle_delete_class(user, cid))
                    return
            m = re.fullmatch(r"/api/classes/(\d+)/sections", path)
            if m and method == "POST":
                self._send_json(201, handle_add_section(user, int(m.group(1)), self._read_json_body()))
                return
            m = re.fullmatch(r"/api/classes/(\d+)/assign-student", path)
            if m and method == "POST":
                self._send_json(200, handle_assign_student_to_class(user, int(m.group(1)), self._read_json_body()))
                return
            m = re.fullmatch(r"/api/sections/(\d+)", path)
            if m and method == "DELETE":
                self._send_json(200, handle_delete_section(user, int(m.group(1))))
                return

            # Fee Categories & Structures
            if path == "/api/fee-categories":
                if method == "GET":
                    self._send_json(200, handle_list_fee_categories())
                    return
                if method == "POST":
                    self._send_json(201, handle_create_fee_category(user, self._read_json_body()))
                    return
            if path == "/api/fee-structures":
                if method == "GET":
                    self._send_json(200, handle_list_fee_structures(query))
                    return
                if method == "POST":
                    self._send_json(201, handle_create_fee_structure(user, self._read_json_body()))
                    return
            if path == "/api/fee-structures/assign-class" and method == "POST":
                self._send_json(200, handle_assign_class_fees(user, self._read_json_body()))
                return
            m = re.fullmatch(r"/api/fee-structures/(\d+)", path)
            if m:
                fsid = int(m.group(1))
                if method == "PUT":
                    self._send_json(200, handle_update_fee_structure(user, fsid, self._read_json_body()))
                    return
                if method == "DELETE":
                    self._send_json(200, handle_delete_fee_structure(user, fsid))
                    return

            # Billing & Payments
            m = re.fullmatch(r"/api/billing/student/(\d+)", path)
            if m and method == "GET":
                self._send_json(200, handle_get_student_billing(int(m.group(1))))
                return
            if path == "/api/pending-fees" and method == "GET":
                self._send_json(200, handle_pending_fees(query))
                return
            if path == "/api/payments":
                if method == "GET":
                    self._send_json(200, handle_list_payments(query))
                    return
                if method == "POST":
                    self._send_json(201, handle_collect_payment(user, self._read_json_body()))
                    return
            if path == "/api/payments/export" and method == "GET":
                csv_bytes = handle_export_payments_csv(query)
                self._send_bytes(200, csv_bytes, "text/csv; charset=utf-8", "edupay_payment_history.csv")
                return
            m = re.fullmatch(r"/api/payments/(\d+)", path)
            if m and method == "GET":
                self._send_json(200, handle_get_payment_detail(int(m.group(1))))
                return
            m = re.fullmatch(r"/api/payments/(\d+)/reverse", path)
            if m and method == "POST":
                self._send_json(200, handle_reverse_payment(user, int(m.group(1)), self._read_json_body()))
                return

            # Receipts
            if path == "/api/receipts" and method == "GET":
                self._send_json(200, handle_list_receipts(query))
                return
            m = re.fullmatch(r"/api/receipts/(\d+)", path)
            if m and method == "GET":
                self._send_json(200, handle_get_receipt(int(m.group(1))))
                return
            m = re.fullmatch(r"/api/receipts/(\d+)/pdf", path)
            if m and method == "GET":
                pdf_bytes, fname = handle_get_receipt_pdf(int(m.group(1)))
                self._send_bytes(200, pdf_bytes, "application/pdf", fname)
                return

            # Reports
            if path == "/api/reports" and method == "GET":
                self._send_json(200, handle_get_report(query))
                return
            if path == "/api/reports/export" and method == "GET":
                data, ctype, fname = handle_export_report(query)
                self._send_bytes(200, data, ctype, fname)
                return

            # Users & Audit Logs & Settings
            if path == "/api/users":
                if method == "GET":
                    self._send_json(200, handle_list_users(user))
                    return
                if method == "POST":
                    self._send_json(201, handle_create_user(user, self._read_json_body()))
                    return
            m = re.fullmatch(r"/api/users/(\d+)", path)
            if m and method == "PUT":
                self._send_json(200, handle_update_user(user, int(m.group(1)), self._read_json_body()))
                return
            if path == "/api/audit-logs" and method == "GET":
                self._send_json(200, handle_list_audit_logs(user))
                return
            if path == "/api/settings":
                if method == "GET":
                    self._send_json(200, handle_get_settings())
                    return
                if method == "PUT":
                    self._send_json(200, handle_update_settings(user, self._read_json_body()))
                    return

            self._send_json(404, {"error": f"Endpoint {path} not found."})

        except ValidationError as exc:
         self._send_json(400, {"error": str(exc)})
     except HttpError as exc:
         self._send_json(exc.status, {"error": exc.message})
     except sqlite3.IntegrityError as exc:
         self._send_json(409, {"error": f"Database constraint error: {exc}"})
     except Exception as exc:
         if exc.__class__.__name__ == "IntegrityError":
             self._send_json(409, {"error": f"Database constraint error: {exc}"})
             return
         sys.stderr.write(f"[EduPay ERROR] {exc}\n")
         self._send_json(500, {"error": f"Internal server error: {exc}"})

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PUT(self) -> None:
        self._dispatch("PUT")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")


def run_server(host: Optional[str] = None, port: Optional[int] = None) -> None:
    init_database()
    bind_host = host or os.environ.get("HOST", "0.0.0.0")
    bind_port = port or int(os.environ.get("PORT", Config.PORT))
    server = ThreadingHTTPServer((bind_host, bind_port), EduPayRequestHandler)
    print(f"EduPay Billing server running at http://{bind_host}:{bind_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down EduPay Billing server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()