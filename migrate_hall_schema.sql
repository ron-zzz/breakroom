-- ================================================================
--  Migration: replace city + province with location + hours
--  Run this once in phpMyAdmin or MySQL CLI against breakroomdb
-- ================================================================

-- Step 1: Add the two new columns
ALTER TABLE billiard_hall
    ADD COLUMN location VARCHAR(255) DEFAULT NULL AFTER street_address,
    ADD COLUMN hours    VARCHAR(100) DEFAULT NULL AFTER location;

-- Step 2: Migrate existing data
--   Rows where province contains AM/PM are storing hours, not a province value.
--   All other rows have a real city/province location pair.
UPDATE billiard_hall SET
    location = CASE
        WHEN province REGEXP 'AM|PM'
            THEN city
        WHEN province IS NOT NULL AND province != ''
            THEN CONCAT(city, ', ', province)
        ELSE city
    END,
    hours = CASE
        WHEN province REGEXP 'AM|PM' THEN province
        ELSE NULL
    END;

-- Step 3: Drop the old columns
ALTER TABLE billiard_hall
    DROP COLUMN city,
    DROP COLUMN province;
