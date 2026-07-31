CREATE TABLE IF NOT EXISTS cid_ops.api_submissions (
    submission_id TEXT PRIMARY KEY,
    submission_kind TEXT NOT NULL
        CHECK (
            submission_kind IN (
                'raw_snapshot',
                'normalized_snapshot',
                'project_insight',
                'publication',
                'macro_insight'
            )
        ),
    idempotency_key TEXT NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    resource_id TEXT NOT NULL,
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (submission_kind, idempotency_key)
);

CREATE INDEX IF NOT EXISTS api_submissions_resource_idx
    ON cid_ops.api_submissions (submission_kind, resource_id);
