CREATE SCHEMA IF NOT EXISTS cid_raw;
CREATE SCHEMA IF NOT EXISTS cid_core;
CREATE SCHEMA IF NOT EXISTS cid_insight;
CREATE SCHEMA IF NOT EXISTS cid_analytics;

CREATE TABLE IF NOT EXISTS cid_ops.sync_runs (
    sync_id TEXT PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    status TEXT NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    source_snapshot_id TEXT,
    data_version TEXT,
    counts JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS cid_raw.source_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    repository TEXT NOT NULL,
    repository_url TEXT NOT NULL,
    branch TEXT NOT NULL,
    revision CHAR(40) NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL,
    manifest_sha256 CHAR(64) NOT NULL,
    manifest JSONB NOT NULL,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX IF NOT EXISTS source_snapshots_revision_idx
    ON cid_raw.source_snapshots (repository, revision);

CREATE TABLE IF NOT EXISTS cid_raw.source_files (
    snapshot_id TEXT NOT NULL
        REFERENCES cid_raw.source_snapshots(snapshot_id) ON DELETE CASCADE,
    source_id TEXT NOT NULL,
    source_path TEXT NOT NULL,
    audience TEXT NOT NULL,
    archived BOOLEAN NOT NULL,
    sha256 CHAR(64) NOT NULL,
    byte_count BIGINT NOT NULL CHECK (byte_count >= 0),
    content BYTEA NOT NULL,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (snapshot_id, source_id)
);

CREATE TABLE IF NOT EXISTS cid_core.developers (
    developer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    location TEXT,
    github_url TEXT,
    links JSONB NOT NULL DEFAULT '[]'::jsonb,
    payload JSONB NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE IF NOT EXISTS cid_core.projects (
    project_id TEXT PRIMARY KEY,
    developer_id TEXT NOT NULL REFERENCES cid_core.developers(developer_id),
    name TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    primary_url TEXT NOT NULL,
    status TEXT NOT NULL,
    description TEXT NOT NULL,
    source_board TEXT NOT NULL,
    first_collected_on DATE,
    source_snapshot_id TEXT NOT NULL
        REFERENCES cid_raw.source_snapshots(snapshot_id),
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload JSONB NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX IF NOT EXISTS projects_developer_idx
    ON cid_core.projects (developer_id);
CREATE INDEX IF NOT EXISTS projects_collected_idx
    ON cid_core.projects (first_collected_on);

CREATE TABLE IF NOT EXISTS cid_core.source_records (
    source_record_id TEXT NOT NULL,
    snapshot_id TEXT NOT NULL
        REFERENCES cid_raw.source_snapshots(snapshot_id) ON DELETE CASCADE,
    project_id TEXT NOT NULL REFERENCES cid_core.projects(project_id),
    developer_id TEXT NOT NULL REFERENCES cid_core.developers(developer_id),
    source_revision CHAR(40) NOT NULL,
    source_id TEXT NOT NULL,
    source_path TEXT NOT NULL,
    source_board TEXT NOT NULL,
    line_start INTEGER NOT NULL CHECK (line_start >= 1),
    line_end INTEGER NOT NULL CHECK (line_end >= line_start),
    collected_on DATE,
    raw_markdown TEXT NOT NULL,
    payload JSONB NOT NULL,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (snapshot_id, source_record_id)
);

CREATE INDEX IF NOT EXISTS source_records_project_idx
    ON cid_core.source_records (project_id);
CREATE INDEX IF NOT EXISTS source_records_snapshot_idx
    ON cid_core.source_records (snapshot_id);

CREATE TABLE IF NOT EXISTS cid_core.parse_issues (
    issue_id TEXT NOT NULL,
    snapshot_id TEXT NOT NULL
        REFERENCES cid_raw.source_snapshots(snapshot_id) ON DELETE CASCADE,
    source_id TEXT NOT NULL,
    source_path TEXT NOT NULL,
    line_number INTEGER NOT NULL CHECK (line_number >= 1),
    severity TEXT NOT NULL,
    code TEXT NOT NULL,
    message TEXT NOT NULL,
    raw_markdown TEXT NOT NULL,
    payload JSONB NOT NULL,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (snapshot_id, issue_id)
);

CREATE TABLE IF NOT EXISTS cid_insight.project_analyses (
    analysis_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    analyzed_at TIMESTAMPTZ NOT NULL,
    agent TEXT NOT NULL,
    model TEXT NOT NULL,
    execution_surface TEXT,
    reasoning_effort TEXT,
    prompt_version TEXT NOT NULL,
    analysis_schema_version TEXT NOT NULL,
    taxonomy_version TEXT NOT NULL,
    source_fingerprint CHAR(64) NOT NULL,
    status TEXT NOT NULL,
    analysis_confidence DOUBLE PRECISION NOT NULL,
    evidence_coverage DOUBLE PRECISION NOT NULL,
    bundle_sha256 CHAR(64) NOT NULL,
    artifact_path TEXT NOT NULL,
    analysis JSONB NOT NULL,
    evidence JSONB NOT NULL,
    agent_run JSONB NOT NULL,
    analysis_job JSONB,
    execution JSONB,
    source_snapshots JSONB,
    research_attempts JSONB,
    review_resolution JSONB,
    brief_markdown TEXT NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX IF NOT EXISTS project_analyses_one_current_idx
    ON cid_insight.project_analyses (project_id)
    WHERE is_current;
CREATE INDEX IF NOT EXISTS project_analyses_model_idx
    ON cid_insight.project_analyses (agent, model);
CREATE INDEX IF NOT EXISTS project_analyses_analyzed_idx
    ON cid_insight.project_analyses (analyzed_at);

CREATE TABLE IF NOT EXISTS cid_insight.evidence_items (
    analysis_id TEXT NOT NULL
        REFERENCES cid_insight.project_analyses(analysis_id) ON DELETE CASCADE,
    evidence_id TEXT NOT NULL,
    source_type TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_snapshot_id TEXT,
    accessed_at TIMESTAMPTZ NOT NULL,
    strength TEXT NOT NULL,
    supports JSONB NOT NULL,
    excerpt TEXT NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (analysis_id, evidence_id)
);

CREATE TABLE IF NOT EXISTS cid_insight.evidence_source_snapshots (
    analysis_id TEXT NOT NULL
        REFERENCES cid_insight.project_analyses(analysis_id) ON DELETE CASCADE,
    snapshot_id TEXT NOT NULL,
    source_url TEXT NOT NULL,
    captured_at TIMESTAMPTZ NOT NULL,
    content_format TEXT NOT NULL,
    content_sha256 CHAR(64) NOT NULL,
    byte_count INTEGER NOT NULL,
    truncated BOOLEAN NOT NULL,
    content BYTEA NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (analysis_id, snapshot_id)
);

CREATE TABLE IF NOT EXISTS cid_analytics.publication_versions (
    data_version TEXT PRIMARY KEY,
    generated_at TIMESTAMPTZ NOT NULL,
    manifest_sha256 CHAR(64) NOT NULL,
    manifest JSONB NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX IF NOT EXISTS publication_versions_one_current_idx
    ON cid_analytics.publication_versions ((is_current))
    WHERE is_current;

CREATE TABLE IF NOT EXISTS cid_analytics.publication_documents (
    data_version TEXT NOT NULL
        REFERENCES cid_analytics.publication_versions(data_version) ON DELETE CASCADE,
    document_type TEXT NOT NULL,
    document_key TEXT NOT NULL,
    source_path TEXT NOT NULL,
    sha256 CHAR(64) NOT NULL,
    byte_count BIGINT NOT NULL,
    payload JSONB NOT NULL,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (data_version, document_type, document_key)
);

CREATE INDEX IF NOT EXISTS publication_documents_lookup_idx
    ON cid_analytics.publication_documents (document_type, document_key);

CREATE TABLE IF NOT EXISTS cid_analytics.metric_snapshots (
    data_version TEXT NOT NULL
        REFERENCES cid_analytics.publication_versions(data_version) ON DELETE CASCADE,
    namespace TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    label TEXT NOT NULL,
    value DOUBLE PRECISION,
    numerator DOUBLE PRECISION,
    denominator DOUBLE PRECISION,
    unit TEXT NOT NULL,
    dimensions JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload JSONB NOT NULL,
    PRIMARY KEY (data_version, namespace, metric_id, dimensions)
);

CREATE TABLE IF NOT EXISTS cid_analytics.insight_candidates (
    data_version TEXT NOT NULL
        REFERENCES cid_analytics.publication_versions(data_version) ON DELETE CASCADE,
    insight_id TEXT NOT NULL,
    insight_type TEXT NOT NULL,
    subject JSONB NOT NULL,
    strength TEXT NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (data_version, insight_id)
);

CREATE OR REPLACE VIEW cid_insight.current_project_analyses AS
SELECT *
FROM cid_insight.project_analyses
WHERE is_current;

CREATE OR REPLACE VIEW cid_core.current_developers AS
SELECT *
FROM cid_core.developers
WHERE is_current;

CREATE OR REPLACE VIEW cid_core.current_projects AS
SELECT *
FROM cid_core.projects
WHERE is_current;

CREATE OR REPLACE VIEW cid_analytics.current_publication_documents AS
SELECT document.*
FROM cid_analytics.publication_documents AS document
JOIN cid_analytics.publication_versions AS version
  ON version.data_version = document.data_version
WHERE version.is_current;
