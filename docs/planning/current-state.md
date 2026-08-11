# 当前状态

> 更新时间：2026-08-10
> 实施基线：Research Analytics 2.0 / Macro Insight 2.0

日常执行的当前数字、最近任务和下一步见
[执行进度](../operations/执行进度.md)；本文保留阶段判断、交付边界和长期差距。

## 1. 当前结论

项目已经建立“项目级 Agent 负责理解、程序负责计算、产品负责呈现”的真实工程闭环：

```text
固定上游 revision
  → 解析、清洗、身份与增量变化
  → Analysis Job
  → 本地 ChatGPT / Codex 项目研究
  → Schema、证据、模型、Taxonomy 与质量门槛
  → Canonical / Analytical / Serving
  → 受认证上传 API → 阿里云 RDS MySQL
  → 公开读 API → README 摘要与 Vue 产品网页
```

当前进一步把这一边界确立为默认执行模型：程序负责一切确定、重复、可恢复的调度和计算；LLM
只处理项目语义研究与冻结统计解释；Main Agent 负责建设、监督并迭代程序/Prompt。在大型分析
Campaign 中，Main Agent 不逐项推进 Worker，后台程序维护并发槽并在任一项目完成后立即补位。

**当前系统框架已经达到第一阶段可交付状态，初始历史项目也已完成当前标准的全量 Insight。**
2,725 个规范项目均已通过 Project Analysis 2.2、Taxonomy 2026.2、模型、Evidence 和输入
新鲜度门槛。后续只需增量处理新增、实质变化或明确要求重分析的项目。实际操作命令见
[日常操作](../operations/日常操作.md)。

第二个 LLM 步骤已经进入工程框架：Python 完成 Research Analytics 2.0 后，Macro Insight
Agent 只读取有界冻结研究包，从业务、商业、社会和技术视角形成带类型引用的宏观结论；程序
解析统计值、校验引用和措辞并编译最终报告。Job、Report、Evidence Map、Agent Run、控制面、
RDS 持久化和 Web 图表契约已实现；报告定时生产仍保持手动，Web 可通过 `PublishOnline` 发布。

当前重点不是继续扩展宽泛标签或重复回填已经合格的项目，而是：

1. 由 Owner 按需驱动新增、变化或指定重分析项目的 GPT-5.6+ 证据化 Insight；
2. 使用 `Status` 监控新增积压、活动任务、质量异常和分析新鲜度；
3. 使用 `Finalize` 晋级项目 Insight；在周/月统计、宏观分析或发布边界使用 `Compile` 生成
   DuckDB / Parquet 和 Web JSON；
4. 将增量原始、规范和项目 Insight 与周期统计、报告、Web Release 分两条链路提交到
   阿里云 RDS MySQL，避免项目回填隐式触发展示发布；
5. 生成并验证首份当前契约 Macro Insight，建立周报、月报和趋势内容节奏，并把最新合格数据发布到已经上线的
   `cidi.pystone.net`。

## 2. 已确定的资产与发布策略

- 私有仓库 `PerrinYong/cid-insights` 保存完整代码、Prompt、配置、运行记录和分析数据；
- 公开仓库 `PerrinYong/chinese-independent-developer-insights` 已建立，并以
  `public/chinese-independent-developer-insights` 子模块接入；当前只包含成果摘要、
  产品截图和网站引流说明；
- Web 产品已在 Project Owner 个人博客子域名 `cidi.pystone.net` 上线公开 Beta；
- 生产数据持久化采用阿里云 RDS for MySQL 8.0、InnoDB 和 `utf8mb4`；当前实例版本为 8.0.36；
- 数据按真实变化增量保存，统计和报告按周、月或专题保存，Web Release 只保存当前引用；
- Web 采用 Vue 前端与 FastAPI 后端分离，线上数据由 RDS 提供；
- 周报、公众号和其他自媒体作为内容传播与业务化渠道；
- 完整生产实现、后端代码和分析数据不进入公开仓库。

详细决策见 [ADR 0007](../adr/0007-private-production-public-publication.md)。

## 3. 当前公开数据

<!-- cid-insights:owner-status:start -->
> 本区块由当前已校验 Serving 版本确定性生成。运行队列和剩余覆盖以 `inspect-runs`、`inspect-coverage` 的实时输出为准。

| 项目 | 当前值 | 说明 |
| --- | ---: | --- |
| 正式项目 / 开发者 | 2,788 / 1,674 | 规范化并完成项目身份去重 |
| Source Record | 2,825 / 2,826 | 1 条未结构化记录 |
| 正式分析覆盖 | 2,788 / 2,788（100.0%） | 只统计质量与输入新鲜度均合格的资产 |
| 声明证据覆盖 | 11,372 / 11,373（100.0%） | 8,394 条 Evidence |
| 证据来源快照覆盖 | 8,394 / 8,394（100.0%） | 保存并校验当时读取的来源内容 |
| 链接检查覆盖 | 2,788 / 2,788（100.0%） | 2,185 / 2,787 站点存在或限制自动检查；602 待复查 |
| 达到门槛的变化候选 | 98 | 低覆盖或小样本时由程序抑制 |

数据版本 `data-b9873a1d2b0f31409f05` · 来源 revision `b1c17111c43b78084f14dedd00d1ed6b77df1ceb` · Taxonomy `2026.2` · 质量策略 `1.4` · 来源快照 `2026-08-10T13:23:14Z` · 结果生成 `2026-08-10T18:20:25Z`
<!-- cid-insights:owner-status:end -->

本区块记录最近一次明确生成的发布快照，不随每个项目 Insight 晋级自动改写。实时生产覆盖以
[执行进度](../operations/执行进度.md)和 `Status` 为准；README 只在明确更新公开材料时同步。

## 4. 模型来源门槛

Owner 已明确要求：

> 每个项目最终至少由 ChatGPT / Codex 使用 GPT-5.6 或后续模型完成一次 Insight。

当前质量策略 `1.4` 已把该要求变成程序门槛：

- 只允许 `codex` 或 `chatgpt`；
- 模型必须可解析为 GPT-5.6 或后续版本；
- `agent-run.json` 必须保存实际 Agent、模型、Prompt、Schema、Taxonomy、输入指纹和时间；
- DeepSeek、GPT-5、未知模型和缺少运行证明的结果均不进入正式分析；
- Serving 构建再次执行相同过滤，避免历史文件被误发布；
- 项目卡片和项目详情公开 Agent / LLM 模型及版本上下文。

本轮已把 42 份 GPT-5 分析和 5 份 UTC 时间元数据不可信的分析移入
`data/quarantine/analysis-artifacts`。它们只用于审计，不计入覆盖、指标、报告或网页
Insight。正式目录只保留符合当前最低模型门槛且输入仍然新鲜的已发布资产；当前数量以
上方自动生成区块为准。

## 5. 已实现的工程能力

### 数据与增量

- 固定 Git revision 的四板面来源同步；
- Markdown 解析、URL 规范化、稳定项目和开发者身份；
- 可撤销身份决策与身份质量报告；
- 新增、描述、状态、链接、移动、移除和格式变化检测；
- `data/current/source-snapshot.json` 成功基线；
- 有界、缓存、受 SSRF 防护的链接健康检查；HEAD 被服务器以 400、404、405 或 501
  拒绝时由 Policy 1.1 使用带 Range 的轻量 GET 复核；每条记录保存实际探测策略版本，
  每轮先检查新增入口，再迁移旧策略异常并重置失败计数，避免把不支持 HEAD 或方法变化
  误判为链接失效；
- 无变化不创建重复 Agent 任务。

### Agent 生产

- Analysis Job 1.6，记录触发模式、触发入口、请求时间和程序指定的不可变 Analysis ID；
- 新生产 Prompt 已增加信息密度和句式自然度硬约束：项目简介、摘要和分析字段必须保留具体任务、
  能力、问题及上游已知信息，`one_sentence` 不机械复用固定句法，Macro/趋势结论必须包含具体
  观察和含义。自然语言语义与审美只能由 Prompt 和 Agent 自检约束；确定性质量代码只验证格式、
  引用和关系，不能把程序检查描述为内容质量判断；
- 40 项首轮内容刷新 Pilot 暴露机械句法、自由文本 Taxonomy ID 和 prior 语义覆盖下降；第二轮因
  误读首轮失败刷新作为 prior，无法恢复已丢失概念。第三轮已从稳定预刷新基线完成 40/40 晋级，
  Main Session 逐项阅读确认 38 项通过，另发现 1 项整句英文 `one_sentence` 和 1 项自由文本 Taxonomy
  ID。5 个字面短语回归失败经人工核对是等义改写，已从程序门禁降为语义审阅提示。当前 Prompt
  已升至 `project-research-2.17`、内容策略为 `content-quality-refresh-1.2`；必须重新执行并通过
  新一轮完整 40 项 Pilot 后才允许启动全量 Campaign；
- 已建立全量内容质量刷新契约：`InsightRefresh` 在 Campaign 启动时一次冻结正式项目清单和稳定
  baseline 映射，随后启动 20 槽后台 Codex Worker 监督程序；每个项目使用独立临时上下文，完成后
  程序自动校验、Finalize 并立即补位，单项补位只检查本项目目录，不设置批次屏障。Main Session
  不参与逐项调度，只在 40 项 Pilot、每 200 项、异常和最终边界做语义抽读并更新专用固定长度进度
  文档。Pilot 结果还必须经过 `InsightRefreshAudit` 记录 Main Agent 语义通过，才会进入当前正式
  Analysis 选择；格式 Finalize 不能替代这一语义决定。新的完整 Pilot、全量 Campaign、Compile 和
  Macro/趋势刷新尚未执行；线上发布不在本任务授权范围内；
- 新任务使用 Project Analysis 2.2，强制业务/产品、商业模式和技术实现三类视角，并显式记录
  现实问题、需求来源、人类需要、技术问题、技术范畴、技术层级与技术栈事实/推断；
  Project Analysis 2.0 / 2.1 与旧 Agent Run 1.0 保持只读兼容，但不计入当前正式覆盖；
- 有界研究来源快照和 SHA-256；
- 固定项目 Brief；
- 事实、代码事实、推断和编辑洞察分离；
- GPT-5.6 最低模型来源门槛；
- UTC 时间边界和未来时间检查；
- approved、review required、rejected、pending 四路分流；
- `Analyze --project-id` / `prepare-projects` Owner 指定项目分析，已有合格结果自动跳过；
- `prepare-backfill` 有界历史回填；
- 指定项目、历史回填和每日变化三类任务统一排除正式已分析项目与活动队列，Agent 开始前
  再执行一次来源指纹和质量策略检查；
- 正式资产保存 `analysis-job.json` 和 `analysis-execution.json`，可追溯任务、触发方式、
  时间、Agent、精确 LLM 模型、执行界面、结果目录和文件清单；
- CLI 与 ChatGPT Desktop Session 复用 `prompts/project-insight-run.md`；CLI 通过
  `CID_INSIGHTS_*` 环境变量接收绝对工作区和输入输出路径，Desktop Prompt 只注入一次
  绝对工程根，工程内路径继续使用相对路径；
- `Status` 生成本地 `analysis-history.json` / `.csv` 逐项目分析历史索引；
- 代表性项目语义回归集：固定主领域、主任务、AI 角色、声明类型、证据门槛和关键编辑
  概念，并将 Agent 筛选与 Owner 人工批准分开记录；
- 单 Job 研究尝试账本：默认最多 3 次、120 分钟超时、active 幂等等待、失败现场归档和
  Owner 留痕授权额外尝试；
- `inspect-coverage` 按当前模型来源策略计算合格、失效、排队与剩余覆盖，并以正式
  Agent Run 的观测耗时生成当前额度及 30 / 90 / 180 / 365 天容量情景；
- 变化检测、Agent Job、回填、链接健康和 Serving 共享同一项目代表记录规则；
- 幂等恢复和单项目失败隔离。

### 确定性分析与发布

- Canonical 项目数据；
- Research Analytics 2.0 的版本化 Metric Registry；
- ISO 周与自然月周期总体、零项目周期、4/8/12/52 周及 3/6/12 月滚动窗口、稀疏观察、
  Wilson 区间、Newcombe 两期比较与 BH FDR；
- 按开发者聚类且调整来源板面的 GEE 趋势，以及 Theil–Sen、未调整模型和开发者归一化敏感性；
- 显式分子/分母/最小精度、周期覆盖和开发者构成、交叉矩阵、关联、相似度、Evidence Grade、
  候选与带方法和溯源的 Chart Dataset / Spec；
- DuckDB + Parquet Analytical Snapshot；
- SQL 对账、文件清单和 SHA-256；
- 不可变 Serving 版本和原子 `current.json`；
- 浏览器公开目录在指针切换后只保留当前可部署数据包，紧凑历史留在当前包与 Git 中；
- Windows 文件观察器阻止目录 rename 时的校验后复制回退；
- README 受控数据摘要和漂移检查；
- 版本历史只解释数据资产成熟度，不冒充生态趋势。

### 聚合级 Macro Insight

- `MacroPrepare → MacroResearch → MacroFinalize` 独立控制面；
- 周、月、趋势、季度与专题任务契约；
- `MacroPrepare` 从同一 Analytics Run 生成有界 `research-pack.json`，不把全量 Serving 交给 Agent；
- 业务/商业/社会与技术/技术栈双主线输出；
- 每个 Claim 声明类型、视角、证据等级、替代解释和限制，并通过 Typed Reference 绑定冻结字段；
- LLM 不写最终数字；程序解析引用、阻断数字漂移和越界措辞，并确定性生成 Markdown；
- CLI 与 Desktop 复用同一 Prompt；Agent Run 保存实际模型、推理强度和数据版本；
- Agent 报告固定进入 `pending_validation`；`MacroFinalize` 复算引用、方向、证据等级和受限措辞，
  通过后固化 `validated` 不可变报告。认证 API 只允许已验证报告写入
  `report_insight_reports`，并绑定对应周期的 `analytics_run_id`。

### 生产数据持久化

- 生产实例采用阿里云 RDS for MySQL 8.0、InnoDB 和 `utf8mb4`；当前服务端版本为 8.0.36；
- Raw revision 与内容 Blob、Normalized Project、Project Insight 按真实变化增量写入；
- 每周保存总体与周度 Analytics，每月保存月度 Analytics，趋势按周或月更新；
- Weekly、Monthly、Trend 和 Topic Report 同时保存程序统计输入、图表数据引用、LLM
  Narrative、Agent / Model 和 Evidence Map；
- Web Release 历史只保存 Project Dataset、Analytics Run 与报告引用；数据库另保留一份
  可替换的 current Web projection，不为历史 Release 复制完整项目详情；
- Agent 不连接数据库；本地文件和 DuckDB / Parquet 继续承担研究交接、审核、可重建计算和
  对账，Serving Bundle 只用于本地预览、静态部署和短期回滚；
- MySQL Migration、增量 Store、六类正式上传接口和轻量 Web Release 已实现并完成真实 RDS
  联调；截至 2026-08-07，RDS 保存 2,725 个项目、2,932 个版本化项目分析、4 个统计运行和
  4 个 Web Release。报告表当前为 0，最新 Web Release 仍是 2026-08-02 的既有数据版本。

### 产品网页

- Vue 3、TypeScript、Vite、Apache ECharts 6.1；
- 生产数据经 FastAPI 公开读接口加载，本地测试可回退到 Serving 快照；
- Overview、Discover、Projects、Project、Trends、Landscape、Reports、Methodology；
- 项目搜索、筛选、排序、分页、可复制 URL 和 CSV；
- 事实 / 推断 / 编辑判断的非纯颜色区分；
- 项目详情证据下钻、相似项目和分析模型来源；
- 方法页可从“未结构化项目项”下钻到固定上游 revision 的文件、行号、原因和原文；缺少
  URL 的来源记录保持可追溯但不生成伪项目身份；
- 历史分析中的机器式字段值在详情页转换为可阅读文本，不直接暴露下划线标识；
- 图表数据表、CSV、键盘、移动端、reduced motion 与 axe 回归。
- Research 图表由版本化 Chart Dataset / Spec 驱动，已覆盖排序条形图、带区间时间序列、
  效应量森林图和交叉热力矩阵；浏览器不重算统计口径；
- 所有主要数据页面使用统一、可访问的首次加载状态；Discover、Trends、Landscape 和
  Reports 在请求完成前不会把“尚未加载”误显示为无分析、样本不足或未达到发布门槛；
- 所有数据请求失败状态提供可键盘操作的同页重试；失败的版本指针或 Payload Promise
  不会永久污染浏览器缓存，瞬时 5xx 恢复后无需整页刷新；
- README 产品预览从当前发布数据确定性重建，自动选择最近审核项目作为详情样本，并以
  数据版本、来源 revision、Agent / 模型、尺寸和 SHA-256 清单阻止截图漂移；

### 日常运行

- 本地自动生产循环当前暂停；Owner 通过无参数的 Main Session 统一维护入口或单步控制面
  显式启动，执行契约见 `prompts/maintenance-cycle.md`；
- 单项目研究使用 `gpt-5.6-terra` / `medium` / Standard；周、月、趋势与其他宏观研究
  使用 `gpt-5.6-sol` / `medium` / Standard；实际运行记录而不是配置声明是模型证明；
- 大型项目研究由后台程序维护隔离 Worker、滚动补位、重试和 Finalize，不等待整批；Desktop
  稳定 Worker Pool 只保留给小范围交互任务和既有 Session 恢复；
- 未完成日常与维护运行由 `inspect-runs --active-only` 确定性选择和恢复，不在持久文档中
  复制易漂移的本地队列数量；巡检同时区分 active、超时、失败和重试耗尽的研究任务，
  分别返回 `wait`、`research` 或 `repair`；
- 完整运行巡检跨 pending、completed、review queue 和 rejected 保存尝试、失败、中断、
  发生重试的 Job 与 Owner 授权统计；正式资产的模型、Prompt、耗时、证据、用量和人工修正
  由 `analysis-health.json` 提供；
- 新正式分析会把成功的研究尝试账本纳入不可变 Bundle 和 SHA-256；方法页公开尝试历史
  覆盖率、未成功尝试率、重试分析占比与 Owner 追加授权，契约上线前资产保持“未知”而非零；
- 分析健康分别公开声明证据覆盖与 Evidence 来源快照覆盖，并在最近 Agent Run 中逐项显示
  快照 Evidence 数；数据版本指纹包含来源快照清单，内容哈希、捕获时间或截断状态变化不会
  静默复用版本，版本历史从当前发布起保存该覆盖率。当前精确覆盖见上方自动生成区块；
  其余旧 Evidence 1.0 仍可回到 URL，但不能复核 Agent 当时读取的页面内容；
- Owner `Finalize` 在任何处理写入前巡检目标运行，`wait`、`review` 和 `repair` 不会与
  Agent 并发读取、移动或发布任务输出；
- 本地只读 Owner 复核工作台从真实 review / rejected 队列生成，集中显示项目、
  Agent / Model、质量信号、原因、文件路径与恢复命令；pending 不混入复核，工作台不进入
  Git 或公开产品，修改与批准继续由现有文件和 `resume-review` 留痕完成；
- 日常项目生产使用 `Inspect → Prepare/Analyze → 本地 Agent 研究 → Finalize → Status`；
  `Verify`、`Preview`、统计编译和 Web 发布属于工程变更或明确发布边界，不是每轮回填的尾声；
- 本地 `Verify` 在测试与构建前把 JSON Schema 导出到隔离临时目录，并以文件集与 SHA-256
  对账版本化契约；契约实现与公开 Schema 漂移会直接失败，临时目录在成功或失败后清理；
- 本地 `Verify` 同时执行 `check-semantic-regression`，防止 Prompt、模型或编辑迭代在
  结构仍合法时悄然改变代表性项目的稳定语义；
- 新增、实质变化和人工复核优先；每次处理数量和并发度由启动参数显式给出，
  不再把暂停日程中的历史额度当作当前手动运行上限；
- 维护批次已批准结果的检查点发布；有 pending 时保留批次，全部解决后收口批次，两个
  阶段都不推进来源基线；
- GitHub Actions 负责应用质量、生产 Compose / Dockerfile 与可选 Pages 验证，不承担本地
  ChatGPT 研究或生产凭据托管；暂停的 ECS 上游同步尚未迁入容器任务；
- 静态托管或 ECS 只决定个人博客子域名的技术承载方式，不改变私有生产边界。

`config/schedules/daily.json` 只保留暂停自动化的版本化契约，不表示已启用。恢复无人值守前
必须重新执行生产就绪检查并由 Owner 明确授权。

## 6. 当前运行方法

Owner 入口：

```powershell
.\scripts\cid-insights.ps1 -Phase Preflight
.\scripts\cid-insights.ps1 -Phase Inspect
.\scripts\cid-insights.ps1 -Phase Status
.\scripts\cid-insights.ps1 -Phase Review
.\scripts\cid-insights.ps1 -Phase Prepare -RunId 2026-07-29
.\scripts\cid-insights.ps1 -Phase Research -RunId 2026-07-29
.\scripts\cid-insights.ps1 -Phase Finalize -RunId 2026-07-29
.\scripts\cid-insights.ps1 -Phase Analyze -RunId analysis-selected-2026-07-29 -ProjectId project-abc
.\scripts\cid-insights.ps1 -Phase Analyze -RunId backfill-2026-07-29-01 -Limit 8
.\scripts\cid-insights.ps1 -Phase AnalyzeLoop -RunId bulk-2026-08-01 -Limit 8 -BatchCount 10 -ExecuteAgent
.\scripts\cid-insights.ps1 -Phase DesktopAnalyze -RunId desktop-2026-08-01 -Limit 8 -BatchCount 10
.\scripts\cid-insights.ps1 -Phase Backfill -RunId 2026-07-29
.\scripts\cid-insights.ps1 -Phase Compile
.\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType weekly
.\scripts\cid-insights.ps1 -Phase MacroResearch -RunId macro-job-<id>
.\scripts\cid-insights.ps1 -Phase MacroFinalize -RunId macro-job-<id>
.\scripts\cid-insights.ps1 -Phase DatabaseMigrate
.\scripts\cid-insights.ps1 -Phase DatabaseStatus
.\scripts\cid-insights.ps1 -Phase SubmitCurrent
.\scripts\cid-insights.ps1 -Phase PublishOnline
.\scripts\cid-insights.ps1 -Phase Verify
.\scripts\cid-insights.ps1 -Phase Preview
```

其中 `DatabaseMigrate` 只初始化 Schema，`DatabaseStatus` 只检查数据库，`SubmitCurrent`
通过认证 API 完成首次数据装载。不存在直连 `DatabaseSync`。具体命令见
[日常操作](../operations/日常操作.md)。

有界历史覆盖：

```powershell
uv run python -m cid_insights inspect-coverage
```

Owner 指定项目分析：

```powershell
uv run python -m cid_insights prepare-projects `
  --run-id analysis-selected-2026-07-29 `
  --project-id <project_id>
```

Owner 分析接下来 N 个未覆盖项目：

```powershell
.\scripts\cid-insights.ps1 -Phase Analyze `
  -RunId backfill-2026-07-29-01 `
  -Limit 8 `
  -ExecuteAgent
```

完整说明见
[日常操作](../operations/日常操作.md)。

## 7. 已验证行为

- 2026-08-01 使用 10 个真实 CID 项目完成两批端到端交付验收；正式 Insight 由 111 增至
  121，研究、复核、恢复、晋级、编译和 Web 展示链路全部执行成功；
- 验收覆盖一次研究启动中断恢复、活动 Attempt 去重、已分析项目重复触发、官网可读性回退、
  官方入口 404、项目名称冲突和人工复核留痕；全部运行最终为 0 活动、0 告警；
- 基于早期冻结统计生成并校验过一份 Macro Report 1.0 周报；该历史报告仍是旧
  `needs_review` 资产，不满足当前 Macro Report 2.1 的 `validated` 发布门槛；
- 2026-08-10 使用全部 2,725 个当前合格项目完成 Research Analytics 2.0 真实编译：24 张
  DuckDB 关系表、15 项独立对账全部通过；Serving 与 Analytical Snapshot 共享同一数据版本；
- 完整 Research Analytics `analytics.json` 约 57.66 MiB，契约有效的浏览器投影约
  7.49 MiB；Web 不下载全量观察、关联规则和相似度，新增体积来自预计算滚动窗口和项目下钻；
- 周报与全历史月度趋势的 MacroPrepare 已生成有界研究包并通过契约校验；
- 真实上游 revision 增量同步和零变化幂等；
- 单项目真实 Agent 研究、Evidence、来源快照、校验和发布；
- 人工复核、拒绝、恢复和发布中断重试；
- 不合格 GPT-5 / DeepSeek / unknown 模型判断；
- 未来 Agent 时间与分析区间阻断；
- 模型门槛变化后，旧模型、未知模型和输入过期资产会被确定性排除，README 与网页数字一致；
- 已完成运行不再永久占用回填队列，失效模型资产会重新进入待覆盖集合；
- 运行巡检能独立选择日常来源运行与人工复核 / 历史回填维护运行；
- Serving、Analytical Snapshot、README 和网页共享同一数据版本；
- Windows Vite watcher 占用公开父目录时仍可保持原子指针发布；
- Python 单元与集成测试、Web 单元、TypeScript、生产构建和 Playwright 浏览器回归。

最近一次完整命令结果以本次提交的 Changelog 和 CI 为准。

## 8. 当前限制

### 重要但不阻塞

- 初始项目 Insight 已全覆盖，但未来新增、来源变化、Prompt / Schema 升级仍会形成增量任务；
- 上游收录样本不等于完整市场，收录日期不等于发布日期；即使分析覆盖为 100%，趋势结论仍需
  同时满足时间窗口、样本量、对照基线和证据门槛；
- 排队、待研究数量、观测耗时和容量情景由 `inspect-coverage` 实时计算，不在本文复制；
- 主链接首次健康检查已经覆盖全部 2,725 个正式项目；异常结果仍需按连续失败门槛复查，
  当前精确数量以上方自动生成区块为准；
- Research QA 的模拟校准、Macro Gold Set / Eval、Taxonomy Bridge / 历史 Restatement，以及
  Change Point、外部 Context Pack 和长期演化分析仍按方案 Phase 5–6 后续实施；
- 本地复核工作台目前是只读索引；任务内容修订与 `resume-review` 留痕仍通过文件和 CLI，
  不提供绕过质量门禁的页面内批准。

### 前后端分离与线上提交

- `apps/api` 通过 Web Release GET 读取单份 current projection；
- 已提供 Raw、Normalized、Project Insight、Analytics、Report 和 Web Release 六类正式上传
  入口，不保留未上线旧协议的兼容路由；
- 写接口具有 Bearer Token、Pydantic、SHA-256、稳定 ID 和 `Idempotency-Key` 边界；
- `ops_api_submissions` 保存每次上传的资源和幂等回执；
- API 已按路由装配、认证依赖、提交契约、本地产物加载、HTTP/CLI 和 MySQL Store 分离；
  `ApiStore` 保持数据库无关，当前只实现 `MySqlApiStore`；
- OpenAPI 回归测试固定现有路径、方法和 `Idempotency-Key` 协议；
- 已提供 ECS cron 上游同步脚本；脚本带运行锁，通过 API 上传 Raw 与 Normalized 数据，
  不向仓库提交每日原始 Markdown；
- GitHub Actions 不承担生产数据同步，避免额外账单消耗；
- FastAPI、Vue Web 与 Nginx 已由 Docker Compose 隔离部署到 ECS；生产 Release
  `20260810T114534Z` 对应 commit `308c8be`，API / Web 容器健康、MySQL 0001–0007 Migration
  对齐、真实 Chromium 冒烟 4/4 通过。`https://cidi.pystone.net`、公开读取 API 和真实 RDS
  均已完成连通验收。线上 current Web Release 仍独立于本地最新 Serving，需要显式验证和发布，
  不以本地编译或应用部署自动切换。

### 尚未完成或尚未验证

- ECS 上游同步 cron、日志轮转、失败告警、RDS 备份恢复演练和最小权限的持续生产验收；
- 将本地最新全覆盖数据版本切换为线上 current Web Release；
- 公开成果摘要的自动筛选与更新流程；
- 每周总体统计与周报、每月统计与月报、趋势统计与必要趋势报告的稳定生产节奏；
- Taxonomy 图形化治理；
- 订阅、收藏、个性化；
- 大规模实时知识图谱。

## 9. 下一阶段优先级

1. 使用当前 Macro Report 2.1 / Prompt 2.7 生成首份真实报告，验证确定性晋级、上传和 Web 发布门槛；
2. 将本地最新合格数据版本显式发布为线上 current Web Release，并核对页面、API 和 RDS；
3. 用手动控制面保持新增和实质变化项目零积压；自动日常循环在 Owner 明确恢复前保持暂停；
4. 建立每周统计与周报、每月统计与月报、趋势统计与必要趋势报告的稳定节奏；
5. 持续观察复核率、修正率、分析延迟和单项目成本，优化质量、速度与成本；
6. 验收 ECS cron、日志轮转、失败告警、RDS 备份恢复和最小权限；
7. 为公开成果仓库建立受控摘要更新流程，并开展周报、公众号和其他内容分发；
8. 在真实用户行为基础上验证北极星指标，再决定订阅、收藏和个性化能力。

不能通过降低模型、证据或样本门槛来提高表面覆盖率。
