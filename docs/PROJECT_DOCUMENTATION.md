# EduPay – School Fees & Billing Management System
## Academic DBMS Project Documentation

**Project Name:** EduPay Billing (`edupay billing`)  
**Host / Author:** Mohit Patel  

---

## 1. Project Abstract

**EduPay Billing** is a relational-database-driven web application built to modernize and automate fee administration in educational institutions. Traditional manual ledgers and disconnected spreadsheets suffer from calculation errors, duplicate receipt numbers, missing partial-installment histories, and lack of financial accountability. EduPay replaces those workflows with a centralized, normalized relational database backed by ACID transactions, role-based access control, automated fee assignment, installment-aware payment allocation, printable/downloadable PDF receipts, and real-time analytics.

---

## 2. Problem Statement

Schools manage hundreds of students across multiple classes and fee heads (Tuition, Laboratory, Transport, Library, Examination, Sports, Admission, and Other Charges). Manual or spreadsheet-based fee tracking faces four major problems:
1. **Inconsistent Balances:** Partial payments and multiple installments across different fee categories often lead to miscalculated pending balances.
2. **Receipt & Reference Collisions:** Paper receipts or unindexed files risk duplicate receipt numbers and lost proof of payment.
3. **Lack of Overdue Visibility:** Administrators cannot quickly filter unpaid vs. partially paid vs. overdue students by class.
4. **No Financial Audit Trail:** Deleting or editing past payment rows destroys financial accountability.

---

## 3. Project Objectives

- Design a **Third Normal Form (3NF)** relational database schema with strict primary keys, foreign keys, unique constraints, and `DECIMAL` precision for currency.
- Implement secure staff authentication using salted password hashing and signed **JWT** tokens with Role-Based Access Control (`Super Admin`, `Admin`, `Accountant`, `Viewer`).
- Support complete CRUD operations for Students, Classes & Sections, Fee Categories, and Fee Structures.
- Process fee payments inside **ACID database transactions** preventing overpayment and duplicate references.
- Automatically generate unique official receipts exportable as **PDF** and printable via browser print layout.
- Provide immutable payment history with an **audit-logged reversal mechanism** instead of hard deletion.
- Deliver real-time KPIs, interactive charts, and exportable reports (**PDF**, **Excel `.xlsx`**, **CSV**).

---

## 4. Scope of the Project

The system covers administrative and accounting workflows for K-12 schools (Nursery through Class 12):
- Student admission & profile directory
- Class & section structuring
- Multi-frequency fee structure configuration (Monthly, Quarterly, Half-Yearly, Yearly, One-Time)
- Fee collection counter (Cash, UPI, Card, Bank Transfer)
- Pending & overdue dues monitoring
- Receipt archival & PDF generation
- Daily, Weekly, Monthly, Yearly, Class-wise, Student-wise, Pending, and Payment Method reports
- Staff user management & system audit logging

---

## 5. Software and Hardware Requirements

### Software Requirements
- **Operating System:** Windows 10/11, macOS, or Linux
- **Runtime:** Python 3.12+ (with Pillow & OpenPyXL) or MySQL 8.0 Server
- **Database:** SQLite 3 (built-in) / MySQL 8.0 (`database/schema.sql`)
- **Browser:** Modern Chromium, Firefox, or Edge browser

### Hardware Requirements
- **Processor:** Dual-core 2.0 GHz or higher
- **Memory:** 4 GB RAM minimum (8 GB recommended)
- **Storage:** 200 MB free disk space

---

## 6. Technology Stack

- **Frontend:** HTML5, CSS3 (Navy/Sky-Blue Design System), Modular ES6 JavaScript, Inline Lucide SVG Icons, HTML5 Canvas Charts
- **Backend:** Python 3.12 `ThreadingHTTPServer`, RESTful JSON APIs, `hashlib.scrypt` salted password hashing, HS256 JWT authentication, `decimal.Decimal` financial arithmetic
- **Database:** SQLite 3 (default local runtime with `PRAGMA foreign_keys = ON`) + MySQL 8.0 schema/seed parity (`database/schema.sql`, `database/seed.sql`)
- **Document Exports:** Pillow (PDF Receipt & Report generator), OpenPyXL (`.xlsx`), Python `csv` module (`.csv`)

---

## 7. Database Schema & Relational Schema

### Relational Schema Notation
- `users(id PK, name, email UK, password_hash, role, status, created_at)`
- `classes(id PK, class_name UK, sort_order, created_at)`
- `sections(id PK, section_name, class_id FK->classes.id, created_at)`
- `students(id PK, admission_no UK, name, father_name, mother_name, gender, dob, phone, email, address, class_id FK->classes.id, section_id FK->sections.id, admission_date, status, created_at)`
- `fee_categories(id PK, category_name UK, description)`
- `fee_structures(id PK, class_id FK->classes.id, fee_category_id FK->fee_categories.id, amount, frequency, academic_year, due_date, created_at)`
- `student_fee_assignments(id PK, student_id FK->students.id, fee_structure_id FK->fee_structures.id, total_amount, academic_year, due_date, status, created_at)`
- `payments(id PK, student_id FK->students.id, payment_date, total_amount, payment_method, transaction_reference, receipt_no UK, received_by FK->users.id, status, remarks, created_at)`
- `payment_allocations(id PK, payment_id FK->payments.id, student_fee_assignment_id FK->student_fee_assignments.id, amount_allocated)`
- `audit_logs(id PK, user_id FK->users.id, action, entity_type, entity_id, details, created_at)`
- `school_settings(id PK, school_name, school_address, school_phone, school_email, academic_year, currency_symbol, receipt_prefix, updated_at)`

---

## 8. ER Diagram

See [ER_DIAGRAM.md](./ER_DIAGRAM.md) for the full Mermaid ER diagram and cardinality table.

---

## 9. Data Flow Diagrams (DFD Level 0 & Level 1)

### DFD Level 0 (Context Diagram)

```mermaid
flowchart LR
    Admin(["School Admin / Accountant"]) -->|Login, Student & Fee Inputs| System["EduPay Billing System"]
    System -->|Dashboard KPIs, Receipts, Reports| Admin
    System <-->|Read/Write Relational Records| DB[("Relational Database")]
```

### DFD Level 1 (Core Processes)

```mermaid
flowchart TD
    User(["Admin / Accountant"]) -->|Credentials| P1["1.0 Authenticate & Verify JWT"]
    P1 <--> D1[("users / audit_logs")]

    User -->|Student & Class Data| P2["2.0 Student & Class Management"]
    P2 <--> D2[("classes, sections, students")]

    User -->|Fee Rules| P3["3.0 Fee Structure & Assignment"]
    P3 <--> D3[("fee_categories, fee_structures, student_fee_assignments")]

    User -->|Payment & Method| P4["4.0 ACID Fee Collection & Allocation"]
    P4 <--> D3
    P4 <--> D4[("payments, payment_allocations")]
    P4 -->|Receipt Data| P5["5.0 PDF Receipt & Report Generator"]
    P5 -->|PDF / Excel / CSV| User
```

---

## 10. Use Case Diagram

```mermaid
flowchart LR
    SuperAdmin(["Super Admin / Admin"])
    Accountant(["Accountant"])
    Viewer(["Viewer"])

    UC1(["Login / Logout"])
    UC2(["Manage Students & Classes"])
    UC3(["Configure Fee Structures"])
    UC4(["Collect Fees & Issue Receipts"])
    UC5(["Reverse Incorrect Payment"])
    UC6(["View Dashboard & Export Reports"])
    UC7(["Manage Users & View Audit Logs"])

    SuperAdmin --- UC1
    SuperAdmin --- UC2
    SuperAdmin --- UC3
    SuperAdmin --- UC4
    SuperAdmin --- UC5
    SuperAdmin --- UC6
    SuperAdmin --- UC7

    Accountant --- UC1
    Accountant --- UC4
    Accountant --- UC6

    Viewer --- UC1
    Viewer --- UC6
```

---

## 11. SQL `CREATE TABLE` Statements

The complete MySQL 8.0 DDL script is maintained in [database/schema.sql](../database/schema.sql), and its 1:1 SQLite 3 counterpart is in [database/sqlite_schema.sql](../database/sqlite_schema.sql).

---

## 12. Sample SQL Queries (Joins, Aggregates, Subqueries)

```sql
-- 1. Student Pending Balance Summary using LEFT JOIN & Aggregates
SELECT
    s.admission_no,
    s.name,
    c.class_name,
    COALESCE(SUM(sfa.total_amount), 0) AS total_billed,
    COALESCE((
        SELECT SUM(p.total_amount)
        FROM payments p
        WHERE p.student_id = s.id AND p.status = 'Completed'
    ), 0) AS total_paid
FROM students s
JOIN classes c ON c.id = s.class_id
LEFT JOIN student_fee_assignments sfa ON sfa.student_id = s.id
WHERE s.status = 'Active'
GROUP BY s.id, s.admission_no, s.name, c.class_name;

-- 2. Class-Wise Collection Breakdown
SELECT
    c.class_name,
    COUNT(DISTINCT s.id) AS active_students,
    COALESCE(SUM(sfa.total_amount), 0) AS total_billed,
    COALESCE(SUM(pa.amount_allocated), 0) AS total_collected
FROM classes c
LEFT JOIN students s ON s.class_id = c.id AND s.status = 'Active'
LEFT JOIN student_fee_assignments sfa ON sfa.student_id = s.id
LEFT JOIN payment_allocations pa ON pa.student_fee_assignment_id = sfa.id
LEFT JOIN payments p ON p.id = pa.payment_id AND p.status = 'Completed'
GROUP BY c.id, c.class_name
ORDER BY c.sort_order;

-- 3. Payment Method Summary (SUM, COUNT, AVG)
SELECT
    payment_method,
    COUNT(*) AS transaction_count,
    SUM(total_amount) AS total_collected,
    AVG(total_amount) AS average_payment
FROM payments
WHERE status = 'Completed'
GROUP BY payment_method;
```

---

## 13. Normalization Explanation (1NF, 2NF, 3NF)

1. **First Normal Form (1NF):**
   Every table stores atomic values with no repeating groups or multi-valued attributes. For example, instead of storing comma-separated fee categories inside `payments`, each payment is broken down into atomic rows in `payment_allocations`.
2. **Second Normal Form (2NF):**
   All non-key columns depend on the entire primary key. Composite unique relationships (such as `class_id + section_name` in `sections`, and `payment_id + student_fee_assignment_id` in `payment_allocations`) use surrogate integer PKs and ensure attributes like `amount_allocated` depend on both `payment_id` and `student_fee_assignment_id`.
3. **Third Normal Form (3NF):**
   No transitive dependencies exist. `students` stores `class_id` and `section_id` rather than duplicating `class_name` or `section_name`. `fee_structures` references `fee_categories(id)` rather than repeating category descriptions. Payment collector names come from `users` via `received_by` FK.

---

## 14. Testing and Validation

- **Input Validation:** Backend enforces email regex, phone length, ISO dates, enum validation, unique `admission_no` and `receipt_no`, and positive `Decimal` amounts.
- **Financial Integrity Tests:** Verified full payments, partial payments, multiple installments, overpayment rejection, duplicate reference rejection, and payment reversal recalculating pending balances.
- **Automated Test Suite:** `tests/test_api.py` tests auth, RBAC, CRUD, fee assignment, collection, receipts, PDF/Excel/CSV exports, reports, and reversals end-to-end.

---

## 15. Conclusion

EduPay Billing successfully demonstrates core Database Management System principles—normalized 3NF schema design, referential integrity, ACID transactions, indexing, SQL joins, and aggregate reporting—inside a production-style web application.

---

## 16. Future Enhancements

- Online payment gateway integration (Razorpay / Stripe webhooks)
- Automated SMS / Email fee due reminders for parents
- Bulk student CSV/Excel import wizard
- Multi-campus / multi-branch school isolation
