CREATE TABLE IF NOT EXISTS web_release_document_blobs (
    sha256 CHAR(64) CHARACTER SET ascii PRIMARY KEY,
    byte_count BIGINT UNSIGNED NOT NULL,
    payload JSON NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS web_release_documents (
    release_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    source_path VARCHAR(512) CHARACTER SET ascii NOT NULL,
    document_type VARCHAR(96) CHARACTER SET ascii NOT NULL,
    document_key VARCHAR(160) CHARACTER SET ascii NOT NULL,
    sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (release_id, source_path),
    KEY ix_web_release_document_identity (document_type, document_key),
    KEY ix_web_release_document_sha256 (sha256),
    CONSTRAINT fk_web_release_document_release FOREIGN KEY (release_id)
        REFERENCES web_releases(release_id),
    CONSTRAINT fk_web_release_document_blob FOREIGN KEY (sha256)
        REFERENCES web_release_document_blobs(sha256)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT IGNORE INTO web_release_document_blobs (sha256, byte_count, payload)
SELECT sha256, byte_count, payload
FROM web_current_documents;

INSERT IGNORE INTO web_release_documents
    (release_id, source_path, document_type, document_key, sha256)
SELECT release_id, source_path, document_type, document_key, sha256
FROM web_current_documents;
