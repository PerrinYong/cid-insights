# DuckDB / Parquet 分析快照

> 当前契约：Analytical Snapshot 1.0
>
> 适用范围：本地、CI 和离线发布流程
>
> 事实来源：通过校验的 serving bundle 与正式 Analysis Artifact

## 1. 目的

分析快照为每个 `data_version` 保存可重复查询的数据层，使维护者可以：

- 用 SQL 对账页面、报告和正式分析资产；
- 查询 Canonical、Enriched 与 Metrics 明细；
- 保留可跨工具读取的 Parquet；
- 在不启动 Web 应用的情况下研究数据；
- 在发布前阻断项目数、声明、证据、矩阵或报告不一致。

它不是新的事实来源。原始 Source Record 和通过审核的 Analysis Artifact 仍是可重建
输入；DuckDB 文件与 Parquet 都可以删除并从同一 serving 版本重新生成。

## 2. 目录

```text
data/analytical/
├── current.json
└── {data_version}/
    ├── manifest.json
    ├── catalog.duckdb
    ├── canonical/
    │   ├── canonical_projects.parquet
    │   ├── canonical_developers.parquet
    │   └── canonical_source_records.parquet
    ├── enriched/
    │   ├── enriched_project_analyses.parquet
    │   ├── enriched_project_dimensions.parquet
    │   ├── enriched_claims.parquet
    │   └── enriched_evidence.parquet
    └── metrics/
        ├── metric_snapshots.parquet
        ├── distribution_items.parquet
        ├── matrix_cells.parquet
        ├── association_rules.parquet
        ├── similar_projects.parquet
        ├── trend_window_coverage.parquet
        ├── insight_candidates.parquet
        ├── research_period_populations.parquet
        ├── research_metric_definitions.parquet
        ├── research_metric_observations.parquet
        ├── research_comparisons.parquet
        ├── research_trend_results.parquet
        ├── research_chart_datasets.parquet
        ├── research_chart_specs.parquet
        ├── publications.parquet
        └── publication_projects.parquet
```

`manifest.json` 记录 DuckDB 版本、每张关系表的层次、行数、Parquet 路径、字节数和
SHA-256，同时保存全部 SQL 对账结果。`current.json` 只在完整快照验证后切换。

`enriched_project_dimensions` 将 Project Analysis 2.2 的业务与技术分类投影为长表，包含
`human_need`、`technical_domain`、`technical_layer` 和 `technology`。Metrics 层从这些受控
分类确定性生成分布、交叉矩阵、相似项目信号和趋势候选；自由文本结论不直接参与计数。

## 3. 构建

安装 Python 3.12 和项目依赖：

```powershell
uv sync --extra dev --locked
```

周/月统计、Macro 或发布边界通过控制面构建：

```powershell
.\scripts\cid-insights.ps1 -Phase Compile
```

也可以从已有、校验和完整的 serving 版本单独重建：

```powershell
uv run python -m cid_insights build-analytical `
  --serving-manifest data/serving/<data_version>/manifest.json `
  --output data/analytical
```

同一数据版本重复执行时只验证并复用既有快照。版本目录存在但 manifest 缺失、文件被
修改、行数不一致或对账失败时，程序拒绝复用，不会静默覆盖。

## 4. 查询

直接查询 catalog：

```python
import duckdb

with duckdb.connect(
    "data/analytical/<data_version>/catalog.duckdb",
    read_only=True,
) as connection:
    rows = connection.execute(
        """
        SELECT primary_domain, count(*) AS projects
        FROM enriched_project_analyses
        WHERE analysis_status = 'approved'
        GROUP BY 1
        ORDER BY 2 DESC, 1
        """
    ).fetchall()
```

Parquet 可以独立读取：

```sql
SELECT *
FROM read_parquet(
  'data/analytical/<data_version>/metrics/matrix_cells.parquet'
)
WHERE eligible_for_insight;
```

例如，业务需要与技术范围的交叉关系直接读取冻结矩阵，而不让 LLM 重新计数：

```sql
SELECT x_value AS human_need, y_value AS technical_domain, count, share_of_x
FROM matrix_cells
WHERE matrix_id = 'human_need__technical_domain'
  AND eligible_for_insight
ORDER BY count DESC, human_need, technical_domain;
```

分析查询必须显式过滤 `analysis_status = 'approved'`，除非任务本身是在审计 stale
分析。`first_collected_on` 是上游收录日期，不是项目发布日期。

## 5. 发布对账

Analytical Snapshot 1.0 在每次构建时从不同发布对象交叉验证：

1. 项目数；
2. 开发者数；
3. 通过审核的分析数；
4. 声明总数；
5. 有证据声明数；
6. Evidence 数；
7. 矩阵单元总数；
8. 达到样本门槛的矩阵单元数；
9. 趋势窗口覆盖记录数；
10. Research 周期总体数；
11. Research 指标定义数；
12. Research 指标观察数；
13. Research Chart Spec 数；
14. Serving 报告投影数；
15. Serving 报告与代表项目关系数。

任一检查失败都会使 `build-analytical` 失败。`publish-run` 将保持
`aggregating`，不会发布新的浏览器指针，也不会推进来源、链接健康或身份复核基线。

## 6. 当前边界

- 现有确定性 Python 领域逻辑仍负责构造 Analytics Payload；DuckDB 负责本地规范化快照、
  查询和独立 SQL 对账。
- 这避免在同一迭代中重写已验证的矩阵、关联和相似度算法。后续只有在 SQL 版本具备
  等价回归证据后，才逐项迁移计算职责。
- 快照在构建和校验期间不可原地改写。校验通过后原子替换 current，并删除旧 DuckDB / Parquet
  目录；不提供跨构建版本比较。真实时间变化由当前 Source 中的时间字段和当前 Research Analytics
  计算，不从旧编译快照反推。
- `data/analytical` 是可重建运行产物，不进入 Git；正式 Analysis Artifact 和浏览器
  Serving 数据也不进入私有仓库版本历史，正式数据通过认证 API 增量持久化。
- 阿里云 RDS MySQL 是目标生产持久化系统。Raw、Core 和 Project Insight 保存 current，
  Analytics 和 Report 按有效报告范围保存 current，Web Release 只保存当前引用。它不取代 DuckDB /
  Parquet 的可重建计算与独立对账职责。`publications.parquet` 是本地 Serving 报告投影的
  关系表名，不是线上 Publication 存储模型；RDS 中的 `WebRelease` 只保存引用，
  不永久复制每个完整 Bundle。详见 [RDS 数据存储](rds-storage.md)。
