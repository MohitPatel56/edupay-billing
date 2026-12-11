# EduPay – School Fees & Billing Management System

**Website Name:** EduPay Billing  
**Host / Author:** Mohit Patel  
**Project Type:** Academic DBMS Full-Stack Web Application  

EduPay Billing is a complete, database-backed school fees and billing management system designed for school administrators and accountants. It manages student records, classes & sections, multi-category fee structures, student fee assignments, full/partial/installment fee collection, automatic official PDF receipts, pending & overdue tracking, immutable payment ledgers with audit-logged reversals, and exportable analytical reports.

---

## Technology Stack & Runtime Note

- **Frontend:** Modular ES6+ JavaScript SPA, Custom Responsive Navy/Sky-Blue Design System (`frontend/css/styles.css`), Inline Lucide SVG Icons (`frontend/js/icons.js`), HiDPI HTML5 Canvas Charts (`frontend/js/charts.js`), Print-Optimized Receipts.
- **Backend:** Python 3.12 REST API (`ThreadingHTTPServer` in `backend/server.py`), HS256 JWT Authentication & Salted `scrypt` Password Hashing (`backend/security.py`), `Decimal` Financial Math (`backend/db.py`), PDF/Excel/CSV Export Engine (`backend/pdf_export.py` using Pillow & OpenPyXL). *(Node.js is not installed in this environment, so an equivalent Python 3.12 backend + SQLite 3 relational database is configured as the out-of-the-box runtime while preserving full 1:1 MySQL 8.0 schema and seed files.)*
- **Relational Database:** SQLite 3 (default zero-setup runtime with `PRAGMA foreign_keys = ON` and ACID transactions) + complete **MySQL 8.0** DDL & seed scripts (`database/schema.sql`, `database/seed.sql`).

---

## Quick Start (Run Locally)

1. Navigate to the project folder:
   ```powershell
   cd C:\Users\patel\.gemini\antigravity\scratch\edupay-billing
   ```
2. Review `.env` (already created from `.env.example`):
   ```ini
   PORT=8080
   HOST=127.0.0.1
   ```
3. Start the server (automatically initializes and seeds the relational database on first launch):
   ```powershell
   python backend/server.py
   ```
4. Open your browser at:
   **http://127.0.0.1:8080**

---

## Demo Login Credentials

| Role | Email | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Super Admin** | `admin@edupay.edu` | `Admin@123` | Full access: CRUD, Billing, Reversals, Users, Settings |
| **Accountant** | `accounts@edupay.edu` | `Accounts@123` | View records, Collect Fees, Print/Export Receipts & Reports |
| **Viewer** | `viewer@edupay.edu` | `Viewer@123` | Read-only access to Dashboards & Reports |

---

## MySQL 8.0 Setup (Optional External DB)

If you want to inspect or import the relational schema into MySQL 8.0 directly (e.g., in MySQL Workbench):
1. Execute `database/schema.sql` to create the `edupay_billing` database and all 11 normalized tables.
2. Execute `database/seed.sql` to load sample classes, fee structures, students, and transactions.

---

## Project Structure

```text
edupay-billing/
├── .env.example              # Environment configuration template
├── README.md                 # Setup & usage guide
├── database/
│   ├── schema.sql            # MySQL 8.0 normalized relational schema
│   ├── seed.sql              # MySQL 8.0 sample dataset
│   └── sqlite_schema.sql     # SQLite 3 1:1 relational schema
├── backend/
│   ├── config.py             # Environment loader
│   ├── db.py                 # DB connections, ACID transactions, Decimal helpers
│   ├── security.py           # Salted scrypt hashing & HS256 JWT tokens
│   ├── validators.py         # Strict backend input validation
│   ├── seed_data.py          # Programmatic demo seeder (24 students, 9 classes, 8 categories)
│   ├── pdf_export.py         # PDF receipt/report, Excel (.xlsx), and CSV exporters
│   ├── handlers.py           # REST API business logic for all 12 modules
│   └── server.py             # HTTP server serving /api/* & static frontend
├── frontend/
│   ├── index.html            # Application shell
│   ├── css/styles.css        # Navy/Sky Blue responsive UI & print styles
│   └── js/                   # Modular SPA pages, charts, icons, API client
├── docs/
│   ├── ER_DIAGRAM.md         # Entity-Relationship diagram & schema summary
│   └── PROJECT_DOCUMENTATION.md # Complete academic DBMS report
└── tests/
    └── test_api.py           # End-to-end automated API & DB test suite
```

---

## Running Automated Tests

```powershell
python tests/test_api.py
```
