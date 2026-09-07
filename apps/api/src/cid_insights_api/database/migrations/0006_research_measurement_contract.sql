ALTER TABLE analytics_period_populations
    ADD COLUMN total_project_count BIGINT UNSIGNED NOT NULL DEFAULT 0 AFTER denominator,
    ADD COLUMN analyzed_project_count BIGINT UNSIGNED NOT NULL DEFAULT 0 AFTER total_project_count,
    ADD COLUMN analysis_coverage DOUBLE NOT NULL DEFAULT 0 AFTER analyzed_project_count,
    ADD COLUMN developer_count BIGINT UNSIGNED NOT NULL DEFAULT 0 AFTER analysis_coverage,
    ADD COLUMN repeat_developer_count BIGINT UNSIGNED NOT NULL DEFAULT 0 AFTER developer_count,
    ADD COLUMN repeat_developer_share DOUBLE NOT NULL DEFAULT 0 AFTER repeat_developer_count,
    ADD COLUMN source_board_project_counts JSON NULL AFTER repeat_developer_share,
    ADD COLUMN project_ids JSON NULL AFTER source_board_project_counts;

ALTER TABLE analytics_comparisons
    ADD COLUMN recent_coverage DOUBLE NOT NULL DEFAULT 0 AFTER share_change_pp,
    ADD COLUMN baseline_coverage DOUBLE NOT NULL DEFAULT 0 AFTER recent_coverage,
    ADD COLUMN precision_met BOOLEAN NOT NULL DEFAULT FALSE AFTER q_value,
    ADD COLUMN coverage_met BOOLEAN NOT NULL DEFAULT FALSE AFTER precision_met;

ALTER TABLE analytics_trend_results
    ADD COLUMN comparison_id VARCHAR(240) CHARACTER SET ascii NULL AFTER metric_id;

CREATE TABLE IF NOT EXISTS analytics_rolling_windows (
    analytics_run_id VARCHAR(160) CHARACTER SET ascii NOT NULL,
    rolling_window_id VARCHAR(240) CHARACTER SET ascii NOT NULL,
    metric_id VARCHAR(240) CHARACTER SET ascii NOT NULL,
    period_grain VARCHAR(32) NOT NULL,
    window_size INT UNSIGNED NOT NULL,
    end_period_id VARCHAR(32) CHARACTER SET ascii NOT NULL,
    metric_count BIGINT UNSIGNED NOT NULL,
    denominator BIGINT UNSIGNED NOT NULL,
    metric_value DOUBLE NOT NULL,
    unknown_count BIGINT UNSIGNED NOT NULL,
    coverage DOUBLE NOT NULL,
    ci_low DOUBLE,
    ci_high DOUBLE,
    payload JSON NOT NULL,
    PRIMARY KEY (analytics_run_id, rolling_window_id),
    KEY ix_analytics_rolling_metric_end (metric_id, end_period_id),
    CONSTRAINT fk_analytics_rolling_run FOREIGN KEY (analytics_run_id)
        REFERENCES analytics_runs(analytics_run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
