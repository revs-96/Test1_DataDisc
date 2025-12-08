-- Data Discrepancy Detection POC - Seed Data
-- Run this script after init_schema.sql to populate sample data

-- Clear existing data
TRUNCATE TABLE feedback CASCADE;
TRUNCATE TABLE discrepancy CASCADE;
TRUNCATE TABLE source_staging CASCADE;
TRUNCATE TABLE destination CASCADE;

-- Reset sequences
ALTER SEQUENCE destination_id_seq RESTART WITH 1;
ALTER SEQUENCE source_staging_id_seq RESTART WITH 1;
ALTER SEQUENCE discrepancy_id_seq RESTART WITH 1;
ALTER SEQUENCE feedback_id_seq RESTART WITH 1;

-- Insert Destination Data (Master/Canonical values)
INSERT INTO destination (study, field_name, dest_value, resolution) VALUES
('1001', 'Rand Date', '21/07/2025', 'Manually Overwritten by User'),
('1004', 'Sex', 'Male', 'Integration Issue'),
('1005', 'Cause', 'Less RBC', NULL),
('1006', 'Visit Date', '21/07/2025', NULL),
('1007', 'Med Given', 'No', NULL),
('1009', 'Rand Date', '21/11/2025', NULL),
('2001', 'Rand Date', '20/05/2023', NULL),
('2003', 'Cause', 'More RBC', NULL),
('2004', 'Sex', 'Female', NULL),
('2004', 'Med Given', 'Yes', NULL),
('2006', 'Visit Date', '21/06/2025', NULL),
('2007', 'Rand Date', '26/11/2025', NULL);

-- Insert Source 1 Data (for testing ingestion and discrepancy detection)
INSERT INTO source_staging (source_system, study, field_name, source_value, processed) VALUES
('source1', '1001', 'Rand Date', '20/05/2024', FALSE),
('source1', '1004', 'Sex', 'Female', FALSE),
('source1', '1005', 'Cause', 'Less RBC', FALSE),
('source1', '1006', 'Visit Date', '21/07/2025', FALSE),
('source1', '1007', 'Med Given', 'Yes', FALSE),
('source1', '1009', 'Rand Date', '21/11/2025', FALSE);

-- Insert Source 2 Data
INSERT INTO source_staging (source_system, study, field_name, source_value, processed) VALUES
('source2', '2001', 'Rand Date', '20/05/2023', FALSE),
('source2', '2004', 'Sex', 'Female', FALSE),
('source2', '2003', 'Cause', 'More RBC', FALSE),
('source2', '2006', 'Visit Date', '21/06/2025', FALSE),
('source2', '2004', 'Med Given', 'Yes', FALSE),
('source2', '2007', 'Rand Date', '26/11/2025', FALSE);

-- Insert some sample discrepancies (for UI testing)
INSERT INTO discrepancy (study, field_name, source_system, source_value, dest_value, discrepancy_score, rule_flags, status, source_staging_id) VALUES
('1001', 'Rand Date', 'source1', '20/05/2024', '21/07/2025', 0.95, 'DATE_DIFF_424_DAYS,LOW_SIM', 'OPEN', 1),
('1004', 'Sex', 'source1', 'Female', 'Male', 0.85, 'VALUE_MISMATCH,FUZZY_LOW_SIM', 'OPEN', 2),
('1007', 'Med Given', 'source1', 'Yes', 'No', 0.78, 'BOOLEAN_MISMATCH', 'OPEN', 5);

-- Insert sample feedback data (for model training)
INSERT INTO feedback (discrepancy_id, action, comment, new_dest_value, user_id) VALUES
(1, 'OVERWRITE', 'Source date is correct, destination was wrong', '20/05/2024', 'admin'),
(2, 'ACCEPT', 'Destination value is correct, integration issue in source', NULL, 'reviewer1');

-- Update discrepancy status for resolved items
UPDATE discrepancy SET status = 'RESOLVED', resolved_ts = CURRENT_TIMESTAMP WHERE id IN (1, 2);

-- Mark processed records
UPDATE source_staging SET processed = TRUE, processed_ts = CURRENT_TIMESTAMP WHERE id IN (1, 2);

-- Verify data insertion
SELECT 'Destination records:' as info, COUNT(*) as count FROM destination
UNION ALL
SELECT 'Source staging records:', COUNT(*) FROM source_staging
UNION ALL
SELECT 'Discrepancy records:', COUNT(*) FROM discrepancy
UNION ALL
SELECT 'Feedback records:', COUNT(*) FROM feedback;
