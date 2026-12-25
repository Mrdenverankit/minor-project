-- Track prescribed medicine orders until reception dispenses them.
SET @medicine_id_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'bill_items' AND COLUMN_NAME = 'medicine_id'
);
SET @add_medicine_id = IF(
    @medicine_id_exists = 0,
    'ALTER TABLE bill_items ADD COLUMN medicine_id INT UNSIGNED NULL AFTER item_type',
    'SELECT 1'
);
PREPARE statement FROM @add_medicine_id;
EXECUTE statement;
DEALLOCATE PREPARE statement;

SET @dispense_status_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'bill_items' AND COLUMN_NAME = 'dispensing_status'
);
SET @add_dispense_status = IF(
    @dispense_status_exists = 0,
    'ALTER TABLE bill_items ADD COLUMN dispensing_status ENUM(''Not Applicable'',''Pending'',''Dispensed'') NOT NULL DEFAULT ''Not Applicable''',
    'SELECT 1'
);
PREPARE statement FROM @add_dispense_status;
EXECUTE statement;
DEALLOCATE PREPARE statement;

UPDATE bill_items bi
JOIN medicines m ON m.name = bi.description
SET bi.medicine_id = m.id, bi.dispensing_status = 'Pending'
WHERE bi.item_type = 'Medicine' AND bi.medicine_id IS NULL;

SET @medicine_fk_exists = (
    SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = 'bill_items'
      AND CONSTRAINT_NAME = 'fk_bill_items_medicine'
);
SET @add_medicine_fk = IF(
    @medicine_fk_exists = 0,
    'ALTER TABLE bill_items ADD CONSTRAINT fk_bill_items_medicine FOREIGN KEY (medicine_id) REFERENCES medicines(id)',
    'SELECT 1'
);
PREPARE statement FROM @add_medicine_fk;
EXECUTE statement;
DEALLOCATE PREPARE statement;

SET @medicine_index_exists = (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'bill_items'
      AND INDEX_NAME = 'idx_bill_items_medicine_status'
);
SET @add_medicine_index = IF(
    @medicine_index_exists = 0,
    'ALTER TABLE bill_items ADD INDEX idx_bill_items_medicine_status (medicine_id, dispensing_status)',
    'SELECT 1'
);
PREPARE statement FROM @add_medicine_index;
EXECUTE statement;
DEALLOCATE PREPARE statement;
