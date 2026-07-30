# 系统架构

> 状态：已接受的目标架构<br>
> 技术选型见[目标技术栈](target-stack.md)。遗留实现不构成兼容约束。

## 1. 架构目标

系统需要同时满足：

- 可追溯：结果能回到原始项目和源版本；
- 可复现：给定版本和配置可以重建结果；
- 可增量：只处理新增、修改和需要重算的项目；
- 可审核：质量问题、推断和人工修订有记录；
- 可持久：原始、规范、Insight 和编译结果进入受管数据库并可独立恢复；
- 可发布：前端读取稳定、版本化的数据契约；
- 可演进：标签、模型和统计规则可以独立版本化；
- 可降级：LLM 或可选来源不可用时，确定性流程仍可运行。

## 2. 目标分层

```text
┌─────────────────────────────────────────────┐
│ Presentation                               │
│ Web pages · Search · Filters · Reports     │
└──────────────────────┬──────────────────────┘
                       │ versioned public contract
┌──────────────────────▼──────────────────────┐
│ Publication                                │
│ Manifest · API/static bundle · Atomic swap │
└──────────────────────┬──────────────────────┘
                       │ approved data and content
┌──────────────────────▼──────────────────────┐
│ Macro Insight Research                     │
│ Frozen metrics · Macro report · References │
└──────────────────────┬──────────────────────┘
                       │ validated macro interpretation
┌──────────────────────▼──────────────────────┐
│ Content & Metrics                          │
│ Aggregates · Trends · Candidates · Inputs  │
└──────────────────────┬──────────────────────┘
                       │ compiled datasets
┌──────────────────────▼──────────────────────┐
│ Production Persistence                     │
│ RDS PostgreSQL · Versions · Run audit      │
└──────────────────────┬──────────────────────┘
                       │ validated projects and insights
┌──────────────────────▼──────────────────────┐
│ Quality & Review                           │
│ Validation · Reconciliation · Review queue │
└──────────────────────┬──────────────────────┘
                       │ facts and inferred insights
┌──────────────────────▼──────────────────────┐
│ Project Insight Research                   │
│ Job · Public evidence · Analysis Artifact  │
└──────────────────────┬──────────────────────┘
                       │ normalized changes
┌──────────────────────▼──────────────────────┐
│ Identity & Change Detection                │
│ Stable IDs · Dedupe · Diff · History       │
└──────────────────────┬──────────────────────┘
                       │ normalized records
┌──────────────────────▼──────────────────────┐
│ Ingestion & Parsing                        │
│ Fetch · Snapshot · Parse · Normalize       │
└──────────────────────┬──────────────────────┘
                       │ public upstream sources
┌──────────────────────▼──────────────────────┐
│ 1c7/chinese-independent-developer          │
└─────────────────────────────────────────────┘
```

## 3. 模块职责

### Ingestion

- 获取必需源文件；
- 记录仓库 revision、文件 SHA、抓取时间和状态；
- 保存不可变原始快照；
- 不在获取阶段修改内容。

### Parsing

- 将 Markdown 转换为来源记录、开发者和项目观察；
- 输出解析问题而不是静默丢弃；
- 解析规则具有版本和回归样本。

### Identity

- 为项目和开发者生成稳定标识；
- 处理 URL 规范化、别名和迁移；
- 去重决策可解释、可撤销。
- 每次准备运行输出 `quality/identity/review.json`；
- active merge 只改变 canonical 分组，不删除原始来源记录；
- `keep_separate` 记录已复核的共享仓库误报；
- 同一规范 URL 对应不同产品时，以版本化 `SourceIdentityDecision` 在来源记录层拆分身份，
  而不是在解析器中硬编码域名例外；
- 身份报告同时保存冲突记录、裁决状态和解析后的项目集合指纹；
- 链接健康快照必须携带由正式项目 ID 与全部规范 URL 计算的身份指纹；来源 revision、
  身份指纹或统计分母不一致时不得作为发布基线复用。

### Change detection

- 对比当前和前一有效批次；
- 识别新增、修改、移除、移动、状态和链接变化；
- “来源中移除”和“项目关闭”是不同事件。

### Project insight research

- 程序先生成 Analysis Job，Agent 不扫描全库；
- Codex / ChatGPT 只处理新增、实质变化和待复核项目；
- 读取上游记录、官网、官方 GitHub、文档等公开证据；
- 输出固定 Schema 的项目分析、业务与商业模式、技术实现、可读简报、证据和运行记录；
- 全局幂等键至少包括输入哈希、Prompt、Schema 和标签版本；
- Agent 只能写入任务输出目录。

### Quality

- 验证结构、枚举、唯一性、完整性和新鲜度；
- 对账项目、指标和发布文件；
- 输出阻断、警告和人工复核队列；
- 质量门槛控制发布。

### Metrics

- 从审核允许的数据计算；
- 统一时间、样本、分母、过滤和标签版本；
- 不从展示层重复计算核心指标。

### Content

- 发现、统计和代表项目形成明确引用关系；
- 将指标、候选洞察、代表项目、方法和限制冻结为 Macro Insight Job；
- 报告内容有草稿、审核、发布状态；
- 编辑解释不能覆盖计算结果。

### Macro insight research

- 只读取冻结的 Metric Snapshot、Insight Candidate、交叉矩阵和已审核项目分析；
- 从业务、商业、社会与技术视角解释整体结构和变化；
- 每项结论绑定指标、候选洞察和必要的代表项目；
- 不重新计算或修改统计数字，不把相关性写成因果；
- 输出独立的宏观分析、可读报告、引用映射和 Agent Run；
- 程序校验数字、时间窗口和引用后，公开报告再进入人工复核。

### Production persistence

- 由确定性程序把已校验的原始、规范、Insight 和编译数据同步到 RDS PostgreSQL；
- 使用五个命名 Schema 隔离数据层和运维审计；
- 以稳定 ID、内容哈希、数据版本和唯一约束实现幂等；
- 迁移和同步均记录版本、状态、输入、输出和错误；
- 单次同步事务失败时不产生部分生产版本；
- Agent 和浏览器均不直接写入或查询生产表。

### Publication

- 生成前端稳定契约；
- 输出版本清单和校验和；
- 完整构建后原子切换当前版本；
- 当前包携带紧凑版本历史，完整旧包由 Git 历史承担恢复，不在线性累积于部署目录。

### Presentation

- 不读取内部批次目录和处理临时文件；
- 只消费发布契约；
- 统一处理加载、错误、部分可用、过期和空状态；
- 重要结果显示来源和限制。

## 4. 批次状态机

建议状态：

```text
created
  → fetching
  → parsed
  → diffed
  → prepared
  → researching
  → validated
  → review_pending (optional)
  → aggregated
  → content_ready
  → published

任一步骤可进入 partial / failed
```

状态变化必须记录开始、结束、输入、输出和错误摘要。只有通过发布门槛的批次可以成为公开“当前版本”。

## 5. 数据存储边界

### 原始层

不可变源文件和来源元数据。本地保存压缩源快照和 manifest，生产同步到
`cid_raw.source_snapshots` 与 `cid_raw.source_files`，文件内容、字节数和 SHA-256
共同形成审计边界。

### 规范与分析层

开发者、项目、观察、变化、Agent 分析、断言和证据。以 JSON 作为 Agent 边界，每个
数据版本生成 Canonical / Enriched Parquet 和可查询 DuckDB catalog。

通过质量审查后，规范实体进入 `cid_core`，LLM 分析、模型版本、证据和来源快照进入
`cid_insight`。新项目分析使用 Project Analysis 2.1，显式分离业务/产品、商业模式和
技术实现视角；2.0 保持历史只读兼容。本地不可变文件仍作为 Agent 交接、审核、重建和
Git 审计资产。

### 派生层

指标、趋势、候选洞察、宏观分析输入和质量结果。当前由版本化 Python 领域逻辑生成 Metrics
Parquet，并由 DuckDB SQL 独立对账关键数量；具备等价回归证据后再逐项迁移计算，
不同时维护两套未经验证的口径。通过校验的发布文档、指标和 Insight Candidate 同步到
`cid_analytics`，为未来 API 和产品查询提供稳定生产数据。聚合级 Macro Insight 的
Job、报告、指标引用和 Agent Run 同样归入 `cid_analytics`，与单项目 `cid_insight`
资产分开。

### 发布层

Vue/Vite 构建使用的稳定、紧凑、版本化 JSON、项目分片、报告和搜索索引。

发布层是唯一允许进入公开 Web 的数据投影。禁止前端或公开摘要仓库绕过发布层读取内部
CSV、Analysis Artifact、Evidence 或运行记录。

RDS 是生产持久化系统，不取代文件契约、DuckDB 分析快照或 Serving 发布协议。文件负责
可审计生产与恢复，DuckDB / Parquet 负责确定性分析和对账，RDS 负责受管持久化与未来
服务端读取，Serving 负责浏览器消费。

## 6. 关键架构规则

### 确定性主链路

获取、解析、身份、变化和基础统计不能依赖 LLM 才能完成。

项目级 Agent 负责理解单个项目，Python 负责所有全局计算，聚合级 Agent 只解释冻结的
统计事实。任何宏观报告中的数值都必须能回到 Metric Snapshot。

### 幂等

相同源版本、规则和配置重复运行应得到语义相同的结果。

### 不可变历史

已完成批次和源快照不原地修改；修复通过新批次和版本完成。

### 增量优先

无变化项目不重复执行高成本分析。规则或标签版本变化时可以明确触发重算。

### 原子发布

发布失败不影响当前公开版本；不允许页面读取混合版本。

维护批次允许对已通过校验的项目做检查点式发布：正式分析和派生结果原子更新，未完成
任务与批次状态保持不变，来源基线不推进。这样单个历史项目不会因同批次其他研究尚未完成
而长期滞留，同时完整日常来源发布的基线语义保持严格。

### 安全配置

令牌只从环境或密钥系统读取，不写入日志、批次和前端资源。

RDS 使用私网地址、IP 白名单和 TLS；数据库 DSN、密码和 CA 路径不得写入仓库、Agent
产物或浏览器资源。

## 7. 可观测性

每次运行至少记录：

- 批次和源版本；
- 各步骤耗时和状态；
- 记录输入、输出、跳过和失败数；
- LLM 调用、缓存命中和 token 使用；
- 质量问题分布；
- 发布版本和校验结果。

## 8. 前端架构原则

- 使用 Vue 3 Composition API + TypeScript + Vite；
- 默认生成静态页面和静态发布；
- 路由按用户任务组织；
- 数据获取与视图组件分离；
- 图表组件接收明确数据和口径，不自行猜测；
- URL 保存筛选状态；
- 来源、证据、质量状态使用共享组件；
- 核心页面支持服务端或静态预生成的可发现元数据；
- 设计令牌统一颜色、字体、间距、圆角、图表和状态。

## 9. 部署策略

首阶段只建设一条主路径：

1. 数据流水线生成不可变发布目录；
2. Vue/Vite 在构建时读取该目录；
3. 输出静态 HTML、CSS、JavaScript 和数据资源；
4. 发布到 Project Owner 个人博客子域名；
5. 以部署版本完成原子切换和回滚。

静态主机/CDN 或 ECS 是子域名的技术承载方式，不改变私有生产边界。公开成果仓库通过
`public/chinese-independent-developer-insights` 子模块接入，只保存定位、摘要、产品截图和
网站入口，不是生产数据库或 Web 构建源。不同时维护语义重复的 Express API 或 FastAPI；
未来增加在线 API 时，API 也必须消费同一规范模型和发布契约，并保留在私有仓库。

## 10. 已确定和待细化

已确定：

- Python 3.12+、uv、Pydantic；
- DuckDB + Parquet；
- Alibaba Cloud RDS for PostgreSQL 17、Psycopg 3；
- Vue 3 + TypeScript + Vite + Apache ECharts；
- 静态优先发布；
- 私有 Git-backed 人工审核；
- GitHub Actions 自动化；
- 私有生产仓库、公开摘要仓库与公开 Web 分离；
- 公开成果仓库以 Git submodule 保持独立历史和权限；
- 遗留原型不作为兼容目标。

实施方案仍需细化：

- 发布文件分片大小和搜索索引实现；
- 首次历史回填范围；
- Agent 研究评估集、定时任务配置和 Prompt 版本；
- Macro Insight 的周期自动触发、人工批准和 Web 发布投影；
- 个人博客子域名、静态托管平台和凭据配置；
- Web 公开字段与私有字段；
- 公开成果摘要的受控更新方式；
- 每项质量规则的真实基线阈值。
