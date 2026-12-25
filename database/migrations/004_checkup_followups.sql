-- Link one clinical record to each reception checkup so doctors can reopen and edit advice.
SET @checkup_column_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'medical_records'
      AND COLUMN_NAME = 'checkup_id'
);
SET @add_checkup_column = IF(
    @checkup_column_exists = 0,
    'ALTER TABLE medical_records ADD COLUMN checkup_id INT UNSIGNED NULL AFTER appointment_id',
    'SELECT 1'
);
PREPARE statement FROM @add_checkup_column;
EXECUTE statement;
DEALLOCATE PREPARE statement;

SET @checkup_index_exists = (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'medical_records'
      AND INDEX_NAME = 'uq_mr_checkup'
);
SET @add_checkup_index = IF(
    @checkup_index_exists = 0,
    'ALTER TABLE medical_records ADD UNIQUE INDEX uq_mr_checkup (checkup_id)',
    'SELECT 1'
);
PREPARE statement FROM @add_checkup_index;
EXECUTE statement;
DEALLOCATE PREPARE statement;

SET @checkup_fk_exists = (
    SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'medical_records'
      AND CONSTRAINT_NAME = 'fk_mr_checkup'
);
SET @add_checkup_fk = IF(
    @checkup_fk_exists = 0,
    'ALTER TABLE medical_records ADD CONSTRAINT fk_mr_checkup FOREIGN KEY (checkup_id) REFERENCES patient_checkups(id) ON DELETE SET NULL',
    'SELECT 1'
);
PREPARE statement FROM @add_checkup_fk;
EXECUTE statement;
DEALLOCATE PREPARE statement;

-- Link historical records only when a checkup and medical record match uniquely.
UPDATE medical_records mr
JOIN (
    SELECT patient_id, doctor_id, appointment_id, visit_date, MIN(id) AS record_id
    FROM medical_records
    WHERE checkup_id IS NULL
    GROUP BY patient_id, doctor_id, appointment_id, visit_date
    HAVING COUNT(*) = 1
) unique_records ON unique_records.record_id = mr.id
JOIN (
    SELECT patient_id, doctor_id, appointment_id, DATE(created_at) AS checkup_date,
           MIN(id) AS checkup_id
    FROM patient_checkups
    GROUP BY patient_id, doctor_id, appointment_id, DATE(created_at)
    HAVING COUNT(*) = 1
) unique_checkups
  ON unique_checkups.patient_id = mr.patient_id
 AND unique_checkups.doctor_id = mr.doctor_id
 AND unique_checkups.appointment_id <=> mr.appointment_id
 AND unique_checkups.checkup_date = mr.visit_date
SET mr.checkup_id = unique_checkups.checkup_id;
