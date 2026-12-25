-- Allow cancelled/rejected appointments to reuse a doctor time slot.
SET @slot_index_exists = (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'appointments'
      AND INDEX_NAME = 'idx_appt_doctor_slot'
);
SET @add_slot_index = IF(
    @slot_index_exists = 0,
    'ALTER TABLE appointments ADD INDEX idx_appt_doctor_slot (doctor_id, appointment_date, appointment_time)',
    'SELECT 1'
);
PREPARE statement FROM @add_slot_index;
EXECUTE statement;
DEALLOCATE PREPARE statement;

SET @constraint_exists = (
    SELECT COUNT(*)
    FROM information_schema.TABLE_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA = DATABASE()
      AND TABLE_NAME = 'appointments'
      AND CONSTRAINT_NAME = 'uq_appointments_slot'
);
SET @drop_slot_constraint = IF(
    @constraint_exists > 0,
    'ALTER TABLE appointments DROP INDEX uq_appointments_slot',
    'SELECT 1'
);
PREPARE statement FROM @drop_slot_constraint;
EXECUTE statement;
DEALLOCATE PREPARE statement;
