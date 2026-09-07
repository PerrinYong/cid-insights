# ADR 0013：数据生产与分析、Web 产品两层框架

> 状态：已接受<br>
> 日期：2026-09-08<br>
> 决策者：Project Owner

## 背景

系统已经形成来源、项目研究、统计、宏观研究、数据库、API、Web 与 ECS 运维能力，但过去主要按
技术流水线逐段描述。十余个技术层和控制面中混合的 `inspection`、`online_storage`、`deployment`
分类虽然局部准确，却不能直接回答“谁生产洞察、谁交付产品”，数据库实现也曾位于
`pipeline/src/cid_insights/storage`，造成所有权与部署边界不一致。

## 决策

项目只设置两个顶层业务域：

1. **数据生产与分析（analysis）**：获取和规范化公开来源，维护身份与变化，程序化调度项目级
   Agent，完成质量校验、确定性统计、图表数据、Macro/Trend 研究和可发布投影编译。
2. **Web 产品（product）**：通过认证 API 接收已验证成果，管理 RDS MySQL、FastAPI、Vue Web、
   current Web Release、应用构建、部署、健康检查、回滚与线上运维。

两层只通过版本化契约和受控入口连接：JSON Schema、Submission Contract、Browser Projection、
Web Release Manifest 与认证 API。它们是边界，不构成第三个业务层。

数据库运行时与 Migration 归属 `apps/api/src/cid_insights_api/database`。分析层不得持有生产数据库
职责；旧的 `cid_insights.storage` 和 `cid-insights mysql-*` 仅作为现有自动化与不可变旧 Release
的迁移兼容入口，不接受新功能。

Owner 控制面继续保留一个跨平台入口，但步骤目录必须声明 `analysis`、`product` 或同时跨越两层，
支持按层发现。分析与产品分别拥有独立验证步骤，`Verify` 只是依次运行两者的端到端聚合入口。

## 依赖规则

- analysis 可以生成层间契约资产，但不访问 MySQL、HTTP 运行时或浏览器状态；
- product 可以验证并持久化契约资产，但不读取 Analysis Run 工作区、不运行 LLM、不重算指标；
- `scripts/` 只负责路由、恢复和组合，不能成为第三套业务实现；
- `packages/contracts/schema` 只表达跨层协议，不持有业务流程；
- 数据 Release 与应用 Release 独立，必须分别验证兼容性。

## 影响

- 架构、仓库说明和操作文档统一使用两个顶层域，域内仍保留必要的细分模块；
- MySQL 代码、Migration 和数据库测试迁入 Web 产品侧；
- 控制面新增 `Steps -Layer analysis|product`、`AnalysisVerify` 和 `ProductVerify`；
- 现有 `Prepare`、`Analyze`、`Compile`、`PublishOnline`、`EcsDeploy` 等 Phase 名称保持不变；
- 不通过大规模移动稳定的 `pipeline`、`apps`、`data`、`prompts` 目录制造表面整齐。

## 不采用的方案

### 把每个技术步骤提升为顶层架构层

局部职责准确，但认知成本高，不能表达生产方与产品方的所有权。

### 一次性重命名全部顶层目录

会破坏成熟入口、运行记录、Prompt 路径和恢复契约，收益主要是视觉整齐，不采用。

### 把数据库留在分析层

数据库服务于在线持久化、API 查询和 Web Release，应由产品层拥有；分析层只生成并提交已验证资产。
