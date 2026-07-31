# CID Insights 文档中心

本文档中心是私有生产仓库 `PerrinYong/cid-insights` 的产品、数据、工程和运营规范统一
入口。公开摘要仓库不复制这些内部实现文档。

## 文档权威顺序

当不同文档产生冲突时，按以下顺序处理：

1. [项目定位书](product/positioning.md)
2. 已接受的 [ADR](adr/README.md)
3. 产品、数据和工程规范
4. 路线图与阶段计划
5. README、操作说明和代码注释

定位书定义“为什么做、为谁做、什么不做”；方案文档定义“本次具体做什么”；实现和测试证明“实际上做成了什么”。

## 产品

- [项目定位书](product/positioning.md)：使命、用户、价值、边界和长期方向。
- [产品范围](product/product-scope.md)：阶段范围、核心能力和非目标。
- [产品信息架构](product/information-architecture.md)：页面、用户任务和导航关系。

## 设计

- [数据聚合、分析与结果呈现](design/data-aggregation-analysis-presentation.md)：V1.1 Agent、指标、页面和图表总设计。
- [前端视觉框架](design/frontend-visual-framework.md)：视觉语言、页面骨架、图表与响应式。

## 数据

- [数据模型](data/data-model.md)：核心实体、字段组和版本原则。
- [DuckDB / Parquet 分析快照](data/analytical-snapshot.md)：持久分析层、关系表、SQL 对账与查询方式。
- [阿里云 RDS MySQL 数据存储](data/rds-storage.md)：增量数据资产、周期统计与报告、轻量 Web Release 和迁移边界。
- [来源、推断与质量规范](data/provenance-and-quality.md)：证据类型、质量门槛和发布要求。
- [标签治理](data/taxonomy-governance.md)：标签定义、版本和迁移流程。

## 工程

- [系统架构](engineering/architecture.md)：目标分层、模块职责和数据流。
- [目标技术栈](engineering/target-stack.md)：从定位重新选择的 Web、数据、发布和质量工具链。
- [目标仓库结构](engineering/repository-structure.md)：当前目录边界和依赖方向。
- [开发工作流](engineering/development.md)：环境、分支、配置和变更流程。
- [测试策略](engineering/testing.md)：测试层次、夹具和发布门槛。

## 内容与运营

- [统一任务控制面](operations/control-plane.md)：全部步骤、跨平台脚本以及人类 / Agent 两种执行方式。
- [第一阶段系统交付与操作入口](operations/stage-one-delivery.md)：当前可交付结论、真实进度、手动 Insight、程序分析、数据编译和下一阶段边界。
- [项目 Owner 日常维护与发布手册](operations/owner-daily-workflow.md)：从增量同步、本地 ChatGPT 研究到 README、网页、验证和部署的完整操作入口。
- [内容运营](operations/content-operations.md)：日常、每周、每月内容生产。
- [发布与可观测性](operations/release-management.md)：批次、发布、回滚和运行记录。
- [每日运行手册](operations/daily-production-runbook.md)：当前手动运行、未来 Scheduled task、恢复和复核。

## 规划

- [当前状态与差距](planning/current-state.md)：现有代码审计和定位差距。
- [项目定位对齐矩阵](planning/alignment-matrix.md)：定位章节、权威文档和功能状态映射。
- [路线图](planning/roadmap.md)：阶段目标和完成定义。
- [实施方案输入模板](planning/implementation-input-template.md)：下轮功能方案的必要输入。

## 决策与术语

- [ADR 索引](adr/README.md)
- [私有生产系统与公开成果分发](adr/0007-private-production-public-publication.md)
- [RDS MySQL、增量数据资产与轻量 Web Release](adr/0011-rds-mysql-incremental-storage-and-web-release.md)
- [历史：RDS PostgreSQL 生产持久化](adr/0008-rds-postgresql-production-persistence.md)
- [项目术语表](glossary.md)

## 文档维护规则

- 文档中的“已完成”必须能够由代码、测试或发布结果证明。
- 计划中的能力使用“计划”“目标”或“待实现”，不得使用已经上线的语气。
- 任何数据口径变化必须同步更新数据模型、质量规范和变更记录。
- 任何产品边界变化必须先更新定位或创建 ADR。
- 文档链接使用仓库相对路径，避免依赖个人笔记目录。
