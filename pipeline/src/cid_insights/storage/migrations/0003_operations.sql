CREATE TABLE IF NOT EXISTS ops_sync_runs (
    sync_id VARCHAR(96) CHARACTER SET ascii PRIMARY KEY,
    started_at DATETIME(6) NOT NULL,
    completed_at DATETIME(6),
    run_status VARCHAR(32) NOT NULL,
    source_snapshot_id VARCHAR(96) CHARACTER SET ascii,
    data_version VARCHAR(128) CHARACTER SET ascii,
    counts JSON NOT NULL,
    error_message LONGTEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ops_api_submissions (
    submission_id VARCHAR(96) CHARACTER SET ascii PRIMARY KEY,
    submission_kind VARCHAR(32) CHARACTER SET ascii NOT NULL,
    idempotency_key VARCHAR(160) CHARACTER SET ascii NOT NULL,
    payload_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    resource_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    submitted_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    metadata JSON NOT NULL,
    UNIQUE KEY uq_ops_submission_key (submission_kind, idempotency_key),
    KEY ix_ops_submission_resource (submission_kind, resource_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
