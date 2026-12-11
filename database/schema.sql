-- ============================================================================
-- EduPay - School Fees & Billing Management System
-- MySQL 8.0 Relational Database Schema (3NF Normalized)
-- Author / Host: Mohit Patel
-- ============================================================================

CREATE DATABASE IF NOT EXISTS edupay_billing
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE edupay_billing;

-- 1. Users (Admins, Accountants, Viewers)
CREATE TABLE IF NOT EXISTS users (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('Super Admin', 'Admin', 'Accountant', 'Viewer') NOT NULL DEFAULT 'Admin',
    status ENUM('Active', 'Inactive') NOT NULL DEFAULT 'Active',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_role (role),
    INDEX idx_users_status (status)
) ENGINE=InnoDB;

-- 2. Classes
CREATE TABLE IF NOT EXISTS classes (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    class_name VARCHAR(60) NOT NULL UNIQUE,
    sort_order INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 3. Sections (One-to-Many: classes -> sections)
CREATE TABLE IF NOT EXISTS sections (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    section_name VARCHAR(30) NOT NULL,
    class_id INT UNSIGNED NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sections_class
        FOREIGN KEY (class_id) REFERENCES classes(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    UNIQUE KEY uq_class_section (class_id, section_name),
    INDEX idx_sections_class_id (class_id)
) ENGINE=InnoDB;

-- 4. Students
CREATE TABLE IF NOT EXISTS students (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    admission_no VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(140) NOT NULL,
    father_name VARCHAR(140) NOT NULL,
    mother_name VARCHAR(140) NOT NULL,
    gender ENUM('Male', 'Female', 'Other') NOT NULL,
    dob DATE NOT NULL,
    phone VARCHAR(25) NOT NULL,
    email VARCHAR(160) NULL,
    address TEXT NOT NULL,
    class_id INT UNSIGNED NOT NULL,
    section_id INT UNSIGNED NOT NULL,
    admission_date DATE NOT NULL,
    status ENUM('Active', 'Inactive') NOT NULL DEFAULT 'Active',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_students_class
        FOREIGN KEY (class_id) REFERENCES classes(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_students_section
        FOREIGN KEY (section_id) REFERENCES sections(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX idx_students_name (name),
    INDEX idx_students_class_section (class_id, section_id),
    INDEX idx_students_status (status)
) ENGINE=InnoDB;

-- 5. Fee Categories
CREATE TABLE IF NOT EXISTS fee_categories (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(255) NULL
) ENGINE=InnoDB;

-- 6. Fee Structures (Class + Fee Category + Academic Year)
CREATE TABLE IF NOT EXISTS fee_structures (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    class_id INT UNSIGNED NOT NULL,
    fee_category_id INT UNSIGNED NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    frequency ENUM('Monthly', 'Quarterly', 'Half-Yearly', 'Yearly', 'One-Time') NOT NULL DEFAULT 'Yearly',
    academic_year VARCHAR(20) NOT NULL,
    due_date DATE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_fee_structures_amount CHECK (amount > 0),
    CONSTRAINT fk_fee_structures_class
        FOREIGN KEY (class_id) REFERENCES classes(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fee_structures_category
        FOREIGN KEY (fee_category_id) REFERENCES fee_categories(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    UNIQUE KEY uq_class_category_year (class_id, fee_category_id, academic_year, frequency),
    INDEX idx_fee_structures_class_year (class_id, academic_year)
) ENGINE=InnoDB;

-- 7. Student Fee Assignments
CREATE TABLE IF NOT EXISTS student_fee_assignments (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    student_id INT UNSIGNED NOT NULL,
    fee_structure_id INT UNSIGNED NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    academic_year VARCHAR(20) NOT NULL,
    due_date DATE NOT NULL,
    status ENUM('Paid', 'Partially Paid', 'Unpaid', 'Overdue') NOT NULL DEFAULT 'Unpaid',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_sfa_total_amount CHECK (total_amount > 0),
    CONSTRAINT fk_sfa_student
        FOREIGN KEY (student_id) REFERENCES students(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_sfa_fee_structure
        FOREIGN KEY (fee_structure_id) REFERENCES fee_structures(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    UNIQUE KEY uq_student_fee_structure (student_id, fee_structure_id),
    INDEX idx_sfa_student_status (student_id, status),
    INDEX idx_sfa_due_date (due_date)
) ENGINE=InnoDB;

-- 8. Payments (Immutable financial ledger; corrections use status='Reversed' + audit_logs)
CREATE TABLE IF NOT EXISTS payments (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    student_id INT UNSIGNED NOT NULL,
    payment_date DATE NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    payment_method ENUM('Cash', 'UPI', 'Card', 'Bank Transfer') NOT NULL,
    transaction_reference VARCHAR(120) NULL,
    receipt_no VARCHAR(50) NOT NULL UNIQUE,
    received_by INT UNSIGNED NOT NULL,
    status ENUM('Completed', 'Reversed') NOT NULL DEFAULT 'Completed',
    remarks VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_payments_amount CHECK (total_amount > 0),
    CONSTRAINT fk_payments_student
        FOREIGN KEY (student_id) REFERENCES students(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_payments_user
        FOREIGN KEY (received_by) REFERENCES users(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX idx_payments_student (student_id),
    INDEX idx_payments_date (payment_date),
    INDEX idx_payments_method (payment_method),
    INDEX idx_payments_status (status)
) ENGINE=InnoDB;

-- 9. Payment Allocations (Many-to-Many bridge: payments <-> student_fee_assignments)
CREATE TABLE IF NOT EXISTS payment_allocations (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    payment_id INT UNSIGNED NOT NULL,
    student_fee_assignment_id INT UNSIGNED NOT NULL,
    amount_allocated DECIMAL(12, 2) NOT NULL,
    CONSTRAINT chk_alloc_amount CHECK (amount_allocated > 0),
    CONSTRAINT fk_alloc_payment
        FOREIGN KEY (payment_id) REFERENCES payments(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_alloc_sfa
        FOREIGN KEY (student_fee_assignment_id) REFERENCES student_fee_assignments(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    UNIQUE KEY uq_payment_assignment (payment_id, student_fee_assignment_id),
    INDEX idx_alloc_sfa (student_fee_assignment_id)
) ENGINE=InnoDB;

-- 10. Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NULL,
    action VARCHAR(80) NOT NULL,
    entity_type VARCHAR(60) NOT NULL,
    entity_id INT UNSIGNED NULL,
    details TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_audit_entity (entity_type, entity_id),
    INDEX idx_audit_created (created_at)
) ENGINE=InnoDB;

-- 11. School Settings (Single-row configuration for receipts & billing)
CREATE TABLE IF NOT EXISTS school_settings (
    id INT UNSIGNED PRIMARY KEY,
    school_name VARCHAR(160) NOT NULL,
    school_address TEXT NOT NULL,
    school_phone VARCHAR(40) NOT NULL,
    school_email VARCHAR(160) NOT NULL,
    academic_year VARCHAR(20) NOT NULL,
    currency_symbol VARCHAR(10) NOT NULL DEFAULT '₹',
    receipt_prefix VARCHAR(20) NOT NULL DEFAULT 'EDU-RCPT',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;
