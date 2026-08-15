ALTER TABLE insight_project_analyses
    ADD COLUMN service_tier VARCHAR(32) AFTER reasoning_effort;

ALTER TABLE report_insight_reports
    ADD COLUMN service_tier VARCHAR(32) NOT NULL DEFAULT 'standard' AFTER reasoning_effort;
