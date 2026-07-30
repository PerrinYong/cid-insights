CREATE TABLE IF NOT EXISTS cid_analytics.macro_insight_jobs (
    macro_job_id TEXT PRIMARY KEY,
    report_id TEXT NOT NULL UNIQUE,
    data_version TEXT NOT NULL
        REFERENCES cid_analytics.publication_versions(data_version),
    report_type TEXT NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    topic TEXT,
    prompt_version TEXT NOT NULL,
    report_schema_version TEXT NOT NULL,
    taxonomy_version TEXT NOT NULL,
    quality_policy_version TEXT NOT NULL,
    triggered_via TEXT NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    job_sha256 CHAR(64) NOT NULL,
    artifact_path TEXT NOT NULL,
    payload JSONB NOT NULL,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX IF NOT EXISTS macro_insight_jobs_scope_idx
    ON cid_analytics.macro_insight_jobs
    (report_type, period_end DESC, topic);

CREATE TABLE IF NOT EXISTS cid_analytics.macro_insight_reports (
    report_id TEXT PRIMARY KEY,
    macro_job_id TEXT NOT NULL UNIQUE
        REFERENCES cid_analytics.macro_insight_jobs(macro_job_id),
    data_version TEXT NOT NULL
        REFERENCES cid_analytics.publication_versions(data_version),
    report_type TEXT NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    topic TEXT,
    generated_at TIMESTAMPTZ NOT NULL,
    agent TEXT NOT NULL,
    model TEXT NOT NULL,
    execution_surface TEXT NOT NULL,
    reasoning_effort TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    report_schema_version TEXT NOT NULL,
    review_status TEXT NOT NULL
        CHECK (review_status IN ('needs_review', 'approved', 'rejected')),
    bundle_sha256 CHAR(64) NOT NULL,
    artifact_path TEXT NOT NULL,
    report JSONB NOT NULL,
    metric_evidence JSONB NOT NULL,
    agent_run JSONB NOT NULL,
    report_markdown TEXT NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX IF NOT EXISTS macro_insight_reports_scope_idx
    ON cid_analytics.macro_insight_reports
    (report_type, period_end DESC, topic);

CREATE OR REPLACE VIEW cid_analytics.current_macro_insight_reports AS
SELECT *
FROM cid_analytics.macro_insight_reports
WHERE is_current;
