-- Data Discrepancy Detection POC - Database Schema
-- Run this script to initialize the PostgreSQL database

-- Create database (run this separately if needed)
-- CREATE DATABASE data_discrepancy_poc;

-- Connect to the database before running the rest
-- \c data_discrepancy_poc

-- Drop existing tables (for fresh start)
DROP TABLE IF EXISTS feedback CASCADE;
DROP TABLE IF EXISTS discrepancy CASCADE;
DROP TABLE IF EXISTS source_staging CASCADE;
DROP TABLE IF EXISTS destination CASCADE;

-- Destination table: Contains canonical/master data
CREATE TABLE destination (
    id SERIAL PRIMARY KEY,
    study VARCHAR(50) NOT NULL,
    field_name VARCHAR(100) NOT NULL,
    dest_value TEXT,
    resolution VARCHAR(255),
    created_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(study, field_name)
);

-- Source staging table: Incoming data from various source systems
CREATE TABLE source_staging (
    id SERIAL PRIMARY KEY,
    source_system VARCHAR(50) NOT NULL,
    study VARCHAR(50) NOT NULL,
    field_name VARCHAR(100) NOT NULL,
    source_value TEXT,
    ingest_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed BOOLEAN DEFAULT FALSE,
    processed_ts TIMESTAMP,
    discrepancy_id INTEGER
);

-- Discrepancy table: Stores detected data discrepancies
CREATE TABLE discrepancy (
    id SERIAL PRIMARY KEY,
    study VARCHAR(50) NOT NULL,
    field_name VARCHAR(100) NOT NULL,
    source_system VARCHAR(50) NOT NULL,
    source_value TEXT,
    dest_value TEXT,
    discrepancy_score FLOAT NOT NULL,
    rule_flags TEXT,
    status VARCHAR(20) DEFAULT 'OPEN',
    created_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_ts TIMESTAMP,
    source_staging_id INTEGER REFERENCES source_staging(id)
);

-- Feedback table: Human-in-the-loop feedback for model training
CREATE TABLE feedback (
    id SERIAL PRIMARY KEY,
    discrepancy_id INTEGER REFERENCES discrepancy(id),
    action VARCHAR(50) NOT NULL,
    comment TEXT,
    new_dest_value TEXT,
    user_id VARCHAR(100),
    created_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better query performance
CREATE INDEX idx_source_staging_processed ON source_staging(processed);
CREATE INDEX idx_source_staging_study_field ON source_staging(study, field_name);
CREATE INDEX idx_discrepancy_status ON discrepancy(status);
CREATE INDEX idx_discrepancy_study_field ON discrepancy(study, field_name);
CREATE INDEX idx_destination_study_field ON destination(study, field_name);
CREATE INDEX idx_feedback_discrepancy ON feedback(discrepancy_id);

-- Create function to auto-update updated_ts
CREATE OR REPLACE FUNCTION update_updated_ts()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_ts = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create trigger for destination table
CREATE TRIGGER destination_updated_ts
    BEFORE UPDATE ON destination
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_ts();

-- Grant permissions (adjust as needed for your setup)
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO your_user;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO your_user;

COMMENT ON TABLE destination IS 'Master/canonical data table containing the authoritative values';
COMMENT ON TABLE source_staging IS 'Staging table for incoming source data to be processed';
COMMENT ON TABLE discrepancy IS 'Detected discrepancies pending human review';
COMMENT ON TABLE feedback IS 'Human feedback for continuous model improvement';
