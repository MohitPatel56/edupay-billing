-- ============================================================================
-- EduPay - School Fees & Billing Management System
-- MySQL 8.0 Seed Data Script
-- Note: For live demo credentials, see README.md (admin@edupay.edu / Admin@123).
-- ============================================================================

USE edupay_billing;

INSERT INTO school_settings (
    id, school_name, school_address, school_phone, school_email,
    academic_year, currency_symbol, receipt_prefix
) VALUES (
    1,
    'EduPay Academy & Public School',
    '42 Knowledge Park, Sector 18, Ahmedabad, Gujarat 380015',
    '+91 79 2640 8821',
    'billing@edupay.edu',
    '2026-27',
    '₹',
    'EDU-RCPT'
) ON DUPLICATE KEY UPDATE school_name = VALUES(school_name);

-- Password hashes below are bcrypt-formatted demo placeholders; the application
-- seed script (backend/seed_data.py) generates live salted scrypt hashes.
INSERT INTO users (id, name, email, password_hash, role, status) VALUES
(1, 'Mohit Patel', 'admin@edupay.edu', '$2b$12$DemoSeedHashAdmin123ReplaceViaAppSeed000000000000000000', 'Super Admin', 'Active'),
(2, 'Priya Sharma', 'priya.admin@edupay.edu', '$2b$12$DemoSeedHashAdmin123ReplaceViaAppSeed000000000000000000', 'Admin', 'Active'),
(3, 'Rakesh Verma', 'accounts@edupay.edu', '$2b$12$DemoSeedHashAccounts123ReplaceViaAppSeed000000000000000', 'Accountant', 'Active'),
(4, 'Sneha Joshi', 'viewer@edupay.edu', '$2b$12$DemoSeedHashViewer123ReplaceViaAppSeed000000000000000000', 'Viewer', 'Active');

INSERT INTO classes (id, class_name, sort_order) VALUES
(1, 'Nursery', 1),
(2, 'LKG', 2),
(3, 'UKG', 3),
(4, 'Class 1', 4),
(5, 'Class 3', 5),
(6, 'Class 5', 6),
(7, 'Class 8', 7),
(8, 'Class 10', 8),
(9, 'Class 12', 9);

INSERT INTO sections (id, section_name, class_id) VALUES
(1, 'A', 1), (2, 'B', 1),
(3, 'A', 2), (4, 'B', 2),
(5, 'A', 3), (6, 'B', 3),
(7, 'A', 4), (8, 'B', 4),
(9, 'A', 5), (10, 'B', 5),
(11, 'A', 6), (12, 'B', 6),
(13, 'A', 7), (14, 'B', 7),
(15, 'A', 8), (16, 'B', 8),
(17, 'A', 9), (18, 'B', 9);

INSERT INTO fee_categories (id, category_name, description) VALUES
(1, 'Admission Fee', 'One-time enrollment and registration charges'),
(2, 'Tuition Fee', 'Core academic instruction and classroom fee'),
(3, 'Examination Fee', 'Term assessments, report cards, and board prep'),
(4, 'Library Fee', 'Library membership, books, and digital archives'),
(5, 'Transport Fee', 'School bus commute and GPS safety service'),
(6, 'Laboratory Fee', 'Science, computer, and robotics lab usage'),
(7, 'Sports Fee', 'Athletics, indoor games, and physical education'),
(8, 'Other Charges', 'ID card, diary, annual day, and miscellaneous');

INSERT INTO fee_structures (id, class_id, fee_category_id, amount, frequency, academic_year, due_date) VALUES
(1, 1, 2, 18000.00, 'Yearly', '2026-27', '2026-11-15'),
(2, 1, 7, 2500.00, 'Yearly', '2026-27', '2026-12-21'),
(3, 2, 2, 19500.00, 'Yearly', '2026-27', '2026-11-15'),
(4, 2, 5, 6000.00, 'Half-Yearly', '2026-27', '2026-12-21'),
(5, 3, 2, 21000.00, 'Yearly', '2026-27', '2026-11-28'),
(6, 4, 2, 24000.00, 'Yearly', '2026-27', '2026-11-15'),
(7, 4, 4, 2000.00, 'Yearly', '2026-27', '2026-12-21'),
(8, 5, 2, 26000.00, 'Yearly', '2026-27', '2026-11-15'),
(9, 6, 2, 30000.00, 'Yearly', '2026-27', '2026-11-15'),
(10, 6, 6, 3500.00, 'Yearly', '2026-27', '2026-12-21'),
(11, 7, 2, 36000.00, 'Yearly', '2026-27', '2026-11-15'),
(12, 7, 6, 5000.00, 'Yearly', '2026-27', '2026-12-21'),
(13, 8, 2, 42000.00, 'Yearly', '2026-27', '2026-11-15'),
(14, 8, 6, 6500.00, 'Yearly', '2026-27', '2026-12-21'),
(15, 9, 1, 8000.00, 'One-Time', '2026-27', '2026-11-15'),
(16, 9, 2, 48000.00, 'Yearly', '2026-27', '2026-11-28');

INSERT INTO students (id, admission_no, name, father_name, mother_name, gender, dob, phone, email, address, class_id, section_id, admission_date, status) VALUES
(1, 'ADM-2026-001', 'Aarav Mehta', 'Rajesh Mehta', 'Kavita Mehta', 'Male', '2021-04-12', '9825011001', 'rajesh.mehta@example.com', '14 Navrangpura, Ahmedabad', 1, 1, '2026-04-02', 'Active'),
(2, 'ADM-2026-002', 'Ananya Desai', 'Kiran Desai', 'Meera Desai', 'Female', '2021-08-19', '9825011002', 'kiran.desai@example.com', '22 Satellite Road, Ahmedabad', 1, 2, '2026-04-05', 'Active'),
(3, 'ADM-2026-003', 'Vivaan Shah', 'Nikhil Shah', 'Pooja Shah', 'Male', '2020-02-14', '9825011003', 'nikhil.shah@example.com', '9 Prahlad Nagar, Ahmedabad', 2, 3, '2026-04-03', 'Active'),
(4, 'ADM-2026-004', 'Diya Nair', 'Suresh Nair', 'Lakshmi Nair', 'Female', '2020-06-25', '9825011004', 'suresh.nair@example.com', '5 Bopal Cross Rd, Ahmedabad', 2, 4, '2026-04-08', 'Active'),
(5, 'ADM-2026-005', 'Reyansh Kulkarni', 'Amit Kulkarni', 'Snehal Kulkarni', 'Male', '2019-09-03', '9825011005', 'amit.k@example.com', '31 Bodakdev, Ahmedabad', 3, 5, '2026-04-04', 'Active'),
(6, 'ADM-2026-006', 'Myra Kapoor', 'Vikram Kapoor', 'Neha Kapoor', 'Female', '2019-11-17', '9825011006', 'vikram.kapoor@example.com', '72 Vastrapur, Ahmedabad', 3, 6, '2026-04-10', 'Active'),
(7, 'ADM-2026-007', 'Ishaan Verma', 'Manoj Verma', 'Sunita Verma', 'Male', '2019-01-28', '9825011007', 'manoj.verma@example.com', '18 Thaltej, Ahmedabad', 4, 7, '2026-04-01', 'Active'),
(8, 'ADM-2026-008', 'Saanvi Iyer', 'Ramesh Iyer', 'Divya Iyer', 'Female', '2019-03-11', '9825011008', 'ramesh.iyer@example.com', '64 Gurukul Road, Ahmedabad', 4, 7, '2026-04-02', 'Active'),
(9, 'ADM-2026-009', 'Kabir Malhotra', 'Sanjay Malhotra', 'Ritu Malhotra', 'Male', '2018-12-09', '9825011009', 'sanjay.m@example.com', '3 Memnagar, Ahmedabad', 4, 8, '2026-04-06', 'Active'),
(10, 'ADM-2026-010', 'Advika Joshi', 'Prakash Joshi', 'Anjali Joshi', 'Female', '2017-05-22', '9825011010', 'prakash.joshi@example.com', '45 Paldi, Ahmedabad', 5, 9, '2026-04-01', 'Active'),
(11, 'ADM-2026-011', 'Arjun Reddy', 'Venkat Reddy', 'Padma Reddy', 'Male', '2017-07-15', '9825011011', 'venkat.reddy@example.com', '11 Chandkheda, Ahmedabad', 5, 10, '2026-04-09', 'Active'),
(12, 'ADM-2026-012', 'Kiara Bansal', 'Deepak Bansal', 'Shweta Bansal', 'Female', '2017-10-04', '9825011012', 'deepak.b@example.com', '29 Gota, Ahmedabad', 5, 9, '2026-04-12', 'Active'),
(13, 'ADM-2026-013', 'Vihaan Choudhary', 'Harish Choudhary', 'Rekha Choudhary', 'Male', '2015-03-30', '9825011013', 'harish.c@example.com', '88 Maninagar, Ahmedabad', 6, 11, '2026-04-01', 'Active'),
(14, 'ADM-2026-014', 'Ira Sengupta', 'Subhash Sengupta', 'Moumita Sengupta', 'Female', '2015-06-18', '9825011014', 'subhash.s@example.com', '19 Ambawadi, Ahmedabad', 6, 11, '2026-04-03', 'Active'),
(15, 'ADM-2026-015', 'Dhruv Tiwari', 'Alok Tiwari', 'Archana Tiwari', 'Male', '2015-09-21', '9825011015', 'alok.tiwari@example.com', '53 Naroda, Ahmedabad', 6, 12, '2026-04-15', 'Active'),
(16, 'ADM-2026-016', 'Prisha Agarwal', 'Nitin Agarwal', 'Komal Agarwal', 'Female', '2012-04-07', '9825011016', 'nitin.a@example.com', '102 Sindhu Bhavan, Ahmedabad', 7, 13, '2026-04-01', 'Active'),
(17, 'ADM-2026-017', 'Shaurya Chauhan', 'Mahendra Chauhan', 'Geeta Chauhan', 'Male', '2012-08-14', '9825011017', 'mahendra.c@example.com', '27 SG Highway, Ahmedabad', 7, 14, '2026-04-05', 'Active'),
(18, 'ADM-2026-018', 'Tara Menon', 'Gopal Menon', 'Asha Menon', 'Female', '2012-11-29', '9825011018', 'gopal.menon@example.com', '81 Drive-In Road, Ahmedabad', 7, 13, '2026-04-11', 'Active'),
(19, 'ADM-2026-019', 'Aditya Mishra', 'Raghav Mishra', 'Seema Mishra', 'Male', '2010-02-19', '9825011019', 'raghav.m@example.com', '16 Science City, Ahmedabad', 8, 15, '2026-04-01', 'Active'),
(20, 'ADM-2026-020', 'Nandini Rao', 'Srinivas Rao', 'Kavya Rao', 'Female', '2010-05-08', '9825011020', 'srinivas.rao@example.com', '39 Usmanpura, Ahmedabad', 8, 16, '2026-04-04', 'Active');

INSERT INTO student_fee_assignments (id, student_id, fee_structure_id, total_amount, academic_year, due_date, status) VALUES
(1, 1, 1, 18000.00, '2026-27', '2026-11-15', 'Paid'),
(2, 1, 2, 2500.00, '2026-27', '2026-12-21', 'Paid'),
(3, 2, 1, 18000.00, '2026-27', '2026-12-21', 'Partially Paid'),
(4, 4, 3, 19500.00, '2026-27', '2026-11-15', 'Overdue'),
(5, 6, 5, 21000.00, '2026-27', '2026-12-21', 'Unpaid'),
(6, 7, 6, 24000.00, '2026-27', '2026-11-15', 'Paid'),
(7, 19, 13, 42000.00, '2026-27', '2026-11-15', 'Paid'),
(8, 20, 13, 42000.00, '2026-27', '2026-12-21', 'Partially Paid');

INSERT INTO payments (id, student_id, payment_date, total_amount, payment_method, transaction_reference, receipt_no, received_by, status, remarks) VALUES
(1, 1, '2026-06-12', 18000.00, 'UPI', 'UPI-2026-0001', 'EDU-RCPT-2026-0001', 1, 'Completed', 'Tuition Fee full payment'),
(2, 1, '2026-09-18', 2500.00, 'Bank Transfer', 'NEFT-2026-0002', 'EDU-RCPT-2026-0002', 3, 'Completed', 'Sports Fee settlement'),
(3, 2, '2026-10-10', 10000.00, 'Card', 'CARD-2026-0003', 'EDU-RCPT-2026-0003', 3, 'Completed', 'First installment'),
(4, 7, '2026-12-11', 24000.00, 'UPI', 'UPI-2026-0004', 'EDU-RCPT-2026-0004', 1, 'Completed', 'Annual tuition payment'),
(5, 19, '2026-08-14', 42000.00, 'Bank Transfer', 'RTGS-2026-0005', 'EDU-RCPT-2026-0005', 1, 'Completed', 'Class 10 Tuition Fee'),
(6, 20, '2026-11-05', 25000.00, 'Cash', 'CASH-2026-0006', 'EDU-RCPT-2026-0006', 3, 'Completed', 'Partial tuition installment');

INSERT INTO payment_allocations (payment_id, student_fee_assignment_id, amount_allocated) VALUES
(1, 1, 18000.00),
(2, 2, 2500.00),
(3, 3, 10000.00),
(4, 6, 24000.00),
(5, 7, 42000.00),
(6, 8, 25000.00);

INSERT INTO audit_logs (user_id, action, entity_type, entity_id, details) VALUES
(1, 'SYSTEM_SEED', 'database', NULL, 'Seeded MySQL EduPay Billing database with sample academic records.');
