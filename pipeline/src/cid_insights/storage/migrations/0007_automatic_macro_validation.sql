ALTER TABLE report_insight_reports
    CHANGE COLUMN review_status validation_status VARCHAR(32) NOT NULL,
    DROP COLUMN owner_review;

UPDATE report_insight_reports
SET validation_status = CASE
    WHEN validation_status = 'approved' THEN 'validated'
    ELSE 'legacy_unvalidated'
END;
