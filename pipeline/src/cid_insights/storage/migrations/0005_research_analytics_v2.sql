ALTER TABLE analytics_runs
    ADD COLUMN metric_registry_version VARCHAR(64) NULL AFTER quality_policy_version,
    ADD COLUMN statistical_method_version VARCHAR(64) NULL AFTER metric_registry_version,
    ADD COLUMN code_revision VARCHAR(128) CHARACTER SET ascii NULL AFTER statistical_method_version,
    ADD COLUMN restates_run_id VARCHAR(160) CHARACTER SET ascii NULL AFTER code_revision,
    ADD COLUMN restatement_reason VARCHAR(1024) NULL AFTER restates_run_id;

CREATE TABLE IF NOT EXISTS analytics_period_populations (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    period_id VARCHAR(32) CHARACTER SET ascii NOT NULL,
    period_grain VARCHAR(32) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    period_status VARCHAR(16) NOT NULL,
    observed_days INT UNSIGNED NOT NULL,
    total_days INT UNSIGNED NOT NULL,
    denominator BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (analytics_run_id, period_id),
    KEY ix_research_period_grain_end (period_grain, period_end),
    CONSTRAINT fk_research_period_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS analytics_metric_definitions (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    metric_id VARCHAR(240) CHARACTER SET ascii NOT NULL,
    metric_version INT UNSIGNED NOT NULL,
    period_grain VARCHAR(32) NOT NULL,
    dimension_name VARCHAR(96) CHARACTER SET ascii,
    dimension_value VARCHAR(160),
    payload JSON NOT NULL,
    PRIMARY KEY (analytics_run_id, metric_id),
    CONSTRAINT fk_research_definition_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS analytics_metric_observations (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    observation_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    metric_id VARCHAR(240) CHARACTER SET ascii NOT NULL,
    period_id VARCHAR(32) CHARACTER SET ascii NOT NULL,
    period_grain VARCHAR(32) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    period_status VARCHAR(16) NOT NULL,
    metric_value DOUBLE NOT NULL,
    metric_count BIGINT UNSIGNED NOT NULL,
    denominator BIGINT UNSIGNED NOT NULL,
    unknown_count BIGINT UNSIGNED NOT NULL,
    coverage DOUBLE NOT NULL,
    ci_low DOUBLE,
    ci_high DOUBLE,
    payload JSON NOT NULL,
    PRIMARY KEY (analytics_run_id, observation_id),
    KEY ix_research_observation_metric_period (metric_id, period_end),
    CONSTRAINT fk_research_observation_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS analytics_comparisons (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    comparison_id VARCHAR(240) CHARACTER SET ascii NOT NULL,
    metric_id VARCHAR(240) CHARACTER SET ascii NOT NULL,
    share_change_pp DOUBLE NOT NULL,
    p_value DOUBLE,
    q_value DOUBLE,
    material_effect BOOLEAN NOT NULL,
    comparable BOOLEAN NOT NULL,
    payload JSON NOT NULL,
    PRIMARY KEY (analytics_run_id, comparison_id),
    KEY ix_research_comparison_metric (metric_id),
    CONSTRAINT fk_research_comparison_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS analytics_trend_results (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    trend_id VARCHAR(240) CHARACTER SET ascii NOT NULL,
    metric_id VARCHAR(240) CHARACTER SET ascii NOT NULL,
    direction VARCHAR(32) NOT NULL,
    evidence_grade VARCHAR(32) NOT NULL,
    p_value DOUBLE,
    q_value DOUBLE,
    sensitivity_conflict BOOLEAN NOT NULL,
    confounding_warning BOOLEAN NOT NULL,
    payload JSON NOT NULL,
    PRIMARY KEY (analytics_run_id, trend_id),
    KEY ix_research_trend_grade (evidence_grade, direction),
    CONSTRAINT fk_research_trend_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS analytics_matrices (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    matrix_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    x_dimension VARCHAR(96) CHARACTER SET ascii NOT NULL,
    y_dimension VARCHAR(96) CHARACTER SET ascii NOT NULL,
    sample_size BIGINT UNSIGNED NOT NULL,
    payload JSON NOT NULL,
    PRIMARY KEY (analytics_run_id, matrix_id),
    CONSTRAINT fk_research_matrix_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS analytics_chart_specs (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    chart_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    dataset_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    chart_family VARCHAR(32) NOT NULL,
    renderer VARCHAR(16) NOT NULL,
    question VARCHAR(1024) NOT NULL,
    payload JSON NOT NULL,
    PRIMARY KEY (analytics_run_id, chart_id),
    CONSTRAINT fk_research_chart_spec_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS report_claims (
    report_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    claim_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    claim_kind VARCHAR(32) NOT NULL,
    perspective VARCHAR(64) NOT NULL,
    evidence_grade VARCHAR(32),
    statement_text TEXT NOT NULL,
    payload JSON NOT NULL,
    PRIMARY KEY (report_id, claim_id),
    CONSTRAINT fk_report_claim_report FOREIGN KEY (report_id)
        REFERENCES report_insight_reports(report_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS report_claim_references (
    report_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    claim_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    statistic_reference_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    source_kind VARCHAR(32) NOT NULL,
    source_id VARCHAR(240) CHARACTER SET ascii NOT NULL,
    field_path VARCHAR(240) CHARACTER SET ascii NOT NULL,
    observed_value JSON NOT NULL,
    PRIMARY KEY (report_id, claim_id, statistic_reference_id),
    CONSTRAINT fk_report_claim_reference FOREIGN KEY (report_id, claim_id)
        REFERENCES report_claims(report_id, claim_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
