CREATE TABLE IF NOT EXISTS raw_content_blobs (
    sha256 CHAR(64) CHARACTER SET ascii PRIMARY KEY,
    byte_count BIGINT UNSIGNED NOT NULL,
    content LONGBLOB NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS raw_source_revisions (
    snapshot_id VARCHAR(96) CHARACTER SET ascii PRIMARY KEY,
    repository VARCHAR(255) NOT NULL,
    repository_url VARCHAR(1024) NOT NULL,
    branch_name VARCHAR(255) NOT NULL,
    revision VARCHAR(160) CHARACTER SET ascii NOT NULL,
    fetched_at DATETIME(6) NOT NULL,
    manifest_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    manifest JSON NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_raw_repository_revision (repository, revision)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS raw_source_files (
    snapshot_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    source_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    source_path VARCHAR(1024) NOT NULL,
    audience VARCHAR(64) NOT NULL,
    archived BOOLEAN NOT NULL,
    content_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    byte_count BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (snapshot_id, source_id),
    CONSTRAINT fk_raw_file_revision FOREIGN KEY (snapshot_id)
        REFERENCES raw_source_revisions(snapshot_id) ON DELETE CASCADE,
    CONSTRAINT fk_raw_file_blob FOREIGN KEY (content_sha256)
        REFERENCES raw_content_blobs(sha256)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS core_developers (
    developer_id VARCHAR(96) CHARACTER SET ascii PRIMARY KEY,
    name VARCHAR(512) NOT NULL,
    location VARCHAR(512),
    github_url VARCHAR(2048),
    links JSON NOT NULL,
    payload JSON NOT NULL,
    payload_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS core_projects (
    project_id VARCHAR(96) CHARACTER SET ascii PRIMARY KEY,
    developer_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    name VARCHAR(512) NOT NULL,
    canonical_url VARCHAR(2048) NOT NULL,
    primary_url VARCHAR(2048) NOT NULL,
    lifecycle_status VARCHAR(64) NOT NULL,
    description LONGTEXT NOT NULL,
    source_board VARCHAR(96) NOT NULL,
    first_collected_on DATE,
    source_snapshot_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    attributes JSON NOT NULL,
    payload JSON NOT NULL,
    payload_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    KEY ix_core_projects_developer (developer_id),
    KEY ix_core_projects_collected (first_collected_on),
    CONSTRAINT fk_core_project_developer FOREIGN KEY (developer_id)
        REFERENCES core_developers(developer_id),
    CONSTRAINT fk_core_project_revision FOREIGN KEY (source_snapshot_id)
        REFERENCES raw_source_revisions(snapshot_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS core_project_versions (
    project_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    payload_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    source_snapshot_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    changed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    payload JSON NOT NULL,
    PRIMARY KEY (project_id, payload_sha256),
    CONSTRAINT fk_core_version_project FOREIGN KEY (project_id)
        REFERENCES core_projects(project_id) ON DELETE CASCADE,
    CONSTRAINT fk_core_version_revision FOREIGN KEY (source_snapshot_id)
        REFERENCES raw_source_revisions(snapshot_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS core_source_records (
    source_record_id VARCHAR(128) CHARACTER SET ascii PRIMARY KEY,
    snapshot_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    project_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    developer_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    source_revision VARCHAR(160) CHARACTER SET ascii NOT NULL,
    source_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    source_path VARCHAR(1024) NOT NULL,
    source_board VARCHAR(96) NOT NULL,
    line_start INT UNSIGNED NOT NULL,
    line_end INT UNSIGNED NOT NULL,
    collected_on DATE,
    raw_markdown LONGTEXT NOT NULL,
    payload JSON NOT NULL,
    payload_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    KEY ix_core_records_project (project_id),
    CONSTRAINT fk_core_record_project FOREIGN KEY (project_id)
        REFERENCES core_projects(project_id),
    CONSTRAINT fk_core_record_developer FOREIGN KEY (developer_id)
        REFERENCES core_developers(developer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS core_parse_issues (
    issue_id VARCHAR(128) CHARACTER SET ascii PRIMARY KEY,
    snapshot_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    source_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    source_path VARCHAR(1024) NOT NULL,
    line_number INT UNSIGNED NOT NULL,
    severity VARCHAR(32) NOT NULL,
    issue_code VARCHAR(96) NOT NULL,
    message LONGTEXT NOT NULL,
    raw_markdown LONGTEXT NOT NULL,
    payload JSON NOT NULL,
    payload_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS insight_project_analyses (
    analysis_id VARCHAR(128) CHARACTER SET ascii PRIMARY KEY,
    project_id VARCHAR(96) CHARACTER SET ascii NOT NULL,
    analyzed_at DATETIME(6) NOT NULL,
    agent VARCHAR(64) NOT NULL,
    model VARCHAR(160) NOT NULL,
    execution_surface VARCHAR(96),
    reasoning_effort VARCHAR(32),
    prompt_version VARCHAR(96) NOT NULL,
    analysis_schema_version VARCHAR(32) NOT NULL,
    taxonomy_version VARCHAR(64) NOT NULL,
    source_fingerprint CHAR(64) CHARACTER SET ascii NOT NULL,
    run_status VARCHAR(32) NOT NULL,
    analysis_confidence DOUBLE NOT NULL,
    evidence_coverage DOUBLE NOT NULL,
    bundle_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    artifact_path VARCHAR(2048) NOT NULL,
    analysis JSON NOT NULL,
    evidence JSON NOT NULL,
    agent_run JSON NOT NULL,
    analysis_job JSON,
    execution_record JSON,
    source_snapshots JSON,
    research_attempts JSON,
    review_resolution JSON,
    brief_markdown LONGTEXT NOT NULL,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    current_project_id VARCHAR(96) CHARACTER SET ascii
        GENERATED ALWAYS AS (CASE WHEN is_current = 1 THEN project_id ELSE NULL END) STORED,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_insight_one_current (current_project_id),
    KEY ix_insight_project (project_id),
    KEY ix_insight_model (agent, model),
    CONSTRAINT fk_insight_project FOREIGN KEY (project_id)
        REFERENCES core_projects(project_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS insight_evidence_items (
    analysis_id VARCHAR(128) CHARACTER SET ascii NOT NULL,
    evidence_id VARCHAR(128) CHARACTER SET ascii NOT NULL,
    source_type VARCHAR(96) NOT NULL,
    source_url VARCHAR(2048) NOT NULL,
    source_snapshot_id VARCHAR(128) CHARACTER SET ascii,
    accessed_at DATETIME(6) NOT NULL,
    strength VARCHAR(32) NOT NULL,
    supports_fields JSON NOT NULL,
    excerpt LONGTEXT NOT NULL,
    payload JSON NOT NULL,
    PRIMARY KEY (analysis_id, evidence_id),
    CONSTRAINT fk_evidence_analysis FOREIGN KEY (analysis_id)
        REFERENCES insight_project_analyses(analysis_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS insight_evidence_source_snapshots (
    analysis_id VARCHAR(128) CHARACTER SET ascii NOT NULL,
    snapshot_id VARCHAR(128) CHARACTER SET ascii NOT NULL,
    source_url VARCHAR(2048) NOT NULL,
    captured_at DATETIME(6) NOT NULL,
    content_format VARCHAR(64) NOT NULL,
    content_sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    byte_count BIGINT UNSIGNED NOT NULL,
    truncated BOOLEAN NOT NULL,
    content LONGBLOB NOT NULL,
    payload JSON NOT NULL,
    PRIMARY KEY (analysis_id, snapshot_id),
    CONSTRAINT fk_evidence_snapshot_analysis FOREIGN KEY (analysis_id)
        REFERENCES insight_project_analyses(analysis_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
