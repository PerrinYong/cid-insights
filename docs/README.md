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

- [数据聚合、分析与结果呈现](design/data-aggregation-analysis-presentation.md)：V2.2 项目研究、统计、Macro、存储和呈现总设计。
- [前端呈现与视觉框架](design/frontend-visual-framework.md)：阅读层级、组件、视觉语言、图表、图标与响应式。

## 数据

- [分析过程与真实结果导读](data/analysis-walkthrough.md)：原始记录、两次 LLM、统计公式、图表读法，以及当前数据与报告的实际结论和限制。
- [数据模型](data/data-model.md)：核心实体、字段组和版本原则。
- [DuckDB / Parquet 分析快照](data/analytical-snapshot.md)：持久分析层、关系表、SQL 对账与查询方式。
- [研究统计与 Macro Insight](data/research-analytics.md)：测量口径、统计推断、冻结研究包、报告门禁与图表契约。
- [阿里云 RDS MySQL 数据存储](data/rds-storage.md)：增量数据资产、周期统计与报告、轻量 Web Release 和迁移边界。
- [来源、推断与质量规范](data/provenance-and-quality.md)：证据类型、质量门槛和发布要求。
- [标签治理](data/taxonomy-governance.md)：标签定义、版本和迁移流程。

## 工程

- [系统架构](engineering/architecture.md)：当前分层、模块职责和数据流。
- [目标技术栈](engineering/target-stack.md)：已实现的 Web、研究统计、存储、发布和质量工具链。
- [仓库结构](engineering/repository-structure.md)：当前目录边界和依赖方向。
- [开发工作流](engineering/development.md)：环境、分支、配置和变更流程。
- [测试策略](engineering/testing.md)：测试层次、夹具和发布门槛。

## 操作与部署

- [日常操作](operations/日常操作.md)：数据解析、项目 Insight、程序统计、宏观 Insight、上传、验证和异常处理。
- [构建与部署](operations/构建与部署.md)：本地构建、RDS、API、Web、ECS cron、首次上线和回滚。
- [运行、质量与恢复参考](operations/运行质量与恢复参考.md)：首次基线、自动化恢复、Attempt、复核、质量门槛和发布不变量。

## 规划

- [当前状态与差距](planning/current-state.md)：当前实现、生产验证、限制和下一步。
- [项目定位对齐矩阵](planning/alignment-matrix.md)：定位章节、权威文档和功能状态映射。
- [路线图](planning/roadmap.md)：阶段目标和完成定义。
- [Web 数据成果呈现实施方案](planning/web-presentation-implementation.md)：完整成果、普通语言、目标路由、呈现编译与分阶段验收。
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
