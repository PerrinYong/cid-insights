# 目标技术栈

> 状态：已实现并验证<br>
> 分析基线：Research Analytics 2.0 / Metric Registry 2026.2 / 统计方法 2.1 / Macro Report 2.1 / Macro Prompt 2.8

## 1. 总体选择

```text
数据生产与分析
  Source → Python 清洗 → Project Insight Agent
  → Pydantic / JSON Schema 门禁
  → DuckDB / Parquet / SciPy / statsmodels
  → Macro Insight Agent → Browser Projection

跨层边界
  版本化 Schema + 认证 Submission API + Web Release

Web 产品
  Alibaba Cloud RDS for MySQL
  → FastAPI public read / authenticated write
  → Vue 3 + TypeScript + Vite + ECharts 6.1
  → Docker Compose / Nginx / ECS 运维
```

这两个顶层业务域及其所有权由 [ADR 0013](../adr/0013-two-layer-project-framework.md) 固定；共享契约与
控制面是边界设施，不再作为额外业务层。生产数据持久化使用阿里云 RDS MySQL。Web 与后端独立部署：Vue 只读取公开 API，
本地数据流水线通过受认证上传接口提交已校验资产，前端和 Agent 均不得直接连接数据库。
API Store、Migration 和上传协议已经按 ADR 0011 切换为 MySQL 增量模型；数据库实现与 Migration
归属 `apps/api/src/cid_insights_api/database/`。`ApiStore` 端口为未来 PostgreSQL Adapter 保留迁移空间。

部署拓扑保持简单：Linux ECS 承载 FastAPI、Nginx 和静态 Vue Web；阿里云 RDS
托管 MySQL；Windows 工作站承载
Python / DuckDB 编译、Codex CLI 与 ChatGPT Desktop。Windows 通过 HTTPS Submission API
上传已校验资产，不通过公网直接访问 MySQL。

## 2. Web 产品层

### Vue 3 + TypeScript + Vite

- Vue 3 Composition API；
- TypeScript 严格模式；
- Vite 独立构建；
- Vue Router；
- 页面按 Overview、Discover、Projects、Trends、Landscape、Reports 与 Methodology 组织；
- URL Search Params 保存筛选状态；
- 生产页面读取后端当前 Web Release；本地回归可读取版本化 Serving Bundle。

Vue Composition API 具有良好的 TypeScript 集成：
[Vue TypeScript with Composition API](https://vuejs.org/guide/typescript/composition-api)。
Vite 生产构建可直接部署为静态站点：
[Vite Static Deploy](https://vite.dev/guide/static-deploy.html)。

### 数据可视化

Apache ECharts 6.1 是主要图表层：

- 模块化导入；
- SVG Renderer；
- ARIA 组件；
- 排序条形、带区间时间序列、效应量森林图和热力矩阵；
- 消费程序生成的 `ChartDataset + ChartSpec`，高密度矩阵用 Canvas，其余默认 SVG；
- 所有核心指标由程序计算，图表组件不猜测口径。

ECharts ARIA 需要显式启用，颜色之外还应使用文字、线型、形状和直接标签：
[ECharts ARIA](https://echarts.apache.org/handbook/en/best-practices/aria/)。

### 视觉系统

- CSS 自定义属性定义颜色、字体、间距、阴影、圆角和状态；
- 风格是现代编辑型数据产品，不是后台模板或数据大屏；
- 产品组件、证据组件、图表组件分离；
- 单序列优先单一根色，比较最多两种非中性色；
- 图表必须有标题、口径副标题、说明和数据入口；
- 不依赖 Hover 才能理解结论。

### 搜索和表格

当前使用浏览器内项目索引、URL Search Params、分析状态筛选和分页。后续：

- 构建时生成轻量搜索索引；
- 分析型表格支持组合筛选、排序和可复制 URL；
- 只有数据量或相关性证明浏览器索引不足时，才引入搜索服务。

## 3. 数据生产与分析层

### Python 3.12+

同步、解析、身份、变化、任务清单、校验、统计和发布使用 Python。

### Pydantic v2 + JSON Schema

Pydantic 是分析契约单一代码来源：

- 验证 Analysis Job、Project Analysis、Evidence 和 Agent Run；
- 生成 JSON Schema Draft 2020-12；
- 校验项目分析 Bundle 的跨文件引用；
- 前端 TypeScript 类型目前与发布契约进行构建和浏览器回归；后续自动生成。

### DuckDB + Parquet

- DuckDB 作为本地和 CI 的分析执行引擎；
- Parquet 作为规范和派生表的交换格式；
- DuckDB 文件可重建，不是唯一事实来源；
- JSON / JSONL 只属于任务、契约或发布层。

DuckDB 可直接、高效读取 Parquet：
[DuckDB Parquet Overview](https://duckdb.org/docs/stable/data/parquet/overview)。

当前 Research Analytics 2.0 由版本化 Python 领域逻辑与 SciPy / statsmodels 生成：
Wilson 区间、Newcombe 差值区间、score test、BH FDR、来源调整的开发者聚类 GEE、
Theil–Sen 和开发者归一化敏感性。DuckDB / Parquet 将 Canonical、Enriched 与
Metrics 规范化为 24 张关系表，并完成 15 项 SQL 独立对账。全局统计与图表
口径不在 LLM、Web 或 SQL 查询中重复实现。

## 4. Web 产品的数据与 API

### Alibaba Cloud RDS for MySQL

- RDS MySQL 8.0、InnoDB 和 `utf8mb4` 是生产持久化基线；当前实例为 8.0.36，工程不依赖
  8.4 专有能力；
- 使用一个 `cid_insights` Database，通过表前缀保持原始、规范、Insight、统计、报告、
  发布和运维的逻辑边界；
- 原始资料按 revision 和内容哈希增量保存，项目和 Project Insight 只在真实变化时新增；
- Analytics Run、Metric、Trend 和 Chart Dataset 按周、月或专题冻结；
- Weekly、Monthly、Trend 与 Topic Report 同时保存程序统计输入和 LLM Narrative；
- Web Release 只保存当前引用，不复制完整 Serving Bundle；
- 数据库迁移由确定性 Python 程序执行，业务数据只能通过认证 API 提交；
- Agent 仍只写任务输出目录，不持有数据库写权限；
- 同步按稳定资源 ID、内容哈希和幂等键执行，并在单个事务内提交；
- RDS 使用 VPC 私网地址、IP 白名单和 TLS，凭据只来自环境或密钥系统。

MySQL Python 驱动使用 PyMySQL。当前 API 每次操作使用短生命周期连接；访问量形成稳定
基线后再依据连接数和延迟决定是否引入连接池，不提前增加依赖。

### FastAPI

- 公开 GET 接口只返回当前发布投影；
- 写接口使用 HTTPS、Bearer Token 与 `Idempotency-Key`；
- Pydantic 在数据库写入前验证原始变化、规范变化、Project Insight、Analytics、Report 和
  Web Release；
- FastAPI 不执行 LLM，也不修改统计结论；
- ECS 通过私网连接 RDS，浏览器只访问 API 域名。

RDS 是生产事实持久化和未来服务端查询基础；DuckDB / Parquet 仍负责可重建分析计算、
SQL 对账、交换和本地研究。两者职责互补，不维护两套独立业务口径。操作方法见
[RDS 数据存储](../data/rds-storage.md)。

## 5. 两级 Agent Insight

### 项目级 Insight Agent

Codex / ChatGPT 是单项目研究者，不是逐行标签 API：

- 由程序生成 Analysis Job；
- 只处理新增、实质变化和待复核项目；
- 读取上游记录、官网、官方 GitHub 和文档；
- 输出标签、项目现状、业务与产品、商业模式、技术实现等固定 Schema 资产；
- 关键事实绑定证据；
- 推断保留置信度；
- 只能写入单任务输出目录；
- 不计算全局指标，不修改正式数据或 taxonomy。

当前由 Owner 通过 Main Session 或控制面显式启动；自动日常循环保持暂停。大型项目研究使用
程序化 Supervisor 维护 Codex CLI Worker 池，程序负责领取、完成即补位、重试、Finalize 和恢复；
Desktop 内置子 Session 只作为小范围、恢复或明确交互执行面的兼容入口。两者共用 Job、Prompt、
Schema、Attempt 和 Finalize 门禁。

### 聚合级 Macro Insight Agent

聚合级 Agent 在 DuckDB / Parquet 完成统计并冻结输入后运行：

- 输入由同一 `analytics_run_id` 裁剪的 Research Metric、Comparison、Trend、
  Insight Candidate、交叉矩阵、代表项目和方法限制；
- 输出业务、商业、社会与技术趋势的宏观解释；
- 每项结论引用指标和必要的代表项目；
- 不扫描原始项目集合，不重新计算或修改统计数字；
- 使用独立 Prompt、Schema、Agent Run 和质量门槛；
- 周、月、季度或专题触发，通过确定性校验后进入发布边界。

当前 Macro Report 2.1 / Prompt 2.8 已实现 Typed Reference、数字解析、证据等级、
方向一致性、因果措辞和自动确定性验证门禁。

## 6. 内容与审核

采用文件与 Git 支持的审核：

- `review-queue/` 保存异常与低置信度项目；
- 通过结果以不可变分析版本进入 `analysis-artifacts/` 并参与 canonical 构建；
- 人工修订追加记录，不覆盖原始 Agent 结果；
- 报告引用指标、项目和数据版本；
- 首阶段不建设管理后台。

## 7. 发布

流水线最终输出不可变 serving bundle：

```text
manifest.json
overview.json
daily.json
projects/index.json
projects/by-id/*.json
taxonomy.json
trends/*.json
landscape/*.json
reports/index.json
reports/*.json
data-health.json
analysis-health.json
methodology.json
search-index.json
```

Vite 生成独立 HTML、CSS 和 JavaScript。后端以 RDS 中的 current Web Release 原子切换
线上引用；发布失败不影响前端构建或上一个公开版本。完整 Serving Bundle 只作为本地预览、
静态部署或短期回滚产物，不按发布版本永久复制到 RDS。

## 8. 自动化与控制面

- Codex / ChatGPT Main Session：统一维护、项目级滚动并行研究和宏观研究；
- ECS cron：仅做上游 Raw / Normalized 增量同步，不执行 LLM；
- GitHub Actions：代码、Schema、测试、构建质量和可选前端部署，不执行生产数据同步；
- 确定性 CLI：同步、校验、聚合、宏观输入冻结、报告引用校验、浏览器数据发布和来源基线推进；
- 定时研究能力保留但当前未启用；明确启动统一维护后，认证上传和必要的 Web Release 是默认且
  可审计的收尾步骤；ECS 部署仍是独立授权的步骤。

## 9. 工程质量

### Python

- Ruff；
- Pyright（后续接入）；
- Pytest；
- Pydantic contract tests；
- DuckDB SQL reconciliation：项目、开发者、分析、声明、证据、矩阵与报告发布门槛。

### Web

- `vue-tsc`；
- Vitest + Vue Test Utils；
- Playwright 与 axe；
- bundle 与 Lighthouse 预算。

### 契约

- Pydantic 生成 JSON Schema；
- CI 检查生成文件没有漂移；
- Agent 输出执行跨文件证据校验；
- serving bundle 通过 Pydantic、校验和、前端类型检查和浏览器路径共同验证。

## 10. 明确不选择

- 不以 DeepSeek 批量逐项目标签作为分析主链路；
- 不让 LLM 计算数量、比例、趋势和排名；
- 不采用 Next.js / Observable Plot 作为当前目标 Web；
- 不采用中文 CSV 作为系统接口；
- 不让前端读取运行目录；
- 不以 Express 作为首阶段生产服务；
- 不让 Web 前端或 Agent 直接访问 MySQL；
- 不同时引入多套数据处理引擎；
- 不在模型升级时自动重跑全部历史项目。
