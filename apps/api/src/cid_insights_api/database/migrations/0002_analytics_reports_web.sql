CREATE TABLE IF NOT EXISTS analytics_runs (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii PRIMARY KEY,
    data_version VARCHAR(128) CHARACTER SET ascii NOT NULL,
    run_type VARCHAR(32) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    source_snapshot_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    source_revision VARCHAR(160) CHARACTER SET ascii NOT NULL,
    taxonomy_version VARCHAR(64) NOT NULL,
    quality_policy_version VARCHAR(64) NOT NULL,
    generated_at DATETIME(6) NOT NULL,
    payload_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    metadata JSON NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    KEY ix_analytics_period (run_type, period_end),
    KEY ix_analytics_version (data_version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS analytics_metrics (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    namespace VARCHAR(96) CHARACTER SET ascii NOT NULL,
    metric_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    dimension_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    label VARCHAR(512) NOT NULL,
    metric_value DOUBLE,
    numerator DOUBLE,
    denominator DOUBLE,
    unit VARCHAR(32) NOT NULL,
    dimensions JSON NOT NULL,
    payload JSON NOT NULL,
    PRIMARY KEY (analytics_run_id, namespace, metric_id, dimension_sha256),
    CONSTRAINT fk_metric_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS analytics_chart_datasets (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    chart_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    chart_type VARCHAR(64) NOT NULL,
    source_path VARCHAR(512) CHARACTER SET ascii NOT NULL,
    sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    payload JSON NOT NULL,
    PRIMARY KEY (analytics_run_id, chart_id),
    CONSTRAINT fk_chart_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS analytics_insight_candidates (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    insight_id VARCHAR(128) CHARACTER SET ascii NOT NULL,
    insight_type VARCHAR(96) NOT NULL,
    subject JSON NOT NULL,
    strength VARCHAR(32) NOT NULL,
    payload JSON NOT NULL,
    PRIMARY KEY (analytics_run_id, insight_id),
    CONSTRAINT fk_candidate_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS report_insight_jobs (
    macro_job_id VARCHAR(160) CHARACTER SET ascii PRIMARY KEY,
    report_id VARCHAR(160) CHARACTER SET ascii NOT NULL UNIQUE,
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    report_type VARCHAR(32) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    topic VARCHAR(512),
    prompt_version VARCHAR(96) NOT NULL,
    report_schema_version VARCHAR(32) NOT NULL,
    taxonomy_version VARCHAR(64) NOT NULL,
    quality_policy_version VARCHAR(64) NOT NULL,
    triggered_via VARCHAR(64) NOT NULL,
    requested_at DATETIME(6) NOT NULL,
    job_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    artifact_path VARCHAR(2048) NOT NULL,
    payload JSON NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_report_job_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS report_insight_reports (
    report_id VARCHAR(160) CHARACTER SET ascii PRIMARY KEY,
    macro_job_id VARCHAR(160) CHARACTER SET ascii NOT NULL UNIQUE,
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    data_version VARCHAR(128) CHARACTER SET ascii NOT NULL,
    report_type VARCHAR(32) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    topic VARCHAR(512),
    generated_at DATETIME(6) NOT NULL,
    agent VARCHAR(64) NOT NULL,
    model VARCHAR(160) NOT NULL,
    execution_surface VARCHAR(96) NOT NULL,
    reasoning_effort VARCHAR(32) NOT NULL,
    prompt_version VARCHAR(96) NOT NULL,
    report_schema_version VARCHAR(32) NOT NULL,
    review_status VARCHAR(32) NOT NULL,
    bundle_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    artifact_path VARCHAR(2048) NOT NULL,
    statistical_summary JSON NOT NULL,
    narrative JSON NOT NULL,
    metric_evidence JSON NOT NULL,
    agent_run JSON NOT NULL,
    owner_review JSON NOT NULL,
    report_markdown LONGTEXT NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    current_scope CHAR(64) CHARACTER SET ascii
        GENERATED ALWAYS AS (
            CASE WHEN is_current = 1
                THEN SHA2(CONCAT(report_type, ':', COALESCE(topic, '')), 256)
                ELSE NULL
            END
        ) STORED,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_report_current_scope (current_scope),
    KEY ix_report_period (report_type, period_end),
    CONSTRAINT fk_report_job FOREIGN KEY (macro_job_id)
        REFERENCES report_insight_jobs(macro_job_id),
    CONSTRAINT fk_report_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS web_releases (
    release_id VARCHAR(160) CHARACTER SET ascii PRIMARY KEY,
    released_at DATETIME(6) NOT NULL,
    source_revision VARCHAR(160) CHARACTER SET ascii NOT NULL,
    data_version VARCHAR(128) CHARACTER SET ascii NOT NULL,
    project_dataset_fingerprint CHAR(64) CHARACTER SET ascii NOT NULL,
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    report_ids JSON NOT NULL,
    schema_version VARCHAR(32) NOT NULL,
    manifest_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    payload_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    document_count INT UNSIGNED NOT NULL,
    status VARCHAR(32) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_web_release_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS web_current_release (
    pointer_id TINYINT UNSIGNED PRIMARY KEY,
    release_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    switched_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT chk_web_single_pointer CHECK (pointer_id = 1),
    CONSTRAINT fk_web_pointer_release FOREIGN KEY (release_id)
        REFERENCES web_releases(release_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS web_current_documents (
    source_path VARCHAR(512) CHARACTER SET ascii PRIMARY KEY,
    release_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    document_type VARCHAR(96) CHARACTER SET ascii NOT NULL,
    document_key VARCHAR(160) CHARACTER SET ascii NOT NULL,
    sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    byte_count BIGINT UNSIGNED NOT NULL,
    payload JSON NOT NULL,
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    KEY ix_web_document_identity (document_type, document_key),
    CONSTRAINT fk_web_document_release FOREIGN KEY (release_id)
        REFERENCES web_releases(release_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
