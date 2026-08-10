ALTER TABLE analytics_metric_definitions
    MODIFY COLUMN metric_id VARCHAR(240)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL;

ALTER TABLE analytics_metric_observations
    MODIFY COLUMN metric_id VARCHAR(240)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL;

ALTER TABLE analytics_comparisons
    MODIFY COLUMN metric_id VARCHAR(240)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL;

ALTER TABLE analytics_trend_results
    MODIFY COLUMN metric_id VARCHAR(240)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL;

ALTER TABLE analytics_rolling_windows
    MODIFY COLUMN metric_id VARCHAR(240)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL;
