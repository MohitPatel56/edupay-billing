# EduPay Billing – Entity-Relationship (ER) Diagram & Relational Schema

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ PAYMENTS : "receives (received_by)"
    USERS ||--o{ AUDIT_LOGS : "performs (user_id)"
    CLASSES ||--o{ SECTIONS : "has (class_id)"
    CLASSES ||--o{ STUDENTS : "enrolls (class_id)"
    CLASSES ||--o{ FEE_STRUCTURES : "defines (class_id)"
    SECTIONS ||--o{ STUDENTS : "assigns (section_id)"
    FEE_CATEGORIES ||--o{ FEE_STRUCTURES : "categorizes (fee_category_id)"
    STUDENTS ||--o{ STUDENT_FEE_ASSIGNMENTS : "owes (student_id)"
    FEE_STRUCTURES ||--o{ STUDENT_FEE_ASSIGNMENTS : "instantiates (fee_structure_id)"
    STUDENTS ||--o{ PAYMENTS : "makes (student_id)"
    PAYMENTS ||--o{ PAYMENT_ALLOCATIONS : "splits_into (payment_id)"
    STUDENT_FEE_ASSIGNMENTS ||--o{ PAYMENT_ALLOCATIONS : "settled_by (student_fee_assignment_id)"

    USERS {
        int id PK
        varchar name
        varchar email UK
        varchar password_hash
        enum role
        enum status
        timestamp created_at
    }
    CLASSES {
        int id PK
        varchar class_name UK
        int sort_order
    }
    SECTIONS {
        int id PK
        varchar section_name
        int class_id FK
    }
    STUDENTS {
        int id PK
        varchar admission_no UK
        varchar name
        varchar father_name
        varchar mother_name
        enum gender
        date dob
        varchar phone
        varchar email
        text address
        int class_id FK
        int section_id FK
        date admission_date
        enum status
    }
    FEE_CATEGORIES {
        int id PK
        varchar category_name UK
        varchar description
    }
    FEE_STRUCTURES {
        int id PK
        int class_id FK
        int fee_category_id FK
        decimal amount
        enum frequency
        varchar academic_year
        date due_date
    }
    STUDENT_FEE_ASSIGNMENTS {
        int id PK
        int student_id FK
        int fee_structure_id FK
        decimal total_amount
        varchar academic_year
        date due_date
        enum status
    }
    PAYMENTS {
        int id PK
        int student_id FK
        date payment_date
        decimal total_amount
        enum payment_method
        varchar transaction_reference
        varchar receipt_no UK
        int received_by FK
        enum status
        varchar remarks
    }
    PAYMENT_ALLOCATIONS {
        int id PK
        int payment_id FK
        int student_fee_assignment_id FK
        decimal amount_allocated
    }
    AUDIT_LOGS {
        int id PK
        int user_id FK
        varchar action
        varchar entity_type
        int entity_id
        text details
        timestamp created_at
    }
```

## 2. Cardinality Summary

| Relationship | Cardinality | Purpose |
| :--- | :--- | :--- |
| `classes` → `sections` | 1 : N | Each class has multiple sections (A, B, C). |
| `classes` → `students` | 1 : N | Each class contains multiple enrolled students. |
| `sections` → `students` | 1 : N | Each section holds multiple students. |
| `classes` → `fee_structures` | 1 : N | Each class defines fees across multiple categories. |
| `fee_categories` → `fee_structures` | 1 : N | Each fee category is reused across classes. |
| `students` ↔ `fee_structures` | M : N | Resolved via `student_fee_assignments` associative entity. |
| `students` → `payments` | 1 : N | One student can make multiple installment payments. |
| `payments` ↔ `student_fee_assignments` | M : N | Resolved via `payment_allocations` so one payment can settle multiple fee items and one fee item can receive partial installments. |
| `users` → `payments` | 1 : N | Tracks which staff member collected each payment. |
| `users` → `audit_logs` | 1 : N | Tracks all logins, CRUD actions, and payment reversals. |
