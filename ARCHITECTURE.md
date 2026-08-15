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

当前框架由 `pipeline`、`scripts`、`prompts`、`data`、`apps/api` 和 `apps/web`
组成。LLM 在本地生成可审计资产，确定性客户端经认证 API 提交，FastAPI 事务式写入
RDS MySQL，Vue 只读取 current Web Release。原始、项目和单项目 Insight 按真实变化增量
保存；总体统计和报告按周/月冻结。Macro 报告使用独立 Owner Review 绑定精确 Bundle
哈希。MySQL Migration、增量提交协议、轻量 Web Release 与跨平台控制入口已实现；真实
RDS 实例的网络、TLS、备份与恢复仍需生产验收。早期 Python /
DeepSeek / Vue 原型已从当前工作树移除，只保留在 Git 历史中。
