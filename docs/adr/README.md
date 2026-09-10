# Architecture Decision Records

ADR 用于记录会长期影响产品、数据或系统边界的决定。

## 状态

- `Proposed`：讨论中；
- `Accepted`：已接受，后续方案应遵循；
- `Superseded`：被新 ADR 替代；
- `Rejected`：未采用。

## 索引

| ADR | 状态 | 决策 |
| --- | --- | --- |
| [0001](0001-positioning-as-decision-baseline.md) | Accepted | 最新定位作为统一决策基线 |
| [0002](0002-separate-facts-and-inferences.md) | Accepted | 事实、推断与编辑洞察分离 |
| [0003](0003-greenfield-target-architecture.md) | Accepted | 目标架构不受遗留原型约束 |
| [0004](0004-static-first-data-product.md) | Superseded | 离线流水线与静态优先 Web 产品 |
| [0005](0005-agent-research-deterministic-analytics.md) | Accepted | Agent 项目研究与确定性分析分离 |
| [0006](0006-vue-vite-echarts-web-framework.md) | Accepted | Vue 3、Vite 与 ECharts 作为 Web 框架 |
| [0007](0007-private-production-public-publication.md) | Accepted | 私有生产系统与公开成果分发分离 |
| [0008](0008-rds-postgresql-production-persistence.md) | Superseded | 阿里云 RDS PostgreSQL 作为生产持久化层 |
| [0009](0009-two-stage-llm-insight.md) | Accepted | 项目级与聚合级 LLM Insight 由确定性统计隔离 |
| [0010](0010-separate-web-api-and-online-submission.md) | Accepted | Web 前后端分离与线上数据提交 |
| [0011](0011-rds-mysql-incremental-storage-and-web-release.md) | Accepted | RDS MySQL、增量数据资产与轻量 Web Release |
| [0012](0012-browser-projection-and-immutable-release-data.md) | Accepted | Browser Projection 与不可变 Release 数据 |
| [0013](0013-two-layer-project-framework.md) | Accepted | 数据生产与分析、Web 产品两层框架 |
| [0014](0014-dual-region-web-deployment.md) | Accepted | 中国大陆与海外双区域 Web 部署 |

## 新 ADR 模板

```md
# ADR NNNN：标题

- 状态：
- 日期：
- 决策者：

## 背景
## 决策
## 影响
## 未解决问题
## 替代方案
```
