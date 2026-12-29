# 系统架构

> 状态：已实现并验证的当前架构<br>
> 技术选型见[目标技术栈](target-stack.md)。遗留实现不构成兼容约束。

## 1. 架构目标

系统需要同时满足：

- 可追溯：当前结果能回到当前真实来源、Evidence 与生成契约；
- 可重建：当前对象过期时可以从当前真实来源和最新契约重新生成；
- 可增量：只处理新增、修改和需要重算的项目；
- 可审核：质量问题、推断和人工修订有记录；
- 可持久：当前原始、规范、Insight 和必要投影进入受管存储并可独立恢复；
- 可发布：前端读取稳定、有 Schema 标识的当前数据契约；
- 可演进：标签、模型和统计规则可以独立版本化；
- 可降级：LLM 或可选来源不可用时，确定性流程仍可运行。

### 核心分析原则

系统以业务与技术双视角作为项目 Insight 的跨层架构约束：从技术视角识别项目使用的语言、
依赖环境、框架与工具等技术栈，并判断其解决的技术问题、所属技术范畴及实现层级；从业务
视角分析项目在现实世界中所属的领域、解决的具体问题、应用场景、需求来源及其对应的人类
需要。

该原则必须贯穿 Analysis Job、版本化 Prompt、Project Analysis Schema、受控 Taxonomy、
Evidence、Bundle 校验、质量策略、DuckDB 聚合、API 契约和 Web 呈现。自由文本负责保留语境
与解释，受控分类负责跨项目比较和确定性统计；公开事实、研究推断与未知信息必须显式分离。

### 确定性与不确定性分工

LLM Agent 位于自然语言资料、程序契约与确定性数据之间，负责无法可靠写成规则的研究、判断和
表达。程序负责所有可枚举、可重复、可验证的工作，包括来源处理、任务生成、10/15/20 槽并发、完成即
补位、Attempt、重试、去重、状态机、指标计算、引用解析、编译与持久化。宏观和趋势的第一阶段
必须由 Python / DuckDB 计算并冻结，Agent 只能解释研究包，不重新计算数字。

Main Agent 的默认角色是建设和监督生产系统：编写/迭代程序与 Prompt，启动程序化 Campaign，
查看心跳、检查点和异常，在 Pilot 与抽样边界阅读真实自然语言结果，并把语义判断通过控制面留痕。
Main Agent 不逐项目领取、唤醒 Worker 或触发下一项。程序也不判断文本是否真实、具体、有洞察或
审美自然；这些语义结论只能来自 Agent 阅读。大型分析任务均应先问“哪些部分可以确定性程序化”，
只有剩余的不可确定语义工作才交给 LLM。

控制面用 `data/owner/task-progress.json` 维护跨任务类型的持久进度注册表。每个标记由任务类型、范围、
参数、状态、恢复次数和类型化 checkpoint 组成，采用同目录唯一临时文件替换与跨进程锁原子更新；
Windows 目标文件被读取器或安全软件短暂占用时，控制面对 WinError 5/32 有界退避重试，既不丢失
原子性，也不让一次瞬时占用终止长期监督任务。所有 Phase
启动前读取对应标记；精确 Run 重启复用已有 Run/Campaign，新的内容刷新 Campaign 则从 Source、
current Analysis 与全局剩余 Project ID 集合重算并校验游标。计数只用于展示，真正的恢复依据是范围
指纹、已完成/剩余对象集合和权威资产，避免 Session 重启或 Run ID 改变后从零开始。

程序管理的 Codex 子进程在各自 Run 目录写入 `codex-process.json`，记录 PID、Owner PID、Campaign、
Run 与命令行身份片段。Windows 上每棵 Worker 进程树同时加入带 `KILL_ON_JOB_CLOSE` 的 Job Object，
Supervisor 异常退出时由操作系统终止子树；任何控制面后续启动还会扫描登记文件，仅在 Owner 已消失
且当前 PID 命令行仍匹配原 Run 时补充清理。这样既避免弃用 Worker 持续占用资源，也不因 PID 复用
误杀无关进程。

架构、方案、程序类型和字段名称使用稳定的领域语义，始终对齐当前有效实现，不用试跑轮次或内部
迭代序号充当设计版本。Campaign 与 Run 的精确 ID 只负责定位一次执行；Prompt、Schema、Taxonomy、
模型、策略与生成器保留显式版本，用于判断当前结果是否由最新契约生成，而不是要求保存旧结果。

### 当前权威数据与最小存储

系统不把“版本化”解释为“永久累积每一版正文”。每个语义对象只有一份当前权威数据：当前上游
Source、每项目当前 Insight、当前确定性 Analytics、每个报告范围的当前 Macro/Trend Insight，以及
当前 Serving / Web 投影。不同项目、不同报告类型、专题或有效观察窗口是不同对象，不是历史版本。

生成新结果时允许在隔离工作区短暂保存候选及其冻结输入；候选必须先完成确定性校验和必要的 Agent
语义审计，再原子替换 current。切换成功后，程序回收旧正文、重复快照、派生副本和已完成工作区，
只留下当前对象及轻量运行证明。Pilot 在人工语义审计完成前仍是活动候选，不能替换或删除现行结果。

运行证明只记录内容哈希、输入指纹、Schema / Prompt / Taxonomy / 模型 / 质量策略 / 生成器版本、
时间、状态和错误摘要。稳定 ID、Run ID、`analysis_id`、`data_version`、`report_id` 与 SHA-256 用于
关系、完整性、幂等和执行定位，不构成本地保留多代完整资产的理由。任何清理都必须先证明被删除
内容已有唯一的当前权威副本，且当前结果仍保留来源、Evidence、结论和复算所需信息。

## 2. 两层框架

系统只设置两个顶层业务域。原有技术步骤保留为域内模块，不再各自充当架构顶层。

```text
┌─────────────────────────────────────────────────────────────────────┐
│ 第一层：数据生产与分析（analysis）                                  │
│ Source → Normalize → Project Agent Pool → Finalize                 │
│        → Python / DuckDB Analytics → Macro Agent → Compile         │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ versioned contracts
                               │ Schema · Submission · Projection
                               │ Manifest · Authenticated API
┌──────────────────────────────▼──────────────────────────────────────┐
│ 第二层：Web 产品（product）                                         │
│ MySQL → FastAPI → current Web Release → Vue Web                   │
│       → Build · Deploy · Observe · Rollback                        │
└─────────────────────────────────────────────────────────────────────┘
```

层间契约是连接面，不是第三个业务层。第一层对“洞察是否正确、完整、可复算”负责；第二层对“成果是否
安全持久、稳定可读、可部署和可运维”负责。RDS 是 Web 产品的持久化组成，不再作为分析流水线的
中间技术层。

| 规则 | 数据生产与分析 | Web 产品 |
| --- | --- | --- |
| 主要输入 | 公开来源、Evidence、Prompt、Taxonomy | 已验证 Submission 与 Browser Projection |
| 主要输出 | current Insight、Analytics、validated Report、发布投影 | MySQL current 状态、公开 API、Web 页面、应用 Release |
| 允许的不确定工作 | 项目研究、证据边界、宏观自然语言解释 | 无；在线请求不执行 LLM |
| 禁止事项 | 直连生产 MySQL、承载在线服务、从前端反推指标 | 扫描运行目录、重算统计、修改 Agent 结论 |
| 权威入口 | `pipeline/`、分析 Prompt、Analysis 控制步骤 | `apps/`、`deploy/`、Product 控制步骤 |

`packages/contracts/schema` 与 `scripts/` 横跨两层，但分别只承担契约和控制路由；不得在其中复制
分析算法、数据库事务或页面业务。完整决定见 [ADR 0013](../adr/0013-two-layer-project-framework.md)。

## 3. 模块职责

### 第一层：数据生产与分析

#### Ingestion

- 获取必需源文件；
- 记录仓库 revision、文件 SHA、抓取时间和状态；
- 在候选目录保存完整原始 Source，校验成功后原子替换 current；
- 不在获取阶段修改内容。

#### Parsing

- 将 Markdown 转换为来源记录、开发者和项目观察；
- 输出解析问题而不是静默丢弃；
- 解析规则具有版本和回归样本。

#### Identity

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

#### Change detection

- 在一次更新事务内对比 current 与新候选，生成处理队列后由候选替换 current；不为后续比较永久
  保存前一批完整正文；
- 识别新增、修改、移除、移动、状态和链接变化；
- “来源中移除”和“项目关闭”是不同事件。

#### Project insight research

- 程序先生成 Analysis Job，Agent 不扫描全库；
- Codex / ChatGPT 只处理新增、实质变化和待复核项目；大型批量入口由后台程序创建互斥单项目
  Run、维护 Worker 进程并在完成后立即补位。Desktop 稳定 Worker Pool 仅用于小范围交互任务、
  既有 Session 恢复或明确指定 Desktop 执行面；
- Worker 在单项目契约内保持判断自主性；无法决定时上交证据、选项和风险，由主协调 Agent
  在既有权限与质量门禁内决定并留痕，避免把可处理的不确定性升级为 Owner 阻塞；
- 读取上游记录、官网、官方 GitHub、文档等公开证据；
- 输出固定 Schema 的项目分析、业务与商业模式、技术实现、可读简报、证据和运行记录；
- `editorial.one_sentence`、`short_summary`、Brief 和所有分析性字段必须保留项目特有信息：明确
  具体用户任务或场景、具体能力或工作流、具体问题或结果。摘要不得比上游已知简介更空泛，
  也不得用可套用于无关项目的通用句填充未知字段；`one_sentence` 还应依据项目的辨识度事实自然
  选择切入点和语序，不在项目间机械复用固定句法；
- 用户可读自由文本不得复制 Taxonomy ID、snake_case 枚举、字段名或内部状态；`one_sentence`
  不以“面向”作为默认用户框架。受控分类与自然语言结论在契约上分离；
- 全量内容质量升级使用独立 `content_quality_refresh` Job：程序绑定当前合格、来源对齐的 Analysis
  作为只读 prior input。失败、被取代或未通过 Pilot 语义审计的候选不能成为 prior；已通过门禁并
  成为 current 的刷新结果可作为下一次基线。Worker 复用可靠证据和结构，只重写需要修复的自然
  语言字段，但仍输出完整候选 Project Analysis 和 Agent 语义自检记录；Analysis Job 1.8 同时固定 Run 唯一的
  `required_analysis_id` 和 prior 语义字段锚点。Worker 不按日期自行生成版本 ID，并须逐项记录锚点的
  新字段位置或有证据的移除原因；
- `analysis-execution.json` 由 Finalize 根据验证后的 Bundle 确定性生成，不是 Agent 输出。若 Worker
  误写同名文件，程序保留为非权威审计副本并从正式 Bundle 排除，避免其覆盖运行事实或制造重复
  `result_files`；
- 内容刷新 Campaign 启动时一次冻结 Project ID 与稳定 baseline 目录映射，并启动 10、15 或 20 槽后台 Codex
  Worker 监督程序。每个项目在独立临时上下文中执行同一版本 Prompt；完成后的原子补位只读取该
  项目的正式目录，不重复扫描全部 Analysis。监督程序等待任意一个进程完成，串行 Finalize 后立即
  向空闲槽提交下一项，没有批次屏障；Campaign 冻结执行代码、Schema、Taxonomy、质量配置和
  Prompt 的组合 SHA-256，每次补位前复核，变化时优雅停止；单项失败 Run 被隔离并保留审计现场，
  程序释放预约、加入有界项目重试队列并立即补位，只有重试耗尽才汇总为 attention；Main Session
  只监督低频心跳、系统性异常和语义检查点；
- 程序化单项目 Worker 忽略桌面用户配置与用户/项目 execpolicy rules，并禁用 Apps、插件/MCP、
  多 Agent、Goals、Hooks、多媒体和工作区依赖等无关宿主；保留 GPT-6.3 Astra 的 `code_mode_only`
  必需 code-mode host，以提供内置文件/Shell
  与 live Web Search。Windows Worker 默认使用 `unelevated`，也可在验证隔离后指定
  `CID_INSIGHTS_WINDOWS_SANDBOX=mxc`。两种模式都使用 workspace-write，允许读取共享仓库，
  写权限仍限于当前单项目工作区。监督器的
  确定性 Pipeline 子命令直接复用当前 Python，避免每项校验和晋级再派生 `uv run` 进程及共享缓存竞争；
- 专用进度文档始终投影当前存活的内容刷新 Campaign。历史 Pilot 的补充审计只更新其样本记录，
  不得覆盖全局游标中的当前 Campaign；
- 执行契约变化后的旧 Campaign 不允许热恢复。监督进程终止后，控制面用可审计的 supersession
  标记释放其未完成预约，同时保留全部 Run、Attempt、日志和输出，再以新契约创建新 Pilot；
- 刷新前后语义覆盖由 Agent 逐项核对：prior 中仍准确且受 Evidence 支持的具体概念、机制、边界
  和 Claim 类型必须保留；程序只保存该声明，不能自行证明语义等价；
- 业务视角显式保存现实问题、需求来源和人类需要分类；技术视角显式保存技术栈事实/推断、
  技术问题、技术范畴和技术层级分类，不能只依赖自由文本或技术名词列表；
- 全局幂等键至少包括输入哈希、Prompt、Schema 和标签版本；
- Agent 只能写入任务输出目录。

#### Quality

- 验证结构、枚举、唯一性、完整性和新鲜度；
- 对账项目、指标和发布文件；
- 输出阻断、警告和人工复核队列；
- 质量门槛控制发布。
- 结构合法不等于语义有效。版本化 Prompt 和 Agent 语义自检负责阻止零信息模板句、机械句法、
  丢失上游已知信息的摘要，以及没有具体对象、任务、能力、问题或结论的文本。确定性质量层只
  校验格式、证据引用、受控标签和可复算关系；它可以阻断用户文本中出现精确 snake_case Taxonomy
  ID 这类契约违规，但不能用关键词、字面相似度或短语包含关系判断语义具体性、等价性、自然度或
  审美。
- 单项目 Worker 使用稳定 `project_id` 分配的编辑角度打散 `one_sentence` 的语料库级结构收敛；
  该映射属于 Prompt 约束，不属于程序语义评分。程序在 Pilot 结束及每 300 项按稳定哈希冻结 8 个
  跨 Worker 样本，Main Session 与后台刷新并行抽读，检查是否从旧模板收敛为另一套统一骨架。
  只有系统性缺陷才优雅停止 Campaign；孤立缺陷只隔离对应项目。
- 程序化内容刷新把 Codex `workspace-write` 根限制到当前单项目 Run；Worker 仍只写 Job `output/`，
  共享仓库只读。Campaign 同时冻结
  执行契约逐文件哈希清单和聚合指纹，漂移时写出具体文件差异再优雅停止，避免 Worker 的共享文件
  写入或无法定位的聚合哈希变化污染同一 Campaign。

#### Metrics

- 从审核允许的数据计算；
- 统一时间、样本、分母、过滤和标签版本；
- 不从展示层重复计算核心指标。

#### Research analytics and content

- 由 Research Analytics 2.0 生成版本化指标定义、完整周期总体、滚动窗口、观察、比较、趋势、
  矩阵、候选和 Chart Dataset / Spec；
- Wilson / Newcombe 区间、BH FDR、来源调整 GEE、Theil–Sen 与开发者归一化敏感性均由程序计算；
- 时间序列稀疏持久化，但分母、覆盖、零项目周期、滚动窗口和正式模型在稀疏化前计算，统计语义
  不随存储优化变化；
- 发现、统计和代表项目形成明确引用关系；
- 将任务所需指标、候选、代表项目、方法和限制裁剪为有界 `research-pack.json`；
- 报告内容有生成、确定性验证和发布状态；
- 编辑解释不能覆盖计算结果。

#### Macro insight research

- 只读取 `MacroPrepare` 从同一 Analytics Run 冻结的有界研究包；
- 从业务、商业、社会与技术视角解释整体结构和变化；
- 每项结论声明类型、视角、证据等级、替代解释与限制，并通过 Typed Reference 绑定统计字段；
- 每项结论同时明确具体维度或群体、观察/变化内容、时间或比较窗口和解释含义；只有“发生变化”、
  “值得关注”或“可能带来影响”的通用句不构成结论。没有被研究包支持的具体信息时不生成该 Claim；
- 不重新计算或修改统计数字，不把相关性写成因果；
- Agent 输出结构化宏观分析、引用映射和 Agent Run；最终数字与 Markdown 由程序解析和编译；
- 程序校验引用、数字、时间窗口、证据等级与受限措辞后，公开报告再进入人工复核。

### 层间交付契约

分析层通过版本化 Schema、Submission Contract、Browser Projection 和 Web Release Manifest
交付成果。交付前必须完成来源、模型、Evidence、统计和报告校验；产品层只能接受契约资产，不能
读取分析运行目录。认证 API 是唯一生产写入通道，网络重试与幂等不改变分析资产内容。

### 第二层：Web 产品

#### Production persistence

- 由确定性上传客户端把已校验的原始、规范、Insight 和编译数据提交给后端 API；
- 后端在单个数据库事务内写入 RDS MySQL，并返回可审计回执；
- 使用一个 Database 和 `raw_*`、`core_*`、`insight_*`、`analytics_*`、`report_*`、
  `web_*`、`ops_*` 表前缀表达逻辑边界；
- 以稳定 ID、内容哈希、数据版本和唯一约束实现幂等；
- Raw、Project 和 Project Insight 只在真实变化时新增，统计与报告按周期保存；
- Migration 和 API Submission 均记录版本、状态、输入、输出和错误；
- 单次资源提交事务失败时不产生部分资源版本；
- Agent 和浏览器均不直接写入或查询生产表。

#### Web API

- 公开 GET 接口只读取当前 Web Release 引用的项目、统计和报告；
- 受认证 POST 接口分别接收原始变化、规范变化、Project Insight、Analytics、Report，以及
  Web Release 的内容寻址上传计划、有界文档批次和轻量提交记录；
- 每次提交携带 `Idempotency-Key`，数据库记录内容哈希、资源 ID 和提交回执；
- 不执行 LLM，不重新计算本地统计，不接受缺少 GPT-5.6 模型来源的 Insight；
- 原始、规范、Project Insight、Analytics、Report 和 Web Release 按依赖顺序提交。

部署边界：Linux ECS 以 Docker Compose 隔离运行 FastAPI 与 Nginx/Vue Web，并通过一次性
Migration 容器访问阿里云 RDS MySQL；Windows 工作站运行确定性编译与
LLM Insight。后台程序维护的隔离 Codex Worker 是大型 Campaign 的默认并行入口；ChatGPT/Codex
Desktop 内置独立子 Session 是小范围交互与恢复入口。两者共用工程 Prompt、Job、Schema 与校验器，产物
通过认证 API 上传。服务器不执行 LLM，Windows Agent 不持有数据库凭据。

模型按任务角色固定：单项目 Insight 使用 `gpt-6.3-astra` / `medium` / Standard；周报、
月报、趋势和其他宏观 Insight 使用 `gpt-6.3-astra` / `medium` / Standard。Standard 表示 Fast
关闭；Job 记录期望策略，Agent Run 记录实际策略，Finalize 和 API 提交均校验二者一致。

实现内部保持单向依赖：

```text
app.py ───────────────→ dependencies.py ─────→ store.py
   │                            │
   └──────────────→ contracts.py

client.py ────────────→ submission_artifacts.py ─────→ contracts.py
   │
   └──────────────→ HTTPS API
```

- `app.py` 只装配路由、异常和中间件；
- `dependencies.py` 只解析 API Store 与写入认证；
- `submission_artifacts.py` 只从本地已校验 current 文件构造提交契约，不发起网络请求；
- `client.py` 只编排抓取、提交和 CLI 输出，不解释业务内容；
- 数据库 Store 是 MySQL 读写边界，不读取本地 Agent 工作目录；
- 公共路径、请求 Schema 和状态码必须由契约测试锁定。

`apps/api` 已实现 MySQL 分层增量提交协议。公开读取先用
`/api/v1/web-releases/current` 通过 ETag 校验最新指针，再使用
`/api/v1/web-releases/{release_id}/documents/{path}` 在一次候选提交内读取内容寻址文档；旧的
current document 路径只保留迁移期兼容读取。写入只接受 Raw、Normalized、Project
Insight、Analytics、Report 与 Web Release；Web Release 先用 Manifest 对账已有 SHA-256 Blob，
只分批暂存缺失正文，再以 Manifest 原子提交，不存在整包 Publication 或数据库直写旁路。

`ApiStore` 是数据库无关端口，`MySqlApiStore` 是当前唯一适配器。这个边界允许未来新增
PostgreSQL Adapter，但当前不维护未使用的 PostgreSQL 实现或兼容别名。

#### 项目库查询

API 1.2 增加的两个公开 GET 接口都以 `/api/v1/web-releases/{release_id}/projects/` 为前缀。
`catalog` 返回项目目录的轻量版，定价选项仅保留枚举，中文高级筛选展开时再按需取完整目录。
`search` 接收 `ProjectQuery`（与 Web 的 `ProjectFilters` 同名，另有 `language`、`sort`、
从 1 开始的 `page`），返回 `ProjectPagePayload`。总数为所有条件的交集，页大小沿用发布目录。
关键词匹配原文和标签，英文版还匹配通过来源指纹检查的英文简介。收录日期缺失排最后，
同日按中文 ICU 名称和项目 ID 排序。CSV 只在点击后按同一查询分批取全量，校验总数与 ID。

API 1.4 扩展同一 `projects/search`。不传新参数时保持默认语义。浏览器的 `q` 对应 API 的
`search`。可选 `match=mention` 只在公开名称和中文一句话简介内分别按字面查找，忽略大小写，
ASCII 字母数字边缘不能紧邻另一个 ASCII 字母数字。命中只表示提及。缓存按完整查询和 Release 隔离。

`left`、`right` 成对使用 `维度:值`，支持 domain、jtbd、user、form、delivery。仅 web 与
desktop 允许同一维度。以替换两维后的查询为母集合，响应附带可选 `groups`，其中 both、left、
right、neither 互斥。可选 `group` 只返回选定一组，`total` 和导出对应该组。列表按页读取。
分组入口移除所选维度的原条件。重新选择同维度的普通筛选时，网页退出分组并保留新条件。
直接向 API 同时传入冲突条件返回 422，避免静默忽略。
跨期 `window=baseline:比较标识` 或 `recent:比较标识` 只接受同版 comparisons 的正式窗口。
以 source-activity 的完整首次收录周期、已审核状态和对应指标取交集，核对分母和项目数后才提供列表。
时间限制只固定该期已分析项目集合，原指标由普通筛选表达，读者可以继续调整。
不使用目录的最后收录日推算窗口。对比页 `/projects/compare?ids=…` 只读最多三份同版公开详情，
两种语言均 noindex，选择只存在当前标签页。引用导出在用户操作后由浏览器生成，不上传图片或查询。
不变更持久化结构、发布投影和分析结果，无需数据库迁移。

API 1.3 在 `/api/v1/web-releases/{release_id}/` 下新增两个只读 GET 接口，复用已校验的
项目目录 ID → 名称映射，不修改分析数据或数据库。版本号和数据版本随响应返回，浏览器与
HTML 渲染器都校验版本。索引切换后未命中的旧版请求返回 409，不借用其他版本的名称。

- `research-pages/{group}/{collection}/{page}` 只投影公开矩阵、图表数据集和可公开研究分页。
  页码自 1 开始。保留原分页的统计字段、证据、分母和行序。将每行非空的 `project_ids`
  替换为原顺序的前 3 个 `example_project_ids`，`example_names` 只含当前页可解析的示例。
  未解析的 ID 不编造名称。原始完整成员仍由中文明细页通过原数据路径按需读取。
- `projects/names?ids=project-…&ids=project-…` 接收 1 至 40 个项目 ID，`names` 仅含存在的
  项目。中文明细每次展开 40 个，图表下钻最多 12 个。请求失败可重试，不回退到全量名称表。
  仅无 API 的静态 Serving 预览保留原始文件兼容路径。

API 启动或发布后在后台从同一版本的公开目录、展示词表和搜索分片预热。每进程只保留一份
完整索引，构建时校验项目数、ID 唯一性与数据版本，再原子切换。复用分类倒排表、四种排序
的序号和最近 16 个查询的命中序号。关键词首次查找仍扫描候选文本，内存随项目数增长。
过期版本未命中缓存返回 409，残缺索引返回 503。生产页面不自动回退到全量下载。
静态预览继续使用原分片。无需修改数据库或重发分析数据，发布时先确保新版 API 可用。

#### Web release

- 引用当前 Source Revision、Project Dataset、Analytics Run 和已发布报告；
- 完整 Analytics 进入 RDS Analytics 层；Web Release 只包含页面可用的 Browser Projection；
- Release 文档正文按 SHA-256 校验和去重；新 Release 成为 current 后回收旧 Release—文档映射及
  不再被 current 引用的正文；
- 上传计划按 SHA-256 复用持久 Blob 与同一 Release 已暂存正文；缺失正文按有界批次幂等暂存，
  完整校验路径、字节数和 SHA-256 后原子切换当前 Release；
- 禁止完整 `canonical.json`、`projects.json`、observations 和 association rules，单文档上限 500 KB；
- 快照图预览的指标和来源版本仅对应显示行，完整结果按页提供；图表下钻按实际字节量选择固定行步长。
  报告在统计冻结后生成，因此浏览器投影的复用同时校验数据版本、投影版本与报告指纹。
  报告变化只更新本地浏览器投影，不重算统计；同版本替换失败时恢复上一份投影。
- Serving Bundle 只用于本地预览与静态部署；新 Bundle 原子切换后删除旧 Bundle。

#### Presentation

- 不读取内部批次目录和处理临时文件；
- 只消费发布契约；
- 浏览器只接收当前页面所需 Chart Dataset / Spec 与引用闭包；完整统计表留在 Serving / RDS，
  避免把科研计算资产作为每位访问者的页面载荷；
- Overview、Trends、Landscape、项目分页、搜索分片、项目详情和 Chart Dataset 独立加载；
- 项目搜索分片由浏览器并发读取并保持 Manifest 顺序合并；版本化公开文档由 Web Nginx 使用有界
  磁盘缓存吸收跨用户重复读取，current 与管理员路径不进入该缓存；
- current 指针使用条件请求，当前内容可按哈希缓存；缓存内容先呈现，后台检查并切换新 Release；
- 统一处理加载、错误、部分可用、过期和空状态；
- 重要结果显示来源和限制。

当前 Web 呈现迭代在上述发布边界内增加确定性的 Presentation Compile：它只投影已经验证的
Project、Analytics 和 Macro 资产，不重新计算统计或生成新的研究结论；输出页面级 View Model、
统一展示标签以及成果覆盖清单。该能力已经在 Browser Projection 发布阶段实现，详细契约见
`docs/planning/web-presentation-implementation.md`。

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

状态变化必须记录开始、结束、输入、输出和错误摘要。只有通过发布门槛的候选可以替换公开 current。

## 5. 数据存储边界

### 原始层

本地与生产各自只保存当前上游 revision 的源文件、manifest 与规范化 Source Record。生产可按
SHA-256 对当前文件去重，但不累积已经被新 revision 替换的旧 Blob。单项目 Job 引用目标 Source
Record 和必要 Evidence，不再为每个项目复制整份上游目录。上游没有变化时直接复用当前对象。

### 规范与分析层

开发者、项目、观察、Agent 分析、断言和证据以 JSON 作为 Agent 边界。每个项目只保存一个通过
门禁的当前完整 Bundle；Bundle 自包含该结论所需的 Source Record、Evidence、来源证明和执行契约。

通过质量审查后，规范实体进入 `core_*`，LLM 分析、模型版本、证据和来源快照进入
`insight_*`。当前项目分析使用 Project Analysis 2.2，显式分离业务/产品、商业模式和
技术实现视角，并要求现实问题、需求来源、人类需要、技术问题、技术范畴和技术层级可被
独立读取与聚合。程序依据正式资产、来源指纹、质量策略和活动 Job 决定当前待分析队列；Job
可以隔离提供 prior analysis 作为只读研究上下文，Agent 始终按当前完整契约生成新的候选 Bundle，
并只在证据不足、冲突或关键状态需要核验时补充外部研究。本地候选文件用于 Agent 交接、审核
和晋级；候选通过后原子替换当前 Bundle 并删除旧正文。正式数据通过认证 API 持久化到 RDS；运行
数据和完整分析资产不进入 Git。

### 派生层

指标、趋势、候选洞察、宏观分析输入和质量结果由带版本的 Python 领域逻辑生成 Metrics
Parquet，并由 DuckDB SQL 独立对账关键数量；具备等价回归证据后再逐项迁移计算，
不同时维护两套未经验证的口径。通过校验后，当前 DuckDB / Parquet 快照原子替换旧快照；Metric、
Trend 和 Chart Dataset 同步为 `analytics_*` 当前对象。周报、月报、趋势和专题报告按各自语义范围
在 `report_*` 只保留当前结果。每份报告同时保留程序
统计输入和 LLM Narrative，并引用冻结的 `analytics_run_id`。

### 发布层

Vue/Vite 构建使用稳定、紧凑、带 Schema 与内容指纹的当前 JSON、项目分片、报告和搜索索引。

发布层是唯一允许进入公开 Web 的数据投影。禁止前端或公开摘要仓库绕过发布层读取内部
CSV、Analysis Artifact、Evidence 或运行记录。

RDS 是生产持久化系统，不取代文件契约、DuckDB 分析快照或 Serving 发布协议。文件负责当前 Agent
边界，DuckDB / Parquet 负责当前确定性分析和对账，RDS 负责当前受管数据与服务端读取，Serving
负责当前浏览器投影；四者职责不同，但同一层不得累积内容相同或已被替换的多份正文。

项目 Insight 晋级与展示投影解耦：`Finalize` 原子晋级正式分析，`Status` 直接读取来源、正式
资产和运行账本；二者不要求 Serving 新鲜。`Compile` 在周/月统计、宏观分析或发布边界重建
物化统计和 Web 数据。Web 构建及截图只用于相关实现验证，不能成为每个项目生产的副作用。
同理，进度文档按批次或检查点更新，而不在每个项目后重复生成；控制面的默认成本应与新增
Insight 数量近似线性，不能被无变化的派生资产重建放大。

大型项目 Campaign 采用程序维护的固定 Worker 池和滚动补位，不采用整批屏障。每个 Worker 同时
只拥有一个单项目 Run；任一进程完成后，程序串行完成校验、Finalize 与下一项目领取。交互式
Desktop 兼容路径才使用 `DesktopWorkerAdvance`；`DesktopWorkerNext` 只用于 Run 已单独 Finalize
后的恢复。Campaign
状态使用原子文件替换，领取使用本地互斥锁，活动 Run 与正式资产继续承担全局去重门禁。单个
慢任务或异常只降低一个槽位，不阻塞其他 Worker 的持续吞吐。

生产运行同时承担反馈职责：如果真实执行暴露流程、程序、Prompt 或契约问题，应进行最小、
可验证的工程迭代。保留直接保障研究质量、证据完整性、去重、恢复、审计和持久化的门禁；移除
不能改善这些目标或吞吐、成本的重复工作。

线上项目数据提交采用双层去重：本机提交账本按 API 目标和内容指纹避免重复网络请求，FastAPI /
MySQL 仍按幂等键验证最终一致性。本机账本不是生产事实，丢失后只会导致安全重传。

## 6. 关键架构规则

### 确定性主链路

获取、解析、身份、变化和基础统计不能依赖 LLM 才能完成。

项目级 Agent 负责理解单个项目，Python 负责所有全局计算，聚合级 Agent 只解释冻结的
统计事实。任何宏观报告中的数值都必须通过 Typed Reference 回到同一
`analytics_run_id` 下的 Metric Observation、Comparison 或 Trend Result。

批量 Agent 工作同样以程序为主链路：程序冻结清单和执行契约，维护并发槽，等待任一任务完成后
校验、Finalize 并立即补位。Main Agent 只监督运行与语义检查点；不得以聊天循环代替可恢复的程序
调度。格式晋级不等于语义质量已经得到程序判断；Pilot 与每 300 项的冻结样本由 Main Session
并行抽读，抽读不阻塞正常晋级与补位，只有系统性缺陷才停止 Campaign。

### 幂等

相同源版本、规则和配置重复运行应得到语义相同的结果。

### 原子替换，不保留正文历史

当前对象不在原地半写。新候选在隔离目录生成并校验，随后以原子重命名或事务切换替换 current；
成功后删除旧正文与已完成工作区。只有尚未完成的 Run、待处理 Review、待审计 Pilot 或失败现场在
处置完成前保留。需要审计时使用随当前对象保存的生成契约、内容哈希和轻量状态记录，不复制历史
Source、Insight、Analytics、Report 或 Serving Bundle。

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
- 前端与 API 独立构建和部署；
- 路由按用户任务组织；
- 数据获取与视图组件分离，生产走 API、本地测试可回退到静态 Serving；
- 图表组件接收明确数据和口径，不自行猜测；
- URL 保存筛选状态；
- 来源、证据、质量状态使用共享组件；
- 面向非专业读者的默认层只呈现结论、通俗解释和关键数据，专业口径与完整结果通过深度内容和
  研究详情逐层展开；
- 页面模块、指标、图表与正式结果对象必须可追踪，折叠、分页和详情入口不能成为遗漏成果的理由；
- 内部 ID、snake_case 枚举和字段名先经过 Presentation Label Registry，再进入用户可见界面；
- 核心页面支持服务端或静态预生成的可发现元数据；
- 设计令牌统一颜色、字体、间距、圆角、图表和状态。

### 首次访问与数据复用

- 公网页面由 Nginx 在每次请求时读取 current，HTML 摘要、预加载链接和 Vue 使用同一 Release。
  预加载只包含当前路由的静态依赖与必要公开文档，筛选请求、后台数据和动态图表不进入预加载清单。
- 服务端摘要和浏览器共用按版本、路径隔离的公开数据缓存。current、搜索与鉴权接口不参与共享缓存。
  API 每个进程最多复用 4 条公开查询连接，按次检查连接、自动提交，不复用写事务或保存 current 结果。
- 站内导航与路由脚本并行获取主数据。项目与报告详情分别保留最近 6 和 3 个请求，失败即移除。
  次要内容单独加载和重试。趋势图临近可视区域再读取图表模块，研究明细展开后再读取项目名称。
- 性能验收使用全新浏览器上下文，分别记录首字节、首屏主内容可见耗时与资源传输量。
  摘要可读、主内容可用、图表可交互是不同时间点，不能用单次 API 耗时代替页面体验。

## 9. 部署策略

目标主路径：

1. 本地流水线在隔离目录生成并校验候选数据包；
2. 上传客户端通过 HTTPS 将数据包提交到后端；
3. FastAPI 事务式写入 RDS，并切换轻量 Web Release 的 current 指针；
4. Vue/Vite 独立构建，通过公开 API 读取当前数据；
5. API 与 Web 构建为固定 `linux/amd64` 镜像，打包为带 SHA-256 的不可变 Release，通过 SSH
   上传到 ECS 后由 Docker Compose 切换；生产启动不依赖外部镜像仓库；
6. 应用回滚不改写 current 数据；数据需要修复时从当前真实 Source 与指定有效契约重建并重新提交。

当前产品只向中国大陆阿里云发布，控制面只接受 `cn`。ADR 0014 记录原双区域方案。
共享 Nginx 根据精确域名将请求转发到 `127.0.0.1:18080`，Docker Compose 内的 Web 反代到
FastAPI。API 和一次性 Migration 使用国内 MySQL。域名由环境配置提供，部署及数据提交均按
固定源站 IP、真实 Host 和 TLS SNI 验收。其他域名由各自独立的系统 Nginx vhost 管理，CID
部署不得停止共享入口或改写非 CID 配置。未来前端仍可独立迁移到静态主机/CDN。公开成果仓库通过
`public/chinese-independent-developer-insights` 子模块接入，只保存定位、摘要、产品截图和
网站入口，不是生产数据库、后端或 Web 构建源。

## 10. 已确定和待细化

已确定：

- Python 3.12+、uv、Pydantic；
- DuckDB + Parquet；
- Alibaba Cloud RDS for MySQL 8.0、InnoDB、`utf8mb4`；当前生产实例为 8.0.36；
- FastAPI + Uvicorn；
- Vue 3 + TypeScript + Vite + Apache ECharts 6.1；
- Docker Compose 隔离 API、Web 与一次性 Migration，静态 Serving 仅作本地回退；
- 私有 Git-backed 人工审核；
- GitHub Actions 验证应用、生产 Compose 和精确 Dockerfile；Owner 控制面负责带回滚的生产 CD；
- ECS cron 上游原始数据与规范化数据同步；
- 私有生产仓库、公开摘要仓库与公开 Web 分离；
- 公开成果仓库以 Git submodule 保持独立历史和权限；
- 遗留原型不作为兼容目标。

已完成生产验证：

- ECS、共享系统 Nginx、FastAPI、Vue Web 与 HTTPS 域名已经上线；Docker Compose 管理 CID 的
  API / Web 运行时，系统 Nginx 按域名隔离 CID 与同机其他站点；
- RDS Migration、私网连接、认证上传、增量项目数据和公开读取 API 已完成真实联调；
- 当前规范项目已完成 Project Analysis 2.2 / Taxonomy 2026.2 双视角 Insight 并持久化；易变数量
  只在[当前状态](../planning/current-state.md)和控制面输出中维护。

实施与运营仍需细化：

- 发布文件分片大小和搜索索引实现；
- 增量 Agent 研究评估集与自动任务恢复条件；当前生产循环由 Owner 手动触发；
- RDS 备份恢复、容量、告警和最小权限的持续演练；
- 周报、月报、趋势 Insight 的稳定周期调度；确定性验证和 Web 发布投影已实现；
- 最新本地数据与线上 current Web Release 的审核发布节奏；
- Web 公开字段与私有字段；
- 公开成果摘要的受控更新方式；
- 每项质量规则的真实基线阈值。
