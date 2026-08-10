CREATE TABLE IF NOT EXISTS web_release_staged_documents (
    release_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    source_path VARCHAR(512) CHARACTER SET ascii NOT NULL,
    document_type VARCHAR(96) CHARACTER SET ascii NOT NULL,
    document_key VARCHAR(160) CHARACTER SET ascii NOT NULL,
    sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    byte_count BIGINT UNSIGNED NOT NULL,
    payload JSON NOT NULL,
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (release_id, source_path),
    KEY ix_web_staged_release (release_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
