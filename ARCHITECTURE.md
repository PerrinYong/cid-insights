# Architecture

系统架构的权威说明位于：

- [系统架构](docs/engineering/architecture.md)
- [目标技术栈](docs/engineering/target-stack.md)
- [目标仓库结构](docs/engineering/repository-structure.md)
- [数据模型](docs/data/data-model.md)
- [DuckDB / Parquet 分析快照](docs/data/analytical-snapshot.md)
- [来源、推断与质量规范](docs/data/provenance-and-quality.md)
- [V1.3 数据聚合、分析与呈现](docs/design/data-aggregation-analysis-presentation.md)
- [RDS MySQL 增量存储](docs/data/rds-storage.md)
- [日常操作](docs/operations/日常操作.md)
- [构建与部署](docs/operations/构建与部署.md)
- [运行、质量与恢复参考](docs/operations/运行质量与恢复参考.md)

当前框架只有两个顶层业务域：

1. `analysis`：`pipeline`、分析 Prompt、配置和本地数据资产，负责来源、项目 Agent、确定性统计、
   Macro Insight 和可发布投影；
2. `product`：`apps/api`、`apps/web`、`deploy` 和生产配置，负责 MySQL、FastAPI、Vue Web、发布、
   部署与运维。

两层通过版本化 Schema、Submission Contract、Browser Projection、Web Release Manifest 和认证
API 连接；`scripts` 只是统一控制入口。MySQL 实现与 Migration 归属产品层，分析层不直连生产
数据库。当前事实以[当前状态](docs/planning/current-state.md)与控制面检查为准。
