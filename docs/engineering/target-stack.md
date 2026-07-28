# 目标技术栈

> 状态：推荐方案<br>
> 决策原则：从最新项目定位和长期维护成本出发，旧代码不构成约束。

## 1. 总体选择

CID Insights 采用“离线数据产品 + 静态优先 Web 产品”的新架构：

```text
Python data pipeline
    ↓
DuckDB + Parquet canonical data
    ↓
Versioned JSON / search index / content bundle
    ↓
Next.js static product
    ↓
Any static host or CDN
```

第一阶段不运行长期在线后端，也不让浏览器直接读取内部 CSV。只有用户账户、订阅、社区纠错或实时查询成为已验证需求后，才增加在线 API 和事务数据库。

## 2. Web 产品

### Next.js App Router + TypeScript

选择：

- Next.js App Router；
- React；
- TypeScript 严格模式；
- 静态导出作为首个生产形态；
- 需要交互的项目搜索、筛选和图表使用 Client Components；
- 页面骨架、项目详情、报告和方法内容在构建时生成。

理由：

- 项目是公开知识和数据产品，大部分页面适合预渲染；
- 静态导出可以为每个路由生成 HTML，减少客户端 JavaScript；
- 项目详情和报告需要良好的可发现性、分享预览和首次加载；
- 以后需要在线能力时，可以在同一框架中升级，而不是先部署一个不必要的 API 服务。

官方依据：[Next.js Static Exports](https://nextjs.org/docs/app/guides/static-exports)。

### 视觉系统

- CSS 变量定义颜色、字体、间距、阴影、圆角和状态；
- Tailwind CSS 只作为设计令牌和布局的实现工具，不把页面变成模板化后台；
- 无障碍交互使用成熟的 headless primitives；
- 组件分为产品组件、证据组件和图表组件；
- 不把 shadcn 或其他组件集合当作产品视觉本身。

### 数据可视化

使用 Observable Plot 作为主要图表层，必要时直接使用 D3 的比例尺和数据处理能力。

理由：

- 项目主要需要条形、折线、构成、矩阵和少量关系图；
- 声明式图表适合保持统一的统计语义；
- SVG 输出便于响应式、打印和可访问性；
- Plot 支持设置根图和数据标记的 ARIA 标签与说明。

官方依据：[Observable Plot Accessibility](https://observablehq.com/plot/features/accessibility)。

图表不是指标计算层。所有核心数值由数据流水线生成并通过发布契约传入。

### 搜索

项目规模在首阶段使用构建时生成的轻量倒排索引：

- 名称和原始介绍；
- 摘要；
- 开发者；
- 领域、用户、场景、功能和公开技术；
- 拼音或中文分词策略由功能方案验证。

筛选直接作用于版本化项目摘要数据。只有数据体量或搜索需求证明浏览器索引不足时，才引入独立搜索服务。

## 3. 数据应用

### Python 3.12+

数据获取、解析、身份、变化、分析、质量、统计和发布使用 Python。

### uv + pyproject.toml

- 使用 `pyproject.toml` 管理包元数据、依赖和工具；
- 使用 `uv.lock` 固定跨平台依赖；
- 使用 `uv run` 作为统一命令入口；
- 不再把 `requirements.txt` 作为目标依赖源。

uv 官方文档说明项目依赖由 `pyproject.toml` 管理，并通过 lockfile 提供可复现安装：[uv Projects](https://docs.astral.sh/uv/guides/projects/)。

### Pydantic v2

Pydantic 模型是数据契约的单一代码来源：

- 验证内部实体；
- 生成 JSON Schema；
- 验证发布数据；
- 由 JSON Schema 生成 TypeScript 类型；
- LLM 结构化输出也使用相同或专用的 schema。

Pydantic 可以从模型生成 JSON Schema Draft 2020-12：[Pydantic JSON Schema](https://docs.pydantic.dev/latest/concepts/json_schema/)。

### DuckDB + Parquet

选择：

- DuckDB 作为本地和 CI 中的分析执行引擎；
- Parquet 作为规范化和派生表的持久化交换格式；
- DuckDB 数据库文件作为可重建的运行产物，而不是唯一事实来源；
- JSON、JSONL 和搜索索引只属于发布层。

理由：

- 数据规模适合嵌入式分析，不需要维护数据库服务器；
- SQL 便于审查统计口径和对账；
- Parquet 列式、压缩、可版本化并可被多种工具读取；
- DuckDB 能高效直接读写 Parquet，并支持过滤和投影下推。

官方依据：[DuckDB Parquet Overview](https://duckdb.org/docs/stable/data/parquet/overview)。

### 数据获取与解析

- HTTP 客户端使用 `httpx`；
- GitHub REST API 提供 revision、文件内容和元数据；
- Markdown 解析使用 CommonMark 兼容解析器和小范围明确规则；
- 正则只处理局部语法，不再以整行巨型正则作为唯一解析方法。

## 4. AI 分析

AI 是可选增强层，不是主链路依赖。

- 使用 OpenAI-compatible provider adapter；
- 业务代码不直接依赖某一模型或供应商；
- 使用结构化输出和 schema 验证；
- 输入哈希、提示词版本、模型版本、标签版本共同构成缓存键；
- 失败项目进入重试或审核，不阻断确定性数据更新；
- 技术事实优先从明确来源提取，模型推测单独存储；
- 所有推断保留置信度、证据和审核状态。

## 5. 内容与人工编辑

采用 Git-backed curation：

- `curation/overrides/` 保存身份合并、标签修正和接受例外；
- `content/reports/` 保存人工审核的报告 Markdown；
- 机器生成草稿放在运行产物中，审核后才进入版本控制；
- 人工修订追加记录，不覆盖原始模型结果；
- 内容构建引用批次、指标和项目 ID。

首阶段不建设管理后台。只有文件审核流程成为实际瓶颈时，才建设后台。

## 6. 发布

### 发布数据

流水线输出一个不可变版本目录：

```text
manifest.json
projects/index.json
projects/chunks/*.json
projects/by-id/*.json
taxonomy.json
overview.json
trends/*.json
reports/index.json
reports/*.json
updates.json
methodology.json
search-index.json
```

前端构建只消费经过验证的发布目录。

### 静态发布

- Next.js 生成静态站点；
- 数据和页面一起形成不可变构建产物；
- 可以部署到任何静态主机或 CDN；
- 当前版本切换由部署版本完成；
- 回滚等价于重新指向上一成功部署。

### 自动化

GitHub Actions 负责：

- Pull Request 质量检查；
- 定时检查上游变化；
- 构建数据候选产物；
- 保存测试、质量和预览产物；
- 通过发布门槛后构建 Web；
- 执行部署或创建需要审核的更新。

GitHub Actions 支持时区感知的定时工作流和工作流产物：[Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onschedule)、[Workflow artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts)。

## 7. 工程质量

### Python

- Ruff：格式与 lint；
- Pyright：静态类型检查；
- Pytest：单元、契约和集成测试；
- Hypothesis：适合 URL、日期和解析边界的属性测试。

### Web

- ESLint；
- Prettier；
- Vitest；
- Testing Library；
- Playwright；
- axe 无障碍检查；
- bundle 和 Lighthouse 预算。

### 契约

- Pydantic 生成 JSON Schema；
- JSON Schema 生成 TypeScript 类型；
- CI 对发布样本执行前后端契约测试；
- 不手工维护两套同名类型。

## 8. 明确不选择

### 不采用 Vue 3/Vite 作为目标 Web

现有 Vue 原型可以作为视觉和交互参考，但不构成技术约束。目标 Web 重新使用 Next.js 构建。

### 不采用中文 CSV 作为系统接口

CSV 可以作为导出格式，但不作为规范数据、历史状态或前端契约。

### 不以批次目录符号链接作为发布机制

批次是处理记录，发布是经过验证的不可变产物和部署版本。

### 首阶段不建设 FastAPI 或 PostgreSQL

当前核心是周期性公共数据产品，没有实时写入、账户或复杂在线查询需求。提前增加在线服务会扩大成本和故障面。

### 不同时采用多套 DataFrame/查询引擎

DuckDB 负责主要分析和统计，Python 负责领域逻辑。除非后续基准证明必要，不同时引入 Pandas、Polars 和 Spark 形成重复抽象。

## 9. 升级触发条件

只有出现明确需求时才增加：

- 在线 API：用户账户、订阅、纠错写入或实时查询；
- PostgreSQL：需要并发事务和在线状态；
- 搜索服务：浏览器索引体积或相关性不能满足需求；
- 管理后台：Git 审核流程成为持续瓶颈；
- 队列系统：单批次任务并发和重试无法由 Actions 处理。
