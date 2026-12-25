-- =====================================================================
-- Healthcare Management System (HMS) - MySQL schema
-- Database: healthcare_db
-- Run in MySQL Workbench or:  mysql -u root -p < healthcare_db.sql
-- Demo data (fictional) is seeded by backend/utils/seed.py in Step 5,
-- because passwords must be hashed with Werkzeug at runtime.
-- =====================================================================

DROP DATABASE IF EXISTS healthcare_db;
CREATE DATABASE healthcare_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE healthcare_db;

SET FOREIGN_KEY_CHECKS = 0;

-- ---------------------------------------------------------------
-- 1. users : login accounts for every role
-- ---------------------------------------------------------------
CREATE TABLE users (
    id                    INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    email                 VARCHAR(120) NOT NULL,
    password_hash         VARCHAR(255) NOT NULL,
    full_name             VARCHAR(100) NOT NULL,
    phone                 VARCHAR(15),
    role                  ENUM('admin','doctor','patient','receptionist') NOT NULL,
    is_active             TINYINT(1) NOT NULL DEFAULT 1,
    reset_token_hash      VARCHAR(255) NULL,
    reset_token_expires   DATETIME NULL,
    last_login_at         DATETIME NULL,
    created_at            TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at            TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_users_email UNIQUE (email),
    INDEX idx_users_role (role)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 2. departments
-- ---------------------------------------------------------------
CREATE TABLE departments (
    id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name         VARCHAR(100) NOT NULL,
    description  VARCHAR(255),
    is_active    TINYINT(1) NOT NULL DEFAULT 1,
    created_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_departments_name UNIQUE (name)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 3. patients
-- ---------------------------------------------------------------
CREATE TABLE patients (
    id                      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id                 INT UNSIGNED NULL,            -- set only if patient has a login
    patient_code            VARCHAR(20) NOT NULL,          -- e.g. PAT-000123
    full_name               VARCHAR(100) NOT NULL,
    gender                  ENUM('Male','Female','Other') NOT NULL,
    date_of_birth           DATE NOT NULL,
    blood_group             ENUM('A+','A-','B+','B-','AB+','AB-','O+','O-') NULL,
    phone                   VARCHAR(15) NOT NULL,
    email                   VARCHAR(120) NULL,
    address                 VARCHAR(255) NULL,
    emergency_contact_name  VARCHAR(100) NULL,
    emergency_contact_phone VARCHAR(15) NULL,
    medical_history         TEXT NULL,
    is_active               TINYINT(1) NOT NULL DEFAULT 1,
    created_by              INT UNSIGNED NULL,
    created_at              TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_patients_code UNIQUE (patient_code),
    CONSTRAINT uq_patients_user UNIQUE (user_id),
    CONSTRAINT fk_patients_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT fk_patients_created_by FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_patients_name (full_name),
    INDEX idx_patients_phone (phone)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 4. doctors
-- ---------------------------------------------------------------
CREATE TABLE doctors (
    id                INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id           INT UNSIGNED NOT NULL,
    department_id     INT UNSIGNED NOT NULL,
    specialization    VARCHAR(100) NOT NULL,
    qualifications    VARCHAR(255) NOT NULL,
    experience_years  TINYINT UNSIGNED NOT NULL DEFAULT 0,
    consultation_fee  DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    is_available      TINYINT(1) NOT NULL DEFAULT 1,
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_doctors_user UNIQUE (user_id),
    CONSTRAINT fk_doctors_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_doctors_department FOREIGN KEY (department_id) REFERENCES departments(id),
    CONSTRAINT chk_doctors_fee CHECK (consultation_fee >= 0),
    INDEX idx_doctors_department (department_id)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 5. receptionists
-- ---------------------------------------------------------------
CREATE TABLE receptionists (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id     INT UNSIGNED NOT NULL,
    shift       ENUM('Morning','Evening','Night') NOT NULL DEFAULT 'Morning',
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_receptionists_user UNIQUE (user_id),
    CONSTRAINT fk_receptionists_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 6. doctor_schedules : weekly working hours
-- ---------------------------------------------------------------
CREATE TABLE doctor_schedules (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    doctor_id        INT UNSIGNED NOT NULL,
    day_of_week      TINYINT UNSIGNED NOT NULL,            -- 0=Monday ... 6=Sunday
    start_time       TIME NOT NULL,
    end_time         TIME NOT NULL,
    slot_minutes     SMALLINT UNSIGNED NOT NULL DEFAULT 15,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_schedule_doctor_day UNIQUE (doctor_id, day_of_week, start_time),
    CONSTRAINT fk_schedule_doctor FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE CASCADE,
    CONSTRAINT chk_schedule_day CHECK (day_of_week BETWEEN 0 AND 6),
    CONSTRAINT chk_schedule_time CHECK (end_time > start_time)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 7. appointments
-- ---------------------------------------------------------------
CREATE TABLE appointments (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    appointment_code    VARCHAR(20) NOT NULL,
    patient_id          INT UNSIGNED NOT NULL,
    doctor_id           INT UNSIGNED NOT NULL,
    appointment_date    DATE NOT NULL,
    appointment_time    TIME NOT NULL,
    status              ENUM('Pending','Approved','Completed','Cancelled','Rejected','Rescheduled','No-Show')
                        NOT NULL DEFAULT 'Pending',
    reason              VARCHAR(255) NULL,
    booked_by           INT UNSIGNED NULL,                 -- user who booked (patient or receptionist)
    cancelled_reason    VARCHAR(255) NULL,
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_appointments_code UNIQUE (appointment_code),
    -- active slot uniqueness is enforced in the service layer so cancelled slots can be reused
    INDEX idx_appt_doctor_slot (doctor_id, appointment_date, appointment_time),
    CONSTRAINT fk_appt_patient FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
    CONSTRAINT fk_appt_doctor FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE CASCADE,
    CONSTRAINT fk_appt_booked_by FOREIGN KEY (booked_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_appt_patient (patient_id),
    INDEX idx_appt_date_status (appointment_date, status)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 8. medical_records : diagnosis / treatment history per visit
-- ---------------------------------------------------------------
CREATE TABLE medical_records (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    patient_id       INT UNSIGNED NOT NULL,
    doctor_id        INT UNSIGNED NOT NULL,
    appointment_id   INT UNSIGNED NULL,
    checkup_id       INT UNSIGNED NULL,
    visit_date       DATE NOT NULL,
    diagnosis        VARCHAR(255) NOT NULL,
    treatment        TEXT NULL,
    notes            TEXT NULL,
    document_path    VARCHAR(255) NULL,                     -- file stored in uploads/
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_mr_patient FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
    CONSTRAINT fk_mr_doctor FOREIGN KEY (doctor_id) REFERENCES doctors(id),
    CONSTRAINT fk_mr_appointment FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL,
    UNIQUE KEY uq_mr_checkup (checkup_id),
    INDEX idx_mr_patient_date (patient_id, visit_date)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 9. patient_checkups : reception vitals and doctor referral queue
-- ---------------------------------------------------------------
CREATE TABLE patient_checkups (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    patient_id      INT UNSIGNED NOT NULL,
    doctor_id       INT UNSIGNED NOT NULL,
    receptionist_id INT UNSIGNED NOT NULL,
    appointment_id  INT UNSIGNED NULL,
    temperature_c   DECIMAL(4,1) NULL,
    systolic_bp     SMALLINT UNSIGNED NULL,
    diastolic_bp    SMALLINT UNSIGNED NULL,
    pulse_bpm       SMALLINT UNSIGNED NULL,
    weight_kg       DECIMAL(5,2) NULL,
    complaint       VARCHAR(1000) NOT NULL,
    reception_notes TEXT NULL,
    status          ENUM('Waiting','In Consultation','Completed') NOT NULL DEFAULT 'Waiting',
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_checkup_patient FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
    CONSTRAINT fk_checkup_doctor FOREIGN KEY (doctor_id) REFERENCES doctors(id),
    CONSTRAINT fk_checkup_receptionist FOREIGN KEY (receptionist_id) REFERENCES users(id),
    CONSTRAINT fk_checkup_appointment FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL,
    INDEX idx_checkup_doctor_status (doctor_id, status, created_at),
    INDEX idx_checkup_patient_date (patient_id, created_at)
) ENGINE=InnoDB;

ALTER TABLE medical_records
    ADD CONSTRAINT fk_mr_checkup FOREIGN KEY (checkup_id) REFERENCES patient_checkups(id) ON DELETE SET NULL;

-- ---------------------------------------------------------------
-- 10. medicines : master list
-- ---------------------------------------------------------------
CREATE TABLE medicines (
    id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(120) NOT NULL,
    category      VARCHAR(60) NOT NULL,
    unit_price    DECIMAL(10,2) NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_medicines_name UNIQUE (name),
    CONSTRAINT chk_medicines_price CHECK (unit_price >= 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 11. medicine_inventory : stock batches with expiry
-- ---------------------------------------------------------------
CREATE TABLE medicine_inventory (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    medicine_id     INT UNSIGNED NOT NULL,
    batch_number    VARCHAR(40) NOT NULL,
    quantity        INT UNSIGNED NOT NULL DEFAULT 0,
    expiry_date     DATE NOT NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_inventory_batch UNIQUE (medicine_id, batch_number),
    CONSTRAINT fk_inventory_medicine FOREIGN KEY (medicine_id) REFERENCES medicines(id) ON DELETE CASCADE,
    INDEX idx_inventory_expiry (expiry_date)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 12. prescriptions
-- ---------------------------------------------------------------
CREATE TABLE prescriptions (
    id                INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    prescription_code VARCHAR(20) NOT NULL,
    patient_id        INT UNSIGNED NOT NULL,
    doctor_id         INT UNSIGNED NOT NULL,
    medical_record_id INT UNSIGNED NULL,
    issued_date       DATE NOT NULL,
    instructions      TEXT NULL,
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_prescriptions_code UNIQUE (prescription_code),
    CONSTRAINT fk_rx_patient FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
    CONSTRAINT fk_rx_doctor FOREIGN KEY (doctor_id) REFERENCES doctors(id),
    CONSTRAINT fk_rx_record FOREIGN KEY (medical_record_id) REFERENCES medical_records(id) ON DELETE SET NULL,
    INDEX idx_rx_patient (patient_id)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 13. prescription_medicines : line items of a prescription
-- ---------------------------------------------------------------
CREATE TABLE prescription_medicines (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    prescription_id  INT UNSIGNED NOT NULL,
    medicine_id      INT UNSIGNED NOT NULL,
    dosage           VARCHAR(50) NOT NULL,                  -- e.g. 500 mg
    frequency        VARCHAR(50) NOT NULL,                  -- e.g. Twice daily
    duration_days    SMALLINT UNSIGNED NOT NULL,
    quantity         INT UNSIGNED NOT NULL DEFAULT 1,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_rxm_prescription FOREIGN KEY (prescription_id) REFERENCES prescriptions(id) ON DELETE CASCADE,
    CONSTRAINT fk_rxm_medicine FOREIGN KEY (medicine_id) REFERENCES medicines(id),
    CONSTRAINT chk_rxm_duration CHECK (duration_days > 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 14. lab_tests : test catalogue with prices
-- ---------------------------------------------------------------
CREATE TABLE lab_tests (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    test_name   VARCHAR(100) NOT NULL,
    price       DECIMAL(10,2) NOT NULL,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_lab_tests_name UNIQUE (test_name),
    CONSTRAINT chk_lab_tests_price CHECK (price >= 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 15. lab_reports : a requested test for a patient, with status and report
-- ---------------------------------------------------------------
CREATE TABLE lab_reports (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    patient_id       INT UNSIGNED NOT NULL,
    lab_test_id      INT UNSIGNED NOT NULL,
    requested_by     INT UNSIGNED NOT NULL,                  -- doctor id
    status           ENUM('Requested','Sample Collected','In Progress','Completed','Cancelled')
                     NOT NULL DEFAULT 'Requested',
    result_summary   TEXT NULL,
    report_path      VARCHAR(255) NULL,                      -- file stored in uploads/
    requested_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at     DATETIME NULL,
    updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_lab_patient FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
    CONSTRAINT fk_lab_test FOREIGN KEY (lab_test_id) REFERENCES lab_tests(id),
    CONSTRAINT fk_lab_doctor FOREIGN KEY (requested_by) REFERENCES doctors(id),
    INDEX idx_lab_patient_status (patient_id, status)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 16. bills
-- ---------------------------------------------------------------
CREATE TABLE bills (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    bill_number      VARCHAR(20) NOT NULL,
    patient_id       INT UNSIGNED NOT NULL,
    appointment_id   INT UNSIGNED NULL,
    subtotal         DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    tax_amount       DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    discount_amount  DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    total_amount     DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    status           ENUM('Unpaid','Partially Paid','Paid','Cancelled') NOT NULL DEFAULT 'Unpaid',
    created_by       INT UNSIGNED NULL,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_bills_number UNIQUE (bill_number),
    CONSTRAINT fk_bills_patient FOREIGN KEY (patient_id) REFERENCES patients(id),
    CONSTRAINT fk_bills_appointment FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL,
    CONSTRAINT fk_bills_created_by FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT chk_bills_total CHECK (total_amount >= 0),
    INDEX idx_bills_patient_status (patient_id, status)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 17. bill_items : consultation, lab, and medicine charges
-- ---------------------------------------------------------------
CREATE TABLE bill_items (
    id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    bill_id      INT UNSIGNED NOT NULL,
    item_type    ENUM('Consultation','Laboratory','Medicine','Other') NOT NULL,
    medicine_id  INT UNSIGNED NULL,
    description  VARCHAR(150) NOT NULL,
    quantity     INT UNSIGNED NOT NULL DEFAULT 1,
    unit_price   DECIMAL(10,2) NOT NULL,
    line_total   DECIMAL(10,2) NOT NULL,
    dispensing_status ENUM('Not Applicable','Pending','Dispensed') NOT NULL DEFAULT 'Not Applicable',
    created_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_bill_items_bill FOREIGN KEY (bill_id) REFERENCES bills(id) ON DELETE CASCADE,
    CONSTRAINT fk_bill_items_medicine FOREIGN KEY (medicine_id) REFERENCES medicines(id),
    INDEX idx_bill_items_medicine_status (medicine_id, dispensing_status),
    CONSTRAINT chk_bill_items_line CHECK (line_total = quantity * unit_price)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 18. payments : simulated gateway, no card data stored
-- ---------------------------------------------------------------
CREATE TABLE payments (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    bill_id             INT UNSIGNED NOT NULL,
    amount              DECIMAL(10,2) NOT NULL,
    payment_method      ENUM('Cash','Card','UPI','NetBanking') NOT NULL,
    transaction_ref     VARCHAR(40) NOT NULL,               -- simulated reference only
    status              ENUM('Success','Failed','Refunded') NOT NULL DEFAULT 'Success',
    received_by         INT UNSIGNED NULL,
    paid_at             DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_payments_ref UNIQUE (transaction_ref),
    CONSTRAINT fk_payments_bill FOREIGN KEY (bill_id) REFERENCES bills(id),
    CONSTRAINT fk_payments_received_by FOREIGN KEY (received_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT chk_payments_amount CHECK (amount > 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 19. emergency_cases
-- ---------------------------------------------------------------
CREATE TABLE emergency_cases (
    id                      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    case_number             VARCHAR(20) NOT NULL,
    patient_id              INT UNSIGNED NULL,               -- null until linked/registered
    patient_name            VARCHAR(100) NOT NULL,
    age                     TINYINT UNSIGNED NULL,
    gender                  ENUM('Male','Female','Other') NULL,
    contact_phone           VARCHAR(15) NOT NULL,
    emergency_contact_name  VARCHAR(100) NULL,
    emergency_contact_phone VARCHAR(15) NULL,
    priority                ENUM('Critical','High','Medium','Low') NOT NULL DEFAULT 'High',
    complaint               VARCHAR(255) NOT NULL,
    assigned_doctor_id      INT UNSIGNED NULL,
    status                  ENUM('Open','Under Treatment','Discharged','Transferred') NOT NULL DEFAULT 'Open',
    arrived_at              DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by              INT UNSIGNED NULL,
    created_at              TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_emergency_case_number UNIQUE (case_number),
    CONSTRAINT fk_emergency_patient FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE SET NULL,
    CONSTRAINT fk_emergency_doctor FOREIGN KEY (assigned_doctor_id) REFERENCES doctors(id) ON DELETE SET NULL,
    CONSTRAINT fk_emergency_created_by FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_emergency_status_priority (status, priority)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 20. notifications : in-app notifications per user
-- ---------------------------------------------------------------
CREATE TABLE notifications (
    id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id     INT UNSIGNED NOT NULL,
    type        ENUM('Appointment','Cancellation','Prescription','Payment','Reminder','General') NOT NULL,
    title       VARCHAR(120) NOT NULL,
    message     VARCHAR(500) NOT NULL,
    is_read     TINYINT(1) NOT NULL DEFAULT 0,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_notifications_user_read (user_id, is_read)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------
-- 21. audit_logs : record of important actions
-- ---------------------------------------------------------------
CREATE TABLE audit_logs (
    id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id      INT UNSIGNED NULL,
    action       VARCHAR(60) NOT NULL,                       -- e.g. LOGIN, CREATE_APPOINTMENT
    table_name   VARCHAR(60) NULL,
    record_id    INT UNSIGNED NULL,
    ip_address   VARCHAR(45) NULL,
    details      VARCHAR(500) NULL,
    created_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_audit_user (user_id),
    INDEX idx_audit_created (created_at)
) ENGINE=InnoDB;

SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------
-- Note: the frontend calls the API, so the user-facing "forgot password"
-- flow uses reset_token_hash / reset_token_expires on users.
-- ---------------------------------------------------------------
