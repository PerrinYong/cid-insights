# Architecture

系统架构的权威说明位于：

- [系统架构](docs/engineering/architecture.md)
- [目标技术栈](docs/engineering/target-stack.md)
- [目标仓库结构](docs/engineering/repository-structure.md)
- [数据模型](docs/data/data-model.md)
- [DuckDB / Parquet 分析快照](docs/data/analytical-snapshot.md)
- [来源、推断与质量规范](docs/data/provenance-and-quality.md)
- [V1.1 数据聚合、分析与呈现](docs/design/data-aggregation-analysis-presentation.md)
- [每日运行手册](docs/operations/daily-production-runbook.md)

V1.1 框架由 `pipeline`、`scripts`、`prompts`、`data` 和 `apps/web` 组成。早期
Python / DeepSeek / Vue 原型已从当前工作树移除，只保留在 Git 历史中。
