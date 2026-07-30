# 目标技术栈

> 状态：已接受，并已建立框架<br>
> 决策基线：V1.1 数据聚合、分析与结果呈现设计

## 1. 总体选择

```text
Python deterministic pipeline
    ↓
Codex / ChatGPT scheduled project research
    ↓
Pydantic + JSON Schema quality gates
    ↓
DuckDB + Parquet canonical analytics
    ↓
Versioned serving bundle
    ↓
Vue 3 + TypeScript + Vite + ECharts
```

首阶段不运行长期在线后端。只有账户、订阅、社区纠错或实时查询成为已验证需求后，才增加在线 API 和事务数据库。

## 2. Web 产品

### Vue 3 + TypeScript + Vite

- Vue 3 Composition API；
- TypeScript 严格模式；
- Vite 静态构建；
- Vue Router；
- 页面按 Overview、Discover、Projects、Trends、Landscape、Reports 与 Methodology 组织；
- URL Search Params 保存筛选状态；
- 页面只读取版本化 serving bundle。

Vue Composition API 具有良好的 TypeScript 集成：
[Vue TypeScript with Composition API](https://vuejs.org/guide/typescript/composition-api)。
Vite 生产构建可直接部署为静态站点：
[Vite Static Deploy](https://vite.dev/guide/static-deploy.html)。

### 数据可视化

Apache ECharts 是主要图表层：

- 模块化导入；
- SVG Renderer；
- ARIA 组件；
- 条形、折线、堆叠、矩阵和局部关系；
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

## 3. 数据应用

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

当前数据规模下，版本化、确定性的交叉矩阵、关联规则、相似度和洞察候选仍由经过
契约测试的 Python 领域逻辑生成。发布流程已将 Canonical、Enriched 和 Metrics
规范化为 16 张 DuckDB / Parquet 关系表，并从 SQL 独立对账项目、开发者、分析、
声明、证据、矩阵、趋势窗口和报告数量，不改变现有 Analytics Payload 契约。跨版本预置查询及
更多指标的 SQL 等价迁移将在具有双算回归证据后逐项进行。

## 4. Agent 研究

Codex / ChatGPT 是日常项目研究者，不是逐行标签 API：

- 由程序生成 Analysis Job；
- 只处理新增、实质变化和待复核项目；
- 读取上游记录、官网、官方 GitHub 和文档；
- 输出固定 Schema 的四个文件；
- 关键事实绑定证据；
- 推断保留置信度；
- 只能写入单任务输出目录；
- 不计算全局指标，不修改正式数据或 taxonomy。

本地 Scheduled task 可以在项目目录或隔离 worktree 中运行，但依赖机器开机和桌面应用运行。运行方式见
[每日运行手册](../operations/daily-production-runbook.md)。

旧 DeepSeek `step3_analyze` 正式退出目标主链路。

## 5. 内容与审核

采用文件与 Git 支持的审核：

- `review-queue/` 保存异常与低置信度项目；
- 通过结果以不可变分析版本进入 `analysis-artifacts/` 并参与 canonical 构建；
- 人工修订追加记录，不覆盖原始 Agent 结果；
- 报告引用指标、项目和数据版本；
- 首阶段不建设管理后台。

## 6. 发布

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

Vite 生成静态 HTML、CSS、JavaScript 和数据资源。发布失败不替换当前公开版本。

## 7. 自动化

- Codex / ChatGPT Scheduled task：项目研究；
- GitHub Actions：代码、Schema、测试和构建质量；
- 确定性 CLI：同步、校验、聚合、浏览器数据发布和来源基线推进；
- 生产托管在正式调度与部署环境确定后启用。

## 8. 工程质量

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

## 9. 明确不选择

- 不以 DeepSeek 批量逐项目标签作为分析主链路；
- 不让 LLM 计算数量、比例、趋势和排名；
- 不采用 Next.js / Observable Plot 作为当前目标 Web；
- 不采用中文 CSV 作为系统接口；
- 不让前端读取运行目录；
- 不以 Express 作为首阶段生产服务；
- 不建设 FastAPI / PostgreSQL，除非出现在线写入和事务需求；
- 不同时引入多套数据处理引擎；
- 不在模型升级时自动重跑全部历史项目。
