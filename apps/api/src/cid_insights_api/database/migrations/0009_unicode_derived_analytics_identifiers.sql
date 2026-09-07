ALTER TABLE analytics_comparisons
    MODIFY COLUMN comparison_id VARCHAR(240)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL;

ALTER TABLE analytics_trend_results
    MODIFY COLUMN trend_id VARCHAR(240)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
    MODIFY COLUMN comparison_id VARCHAR(240)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL;

ALTER TABLE analytics_rolling_windows
    MODIFY COLUMN rolling_window_id VARCHAR(240)
        CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL;
