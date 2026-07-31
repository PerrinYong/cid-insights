# 项目 Owner 日常维护与发布手册

> 适用版本：V1.8
>
> 适用环境：Windows、macOS、Linux，本地 ChatGPT / Codex、Python 3.12、Node.js 24
>
> 目标：用一条可恢复、可审计的增量链路，把上游公开记录变成项目洞察、确定性分析、
> README 摘要和产品化网页。

全部任务通过统一控制面执行。步骤索引、人类脚本调用和 Agent 执行方式见
[统一任务控制面](control-plane.md)；命令变化以 `-Phase Steps -Step <步骤>` 的实时输出为准。

## 1. 先记住一条主线

```text
上一次成功来源快照
  ↓ 对比
新增 / 实质修改 / 状态变化 / 链接异常
  ↓ 程序
清洗后的项目记录 + Analysis Job
  ↓ 本地 ChatGPT 定时任务
带证据的单项目 Insight
  ↓ 程序
校验、复核分流、聚合、统计、报告与版本化数据
  ↓
受认证上传 API → RDS → Web 前端 + README 摘要
```

RDS 使用 MySQL 8，并采用增量领域资产、周期 Analytics / Report 和轻量 Web Release。
项目尚未上线，不保留旧 `publication` / `macro-insight` 上传或 `DatabaseSync` 旁路。

运行位置固定为：Linux 服务器运行 MySQL、FastAPI 与 Vue Web；Windows 主机运行数据处理、
Codex CLI 或 ChatGPT Desktop Insight。Linux 服务不调用 LLM，Windows Agent 不直连 MySQL，
只在结果通过本地校验后调用认证上传 API。

日常流程不是“每天重新分析全部项目”。增量是所有步骤的共同约束：

- 程序以 `data/current/source-snapshot.json` 作为最近成功基线；
- 只有新增或实质变化才生成 Analysis Job；
- 已发布且输入未变化的项目复用原 Analysis Artifact；
- ChatGPT 一次只研究任务清单中指定的项目；
- 只有 `codex` / `chatgpt` 使用 GPT-5.6 或后续模型生成的 Insight 才能进入正式数据；
- 聚合程序只重新构建受当前正式资产决定的确定性结果；
- 失败运行不推进基线，也不替换当前公开版本。

## 2. 执行者和职责

| 执行者 | 负责 | 不负责 |
| --- | --- | --- |
| Python 程序 | 同步、解析、清洗、身份、差异、Schema、证据校验、统计、DuckDB / Parquet、发布 | 理解产品意义、自由推断用户问题 |
| 本地 ChatGPT / Codex | 阅读上游原文、官网、README、官方文档；形成问题、用户、机制、差异、限制和证据 | 扫描全库决定任务、计算全局数量、修改正式数据库或发布 |
| 项目 Owner | 初始化基线、处理冲突和复核、检查日报、决定提交与部署 | 逐条重复执行可确定性自动化的计算 |
| Web 应用 | 消费版本化浏览器数据，提供搜索、项目详情、趋势、图谱、报告和方法页 | 在浏览器中临时计算正式统计口径 |

这条边界可以概括为：

> ChatGPT 负责理解，程序负责计算，Owner 负责例外与发布责任，产品负责呈现。

### 稳定生产节奏

| 频率 | 程序工作 | LLM 工作 | 持久化结果 |
| --- | --- | --- | --- |
| 每日检查 | revision、内容哈希、解析、身份和变化检测 | 只研究新增、实质变化或 Owner 指定项目 | 真实变化的 Raw / Core / Project Insight |
| 每周 | 冻结当前总体、周度、趋势和图表数据 | 基于同一 Analytics Run 解释业务与技术信号 | Weekly Analytics + Weekly Report；必要时 Trend Report |
| 每月 | 冻结月度、对照窗口、趋势和图表数据 | 基于冻结统计生成业务、社会与技术解释 | Monthly Analytics + Monthly Report；必要时 Trend Report |
| 正式上线 | 校验依赖和公开字段 | 不在发布步骤运行 LLM | 轻量 Web Release；Serving Bundle 仅用于部署与短期回滚 |

周报、月报和趋势报告都包含程序计算的指标与图表数据，以及保留 Agent / Model / Prompt /
Evidence Map 的 LLM Narrative。LLM 不重算数字。

### 分析去重与审计不变量

所有受支持的入口都先由程序生成 Analysis Job，并在创建任务、Agent 开始和正式发布三个
阶段检查重复。可复用结果必须同时满足：项目 ID 相同、来源输入指纹未变化、模型与质量
策略合格。DeepSeek、GPT-5、证明不完整或已过期的结果不算当前有效分析。

| 记录 | 路径 | 回答的问题 |
| --- | --- | --- |
| 任务声明 | `data/runs/{run_id}/jobs/*/{job_id}/analysis-job.json` | 为什么、何时、通过什么入口请求分析 |
| 尝试账本 | 同一 Job 下的 `research-attempts.json` | 何时开始/结束、是否失败或重试 |
| Agent 证明 | Job 输出与正式资产中的 `agent-run.json` | 哪个 Agent、精确 LLM model、执行界面、推理强度和 Prompt 执行 |
| 正式执行记录 | `data/analysis-artifacts/{project_id}/{analysis_id}/analysis-execution.json` | 触发方式、模型、完成时间和结果文件 |

`Status` 会生成 `data/owner/analysis-history.json` 和 `analysis-history.csv`，供 Owner
按项目查看分析时间、触发方式、Agent、模型和结果文件。

### 当前推荐的手动交付路径

本阶段不以历史覆盖率为验收目标。一次手动交付使用：

```powershell
.\scripts\cid-insights.ps1 -Phase Status
.\scripts\cid-insights.ps1 -Phase Analyze -RunId backfill-2026-07-30-01 `
  -Limit 8 -ExecuteAgent
.\scripts\cid-insights.ps1 -Phase Finalize -RunId backfill-2026-07-30-01
.\scripts\cid-insights.ps1 -Phase Verify
.\scripts\cid-insights.ps1 -Phase Preview
```

指定项目时将 `-Limit 8` 改为 `-ProjectId project-abc,project-def`。省略
`-ExecuteAgent` 可改由 ChatGPT Desktop Session 执行。macOS / Linux 使用
`scripts/cid-insights.sh`，Windows CMD 使用 `scripts\cid-insights.bat`；参数语义一致。
完整触发方式见 Step 2。

## 3. 一次性准备

在仓库根目录执行：

```powershell
uv sync --extra dev --locked
npm --prefix apps/web ci
uv run python -m cid_insights export-schemas
```

首次接入上游时，由 Owner 明确建立一次增量起点：

```powershell
uv run python -m cid_insights bootstrap-baseline
```

该命令不会创建数千个历史 Agent 任务。历史项目覆盖使用单独、有界的
`prepare-backfill`，不得混入每日新增链路。

### 本地 ChatGPT 定时任务（当前暂停）

系统已保留以下目标契约，但当前由 Owner 手动跑通和熟悉流程，Scheduled task 不应处于
`ACTIVE`：

- 任务 ID：`cid-insights`；
- 执行环境：本地项目，目录选择本仓库；
- 运行时间：每天 01:00（Asia/Shanghai）；
- 执行模型：`gpt-5.6-sol`，推理强度 `medium`；
- 通知策略：只通知失败运行；
- Prompt 使用
  [`prompts/daily-production.md`](../../prompts/daily-production.md)；
- 机器需要保持开机，桌面应用需要保持运行，项目路径需要可访问；
- 先手动试跑 Prompt，并人工检查最初几次结果；
- 使用完成任务所需的最小文件与网络权限。

ChatGPT 网页端的任务不能直接使用本机文件夹；本项目的日常研究必须选择桌面应用中的
本地项目。Scheduled task 的官方能力边界见
[OpenAI Scheduled tasks](https://learn.chatgpt.com/docs/automations.md)。

仓库日程配置位于
[`config/schedules/daily.json`](../../config/schedules/daily.json)。它是可审计、可评审的
期望运行契约；真正的触发器仍由 ChatGPT 桌面应用管理，不由 GitHub Actions 代替。
恢复自动化前，必须同时检查桌面任务与仓库配置，避免二者漂移。
配置中的模型代表任务宿主的预设；每次研究产物的 `agent-run.json` 仍必须记录该次运行
实际报告的模型标识，不能机械复制配置值或在宿主未提供时猜测。

## 4. 日常流程

### Step 0：增量与恢复预检

**做什么**

判断是否应该新建今天的运行，还是继续昨天未完成的研究、复核或发布。

**如何做**

`inspect-production-readiness` 是恢复无人值守运行前的严格门禁。它先验证当前目录确实是
仓库根、工作区没有未提交且未被 Git
忽略的修改、
增量来源基线存在，以及来源、身份、链接健康、质量、Taxonomy 和日程配置能够解析。已有
链接健康与身份审计状态还必须与当前来源基线兼容。它还会从日程声明定位 Codex Desktop
实际 `automation.toml`，在恢复自动化时核对任务已启用、每天 01:00、实际模型满足
GPT-5.6 门槛、推理
强度、通知策略、本地执行环境、具体 Codex 项目、唯一项目目录和仓库 Prompt 引用。它只读
检查，不会静默修复任务配置或重建损坏状态。Scheduled task 暂停期间，
`automation_inactive` 和 `safe_to_start=false` 是预期结果；手动流程仍需处理报告中的其他
问题。

随后 `inspect-runs` 对照 `run-state.json` 和真实任务目录，重新计算 pending、approved、
review required 与 rejected 数量。恢复动作只由 pending 任务决定，但研究生命周期统计会
继续读取 completed、review queue 和 rejected 中的账本，因此总尝试、失败、中断、发生
重试的 Job 和 Owner 授权不会在任务移动后消失。它不会修改任何运行。

**如何启动**

```powershell
# 当前手动运行：检查队列与状态
.\scripts\cid-insights.ps1 -Phase Inspect
.\scripts\cid-insights.ps1 -Phase Status

# 仅在准备恢复无人值守任务时执行严格门禁
.\scripts\cid-insights.ps1 -Phase Preflight
```

当巡检报告 `review`，或 Owner 需要集中查看异常任务时，生成本地只读工作台：

```powershell
.\scripts\cid-insights.ps1 -Phase Review
```

打开 `data/owner/review-workspace.html`。页面从真实 `review-queue` 与
`jobs/failed` 读取项目、Agent / Model、置信度、证据覆盖、校验原因、本地文件路径和
精确恢复命令；pending 研究任务不会被误列为人工复核。该文件仅供本机使用，受 Git 忽略，
不进入 Serving、README 或公开网站，也不包含 Evidence 摘录、失败尝试消息或人工备注。

无人值守模式只有预检输出 `safe_to_start=true`，且运行巡检输出
`safe_to_start_daily_run=true`，才能新建日常运行。当前手动模式应先确认 Git 工作区、
来源基线和关键配置无异常，再要求运行巡检输出 `safe_to_start_daily_run=true`；不得把
预期的 `automation_inactive` 延伸为对其他问题的豁免。`selected_active_run_id`
表示需要先恢复的日常来源运行；`selected_maintenance_run_id` 表示日常运行完成后应恢复的
人工复核或历史回填运行。维护运行不会阻止新的日常同步。出现
`operator_attention_required=true` 时保留现场，不手工改写状态文件。

### Step 1：程序清洗、格式化和生成增量任务

**做什么**

1. 固定上游 Git revision 和原始文件；
2. 解析普通用户、程序员、游戏和历史板面；
3. 规范化项目名称、URL、开发者、状态和收录日期；
4. 应用可撤销的项目身份决策；
5. 与最近成功快照比较；
6. 生成变化事件、质量问题、链接健康结果和 Analysis Job。

**技术与结果**

- Python + Pydantic；
- URL 和项目身份使用确定性规则；
- `prepared-summary.json` 同时记录当前、基线、新增和已解决解析错误；没有基线时差异字段
  为 `null`；
- 原始与格式化快照保存在 `data/runs/{run_id}/input` 和 `parsed`；
- 每个待研究项目拥有独立的
  `jobs/pending/{job_id}/analysis-job.json`；
- 无变化时生成 0 个 Agent 任务，但运行仍可继续完成发布与基线推进。

**如何启动**

```powershell
.\scripts\cid-insights.ps1 `
  -Phase Prepare `
  -RunId 2026-07-29
```

脚本先执行只读巡检、检查增量基线，再调用 `prepare-run`。业务规则仍在 Python
CLI 中，PowerShell 只提供 Owner 入口，不复制解析和变化逻辑。固定本次来源后，脚本立即
再巡检一次；新出现的 `repair`、`review` 或全局 operator issue 会在任何 Agent 研究前
阻断。

如果巡检出现 `new_source_parse_errors`，先查看
`data/runs/{run_id}/quality/parse-issues.json`，确认新增错误是否意味着项目记录没有
进入结构化数据。该问题会显式提醒 Owner，但在其余 Analysis Job 完整时不自动阻塞
ChatGPT 研究；这样可隔离单条上游异常，同时不让已知历史错误掩盖新的格式回归。
上游条目存在、但 Markdown 项目链接为空时，程序以 `missing_project_url` 警告保留原文，
并把它计入“未结构化项目项”；这不是解析器格式回归，也不会通过开发者主页或猜测 URL
制造项目身份。Owner 应优先推动上游补充可验证入口，补齐前不为该条目创建 Insight 任务。

`quality/identity/review.json` 会列出每一组同 URL 身份冲突及其完整来源记录。指标中的
“已识别冲突”是审计总量，“待裁决冲突”才是 Owner 的处理队列。确认是域名易主、多个
项目误填同一主页等情况时，在 `config/identity/project-decisions.json` 新增
`source_record_decisions`；不要修改原始 Source Record，也不要在解析器中加入域名特例。
裁决需要记录固定 revision 的上游证据、理由、执行者和时间。重新执行 Prepare 后，程序
会确定性拆分身份，并为新增的正式项目身份生成 Insight 任务。“需更新的来源身份裁决”
大于 0 表示来源记录集合已变化，旧裁决不再完整匹配；应重新复核，而不是让新增记录静默
继承旧身份。程序不会应用该裁决中的任何部分，`inspect-runs` 会返回
`stale_source_identity_decisions` 和 `repair`，在 Owner 更新或撤销裁决前阻断研究与发布。

### Step 2：本地 ChatGPT 增量研究单个项目

**做什么**

ChatGPT 只读取本次运行的 pending Job，访问上游记录、官网、官方 GitHub README 和
官方文档，为每个项目生成：

```text
project-analysis.json
project-brief.md
evidence.json
source-snapshots.json
source-snapshots/*
agent-run.json
```

新任务使用 Project Analysis 2.1，同时输出业务/产品、商业模式和技术实现视角。结果解释
用户价值、产品机制、商业化状态、成本与规模信号、架构、数据与 AI、部署和技术约束。
事实必须绑定可复现来源；推断必须显式标记。

**如何做**

- `analysis-job.json` 限定任务，Agent 不自行扫描全库；
- [`prompts/project-insight.md`](../../prompts/project-insight.md) 定义研究与证据规范；
- Agent 只写当前 Job 的 `output/`；每个项目独立失败、重试和留存现场；
- 日常额度默认 8 个项目，新增与变化优先，剩余额度用于复核或历史回填；
- `agent-run.json` 记录实际 Agent、模型、执行界面、推理强度、Prompt 和 UTC 时间；
- 当前标准为 `gpt-5.6-sol` / `medium`。DeepSeek、GPT-5、未知模型或缺少运行证明的结果
  不进入正式聚合；
- 完成后由程序校验 Schema、证据、快照和 Taxonomy。Agent 不能自行修改 Taxonomy。

**如何启动**

LLM 分析由两个独立维度确定：先选择任务，再选择由哪个界面执行 Agent。

任务选择方式：

| 方式 | 控制面入口 | 用途 |
| --- | --- | --- |
| 每日增量 | 当前使用 `Research -RunId <run_id>`；恢复后可由 Scheduled task 触发 | 处理 Step 1 发现的新增和实质变化项目 |
| 指定项目 | `Analyze -RunId <run_id> -ProjectId <id...>` | 研究一个或多个明确项目 |
| 接下来 N 个 | `Analyze -RunId <run_id> -Limit <N>` | 按确定性覆盖队列补齐历史项目 |

LLM 执行方式：

| 执行方式 | 操作 | Prompt | 记录值 |
| --- | --- | --- | --- |
| Codex CLI | 控制命令增加 `-ExecuteAgent` | `prompts/project-insight-run.md` 生成的运行 Prompt | `codex_cli` |
| ChatGPT Desktop Session | 省略 `-ExecuteAgent`，执行 `data/owner/analysis-run-request.md` | 与 CLI 相同的运行 Prompt | `chatgpt_desktop_session` |
| ChatGPT Desktop Scheduled task | 当前暂停；流程验收后启用本地日程 | `prompts/daily-production.md` 调度，单项目遵循 `prompts/project-insight.md` | `chatgpt_desktop_scheduled_task` |

手动命令：

```powershell
# 指定项目
.\scripts\cid-insights.ps1 -Phase Analyze -RunId analysis-selected-2026-07-30 `
  -ProjectId project-abc,project-def -ExecuteAgent

# 接下来 8 个未完成项目
.\scripts\cid-insights.ps1 -Phase Analyze -RunId backfill-2026-07-30-01 `
  -Limit 8 -ExecuteAgent

# CLI 连续执行 10 批，每批 8 个；每批完成后自动 Finalize
.\scripts\cid-insights.ps1 -Phase AnalyzeLoop -RunId bulk-2026-07-30 `
  -Limit 8 -BatchCount 10 -ExecuteAgent

# 生成 ChatGPT Desktop 的可循环入口 Prompt
.\scripts\cid-insights.ps1 -Phase DesktopAnalyze -RunId desktop-2026-07-30 `
  -Limit 8 -BatchCount 10
# 然后在 ChatGPT Desktop 中输入：
# 请执行 E:\1-Projects\chinese-independent-developer-insights\data\owner\project-insight-desktop-request.md

# 已有日常增量运行
.\scripts\cid-insights.ps1 -Phase Research -RunId 2026-07-30 -ExecuteAgent
```

三种任务选择方式都先执行程序去重；三种执行方式都使用 `gpt-5.6-sol` / `medium`，并在
`agent-run.json` 与 `analysis-execution.json` 记录实际模型、执行界面、Prompt、时间和
结果文件。CLI 通过 `CID_INSIGHTS_*` 环境变量接收运行路径；Desktop Prompt 只写入一个
绝对工程根目录，工程内路径保持相对。`AnalyzeLoop` 和 Desktop 循环都在每批后执行
Finalize 检查点，遇到复核、修复或未完成任务立即停止，不把大批量工作变成不可恢复长任务。
底层命令、环境变量和失败重试见
[日常生产 Runbook](daily-production-runbook.md)。不要直接写正式分析目录。

### Step 3：程序校验、编译和生成分析结果

**做什么**

1. 校验 Agent 产物的 Schema、身份、证据引用、来源快照、taxonomy 和 Markdown/JSON
   一致性；
2. 校验执行者和模型是否满足 `config/quality/defaults.json` 的分析来源门槛；
3. 将任务分流为 approved、review required、rejected 或 pending；
4. 只晋级 approved 资产；
5. 构建 Canonical、Enriched、Metrics 和 Insight Candidate；
6. 生成 DuckDB / Parquet 分析快照并执行 SQL 对账；
7. 生成不可变 Serving 版本、浏览器最小数据和原子 current 指针；
8. 生成可通过认证 API 提交的 Raw、Normalized、Project Insight、Analytics、Report 和
   Web Release 资产；本地编译不连接 MySQL。

这里的“编译”是确定性数据编译，不调用 LLM 计算项目数、占比、排序或趋势。

**如何启动**

```powershell
.\scripts\cid-insights.ps1 `
  -Phase Finalize `
  -RunId 2026-07-29
```

脚本先巡检目标运行。`wait` 表示 Agent 仍可能写入 `output/`，此时不执行
`process-run`，也不读取、移动或发布任务文件；`review` 和 `repair` 同样在任何处理写入前
阻断。其余状态才执行确定性处理，再根据新的巡检结果：

- `publish`：日常来源运行调用 `publish-run`；人工复核和历史回填运行调用
  `publish-approved`；
- `research`：保留 pending，等待下次 ChatGPT 继续；如果这是人工复核或历史回填运行，
  且已经产生 approved 结果，则先调用 `publish-approved` 增量发布这些正式资产；
- `wait`：研究状态在两次巡检间发生变化，停止本次 Finalize，不发布；
- `review`：停止，交给 Owner；
- `repair`：停止并保留现场。

`publish-approved` 始终不推进来源、链接健康或身份审计基线。它只把本次已经通过
确定性校验的项目资产晋级，并以当前成功来源基线重新生成 DuckDB / Parquet、Serving、
网页数据和 README 摘要。存在未研究 Job 时，运行保持 `partial`，下次继续；全部 Job
解决后，维护运行由同一个命令收口为 `completed`，但来源基线仍保持不变。重复执行得到
相同数据版本。维护型发布必须同时找到与当前来源基线匹配的链接健康快照和身份复核结果；
路径缺失、版本不匹配或输入不兼容时会在晋级分析资产和写入发布指针之前失败，不能静默
生成质量覆盖归零的新版本。`publish-run` 只接受日常来源运行，并且只有完整解决本批次
任务后才推进来源基线；把维护运行传给它会被程序拒绝。

人工复核前可执行 `Review` 生成本地只读索引。修正任务文件后使用页面给出的
`resume-review` 命令记录说明，再重新执行 `Finalize`。工作台不提供直接批准按钮，
不得通过编辑状态文件绕过质量门禁。

**RDS 维护入口**

首次部署或 Migration 变化后，在 ECS 或数据库维护主机执行：

```powershell
.\scripts\cid-insights.ps1 -Phase DatabaseMigrate
```

启动 API 后，首次装载当前已校验数据使用正式提交 API；状态检查仍由维护账号执行：

```powershell
.\scripts\cid-insights.ps1 -Phase SubmitCurrent
.\scripts\cid-insights.ps1 -Phase DatabaseStatus
```

`DatabaseMigrate` 只建表，`SubmitCurrent` 与日常发布都使用认证 API。只有 API 和 Migration
环境配置 `CID_MYSQL_DSN`；本地 ChatGPT / Codex 不配置数据库账号。完整配置、安全边界见
[RDS 数据存储](../data/rds-storage.md)。

### Step 3.5：用剩余额度持续补齐历史 Insight

**做什么**

日常来源运行成功完成后，自动任务使用当天尚未消耗的研究额度恢复人工复核或历史回填；
没有未完成维护运行时，再创建最多一个新的有界回填。这样每日新增不会被历史数据阻塞，
历史覆盖也不会因为无人手工建批次而永久停滞。

**如何做**

1. `inspect-runs --active-only` 分别选择日常运行和维护运行；
2. 人工复核运行优先于普通回填，同类运行优先恢复最早未完成者；
3. `inspect-coverage` 按当前质量策略和最新来源输入计算正式覆盖、旧模型无效资产、过期
   分析、活动队列与未排队项目，并将正式 Agent Run 的观测耗时转换为当前额度与多个目标
   周期的容量情景；
4. 只有没有未完成维护运行且仍有未覆盖项目时，按 `trend_balanced` 创建有界回填：
   优先补齐两个趋势窗口内欠覆盖的 30 天分段，达到门槛后自动退回稳定全局抽样；
5. 已完成运行中的旧 Job 不再占用队列；DeepSeek、GPT-5、其他不满足当前模型门槛的资产，
   以及输入指纹不再匹配当前项目记录的过期分析，都视为未覆盖；
6. 维护运行中的 approved 结果不等待同批次全部研究完成：`publish-approved` 会在保留
   pending 和 `partial` 状态的同时更新正式分析、指标、README 摘要和网页数据；
7. 维护运行最终全部解决后仍由 `publish-approved` 收口为 `completed`；结果始终基于
   当前成功来源基线，且不会推进来源、链接健康或身份审计基线。

**如何启动**

当前由 Owner 手工执行；恢复 Scheduled task 后才由日常循环使用剩余额度自动处理：

```powershell
.\scripts\cid-insights.ps1 `
  -Phase Backfill `
  -RunId 2026-07-29
```

默认额度来自 `config/schedules/daily.json.research_budget_per_cycle`。Owner 需要做一次
有界容量试验时可以显式传入 `-Limit`，但这不会修改日程配置或后续自动任务。该入口会先
检查日常与维护运行，再按当前模型策略计算剩余覆盖，不会创建重复队列。检查完整覆盖状态：

```powershell
uv run python -m cid_insights inspect-coverage
```

输出中的 `remaining_project_count` 包括已经排队和尚未排队、但仍缺少合格正式 Insight 的
项目；`minimum_full_budget_cycle_count` 是按当前每轮研究额度向上取整的理论下限。它假设
每轮额度全部成功用于研究，不考虑未来新增、人工复核、失败重试、停机或日常任务挤占，不能
当作完成日期承诺。

`duration_sample_count` 与 `median_analysis_duration_seconds` 只统计符合当前模型策略、
输入仍然新鲜的正式 Agent Run；`estimated_minutes_per_configured_cycle` 表示当前统一额度
对应的观测研究时间；`capacity_scenarios` 给出在日程配置的不同目标天数内完成当前剩余覆盖
所需的最低日吞吐和估算研究时间。该估算包含研究与编辑墙钟时间，不代表模型计费时长；宿主
没有提供 token 或费用时，程序明确留空，不从耗时反推成本。Owner 应结合复核率、失败率、
新增项目量和可承担的本地任务时长调整 `config/schedules/daily.json`，而不是在 Prompt、
脚本和文档中分别修改固定数字。

### Step 3.6：宏观数据与趋势 Insight

**做什么**

Python 完成统计后，Macro Agent 只读取冻结的 `analytics.json`、`overview.json` 和
`reports.json`，从业务/产品/商业、社会需求、技术实现/技术栈和跨视角四个层面解释整体
结构与变化。Agent 不重新计算；每个 Claim 必须绑定 Metric、Matrix 或 Insight Candidate
的 ID、字段路径和精确值。

**如何启动**

```powershell
# 1. 由当前 Serving 版本创建幂等任务
.\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType weekly

# 2a. CLI：使用上一步输出的 Macro Job ID
.\scripts\cid-insights.ps1 -Phase MacroResearch `
  -RunId macro-job-<id> -ExecuteAgent

# 2b. Desktop：省略 -ExecuteAgent 生成入口 Prompt，然后在 Desktop 中输入：
.\scripts\cid-insights.ps1 -Phase MacroResearch -RunId macro-job-<id>
# 请执行 E:\1-Projects\chinese-independent-developer-insights\data\owner\macro-insight-request.md

# 3. 校验引用并固化不可变报告（仍为 needs_review）
.\scripts\cid-insights.ps1 -Phase MacroFinalize -RunId macro-job-<id>

# 4. Owner 阅读报告与证据后，记录不可变批准决定
.\scripts\cid-insights.ps1 -Phase MacroApprove `
  -RunId macro-report-<id> -Reviewer "Perrin" `
  -ReviewNote "已核对冻结指标、代表项目和限制。"
```

`monthly`、`quarterly` 同理。专题报告使用 `-ReportType topic -Topic "<主题>"
-PeriodStart YYYY-MM-DD -PeriodEnd YYYY-MM-DD`。省略 `-ExecuteAgent` 时，在 ChatGPT
Desktop 执行 `data/owner/macro-insight-request.md`。两种界面复用
`prompts/macro-insight-run.md` 与 `prompts/macro-insight.md`，实际模型固定记录在
`agent-run.json`；当前标准是 `gpt-5.6-sol` / `medium`。

输出先进入 `data/macro-runs/{macro_job_id}/output/`，程序校验后固化到
`data/macro-insights/{report_id}/`。Agent 原始报告始终保持 `needs_review`；`MacroApprove`
另写不可变 `owner-review.json`，不覆盖 Agent 产物。Report 上传与 Web Release 都强制要求
该文件与当前报告 Bundle 哈希一致且决定为 `approved`。

### Step 3.7：把本地结果提交到线上

线上 API 不运行 LLM。Project Insight 与 Macro Insight 在本地完成并通过确定性校验后
分别提交。Analytics 必须先于引用它的 Report，Web Release 最后切换 current projection。

```powershell
$env:CID_API_BASE_URL = "https://api.cid.example.com"
$env:CID_API_WRITE_TOKEN = "<secret>"

# 上游原始数据与规范化结果
.\scripts\cid-insights-upload.ps1 capture-source

# 单项目 Insight
.\scripts\cid-insights-upload.ps1 project-insight `
  data\analysis-artifacts\<project-id>\<analysis-id>

# 当前总体统计
.\scripts\cid-insights-upload.ps1 analytics `
  data\serving\<data-version>\manifest.json -RunType current

# 周期统计；日期必须与 Report Job 一致
.\scripts\cid-insights-upload.ps1 analytics `
  data\serving\<data-version>\manifest.json `
  -RunType weekly -PeriodStart 2026-07-27 -PeriodEnd 2026-08-02

# Owner 批准后的报告，绑定上述周期 Analytics Run
.\scripts\cid-insights-upload.ps1 report `
  data\macro-insights\<report-id> `
  -AnalyticsRunId analytics-weekly-2026-07-27-2026-08-02-<data-version>

# 最后切换 current Web Release
.\scripts\cid-insights-upload.ps1 web-release `
  data\serving\<data-version>\manifest.json `
  -AnalyticsRunId analytics-<data-version> -ReportId <report-id>
```

正常情况下，完整编译后使用一条控制面命令：

```powershell
.\scripts\cid-insights.ps1 -Phase PublishOnline
```

它只发现具有有效 Owner 批准记录的报告，按
`current Analytics → 各周期 Analytics → approved Reports → Web Release` 排序提交；
重复运行复用稳定资源 ID 和幂等键。

默认以 Snapshot ID、Analysis ID、Data Version 或 Report ID 作为幂等键。重复提交相同内容
不会产生重复数据；稳定 ID 或幂等键对应不同内容时必须失败。

**上传故障定位**

| 结果 | 首先检查 | 对应实现 |
| --- | --- | --- |
| 本地文件读取或校验失败 | Artifact 路径、manifest、字节数和 SHA-256 | `submission_artifacts.py` / `contracts.py` |
| `401` | `CID_API_WRITE_TOKEN` 与服务端 Token 是否一致 | `dependencies.py` |
| `409` | 幂等键是否被不同内容复用 | `store.py` / `ops_api_submissions` |
| `413` | API 与反向代理请求体上限 | `CID_API_MAX_UPLOAD_BYTES` / ECS 代理 |
| `422` | Schema、模型来源或前置资源是否满足 | `contracts.py` / RDS 依赖顺序 |
| `503` | API 配置、RDS 连接和 Migration 状态 | `dependencies.py` / `store.py` |

排障时不得把完整请求体、Bearer Token 或未公开分析内容写入日志。网络重试继续使用原
`Idempotency-Key`；只有确认输入内容已经变化时才创建新键。

生产上游同步由 ECS cron 调用同一确定性入口，不使用 GitHub Actions。即使 API 和同步脚本
运行在同一台 ECS，也继续通过 API 提交，保证认证、Schema、幂等回执和审计只有一个写入
边界。

首次部署：

```sh
# 由 cid-insights 服务账号读取；不要写入仓库
sudo install -d -m 750 -o cid-insights -g cid-insights /etc/cid-insights
sudo install -m 600 -o cid-insights -g cid-insights \
  /dev/null /etc/cid-insights/sync-upstream.env

# 编辑为实际值；同机 API 优先使用 loopback，避免绕行公网
sudoedit /etc/cid-insights/sync-upstream.env
# CID_API_BASE_URL=http://127.0.0.1:8080
# CID_API_WRITE_TOKEN=<至少 32 字符的独立同步令牌>

# 安装定时任务前，先以生产服务账号手动验收
sudo -u cid-insights \
  /opt/cid-insights/scripts/cid-insights-sync-upstream.sh
```

验收后将以下内容安装到 `cid-insights` 服务账号的 crontab；示例每天北京时间 02:15
执行一次：

```cron
CRON_TZ=Asia/Shanghai
PATH=/usr/local/bin:/usr/bin:/bin
15 2 * * * /opt/cid-insights/scripts/cid-insights-sync-upstream.sh >> /var/log/cid-insights/upstream-sync.log 2>&1
```

部署时应预先创建日志目录并配置 `logrotate`。脚本默认使用
`.cid-runs/upstream-sync.lock` 非阻塞加锁；上一次仍在运行时，本次任务安全跳过。cron
只负责原始和规范化数据同步，不执行本地 ChatGPT Project / Macro Insight。

### Step 4：README 与网页呈现

**README**

README 面向第一次进入仓库的人，展示项目定位、当前真实数据摘要、分析覆盖、质量边界和
主要入口。`render-readme-summary` 先验证当前浏览器 Serving manifest、全部文件校验和
和跨 Payload 数据版本，再从 Overview、Analytics、Reports、分析健康、数据健康和版本
历史确定性生成摘要。它只替换下面两个注释之间的区块，不接触其他人工维护内容：

```text
<!-- cid-insights:summary:start -->
<!-- cid-insights:summary:end -->
```

`Finalize` 成功发布后会自动执行：

```powershell
uv run python -m cid_insights render-readme-summary
uv run python -m cid_insights render-owner-status
npm --prefix apps/web run capture:previews
```

第二个命令同步 `docs/planning/current-state.md` 中的受控公开数据区块。CI 和 `Verify`
使用 `--check` 检测摘要漂移，并使用 `test:previews` 检测预览的数据版本、来源、模型、
尺寸和文件哈希漂移。ChatGPT 不计算或自由改写这些区块内数字；区块外的定位、设计和运行
说明仍由 Owner 维护。活动运行、维护队列和剩余覆盖是本地实时状态，只通过
`inspect-runs` 与 `inspect-coverage` 查看，不复制到持久文档。

**网页**

生产网页通过 FastAPI 读取 RDS 中的 current Web projection。本地未配置
`VITE_CID_API_BASE_URL` 时，从 `apps/web/public/data/current.json` 读取回退快照。页面展示：

- Overview：最近重点、基础盘点和已达门槛的观察；
- Discover / Projects / Project：新增项目、搜索筛选、项目级 Insight 和证据；
- Trends / Landscape：确定性趋势候选与交叉矩阵；
- Reports：审核样本报告；
- Methodology：数据健康、Agent 生产健康和跨版本数据资产成熟度。

项目卡片显示执行 Agent / 模型；项目详情的“分析版本”同时显示 Agent、LLM 模型、
Prompt、Schema、Taxonomy 和完成时间。用户不需要读取内部运行目录就能判断结论由哪个
模型版本生成。

**本地前后端预览**

```powershell
$env:CID_MYSQL_DSN = "mysql://cid_writer:<secret>@<rds-private-host>:3306/cid_insights"
$env:CID_API_WRITE_TOKEN = "<secret>"
npm run dev:api

# 另一个终端
$env:VITE_CID_API_BASE_URL = "http://127.0.0.1:8080"
.\scripts\cid-insights.ps1 -Phase Preview
```

仅检查前端和本地 Serving 快照时，可以省略 API 环境变量并直接启动 `Preview`。

**发布选择**

| 方式 | 当前用途 | 启动方式 |
| --- | --- | --- |
| 本地 Vite | 开发、Owner 验收 | `-Phase Preview` |
| 个人博客子域名 | 正式公开 Web 产品 | 部署独立 `apps/web/dist`，通过 API 读取数据 |
| 静态主机 / CDN | Vue 前端承载 | 不保存生产数据库凭据 |
| ECS | FastAPI 后端 | HTTPS 接口，通过 VPC 私网访问 RDS |

私有仓库保存完整代码、Prompt 和分析数据。公开成果仓库位于
`public/chinese-independent-developer-insights` submodule，只发布成果摘要、产品截图和
网站入口，不能作为生产数据库或构建源。公开内容在子模块中独立提交和推送后，再由私有
仓库记录新的 submodule commit pointer。GitHub Actions 只负责代码质量和可选静态部署；
ECS cron 负责上游原始与规范化数据同步；二者都不负责本地 ChatGPT 研究。

### Step 5：Owner 复核、验证、提交与回滚

**每天检查**

- 是否有 review queue、rejected 或 operator issue；
- Analysis Job 数、完成数、待处理数和失败数；
- 当前 source revision 与 data version；
- 分析覆盖、声明证据覆盖、链接检查覆盖和异常；
- 所有正式分析的 Agent / 模型标识是否存在且达到 GPT-5.6 门槛；
- 代表性项目的语义回归是否通过；待 Owner 批准的回归样本是否已经逐项阅读证据；
- `render-readme-summary --check` 是否确认 README 与当前发布一致；
- 本地网页的首页、项目详情、趋势和方法页是否正常。

**一键验证**

```powershell
.\scripts\cid-insights.ps1 -Phase Verify
```

该入口先检查 README / Owner 状态与当前发布一致，并执行代表性项目语义回归；随后运行
Python lint/format check、全部 pytest、Web 单元测试、产品预览一致性、类型检查、构建和
Playwright 桌面/移动端/axe 回归。

语义回归可单独执行：

```powershell
uv run python -m cid_insights check-semantic-regression
```

输出会分别列出 `human_reviewed_count` 与 `agent_curated_count`。Owner 只有在逐项阅读正式
Analysis Artifact、Evidence 和来源快照后，才把
`config/quality/semantic-regression.json` 对应样本的 `owner_approval` 改为 `approved`；
这一步是明确的人类质量基线，不由 Agent 自动代签。

**Git**

日常生产只向私有仓库提交新的正式 Analysis Artifact、浏览器 Serving 数据，以及确定性
生成的 README 和 Owner 状态摘要。`data/runs`、`data/current`、`data/serving`、
`data/analytical`、缓存和构建产物不提交。推荐提交信息：

```text
data: publish CID Insights daily update YYYY-MM-DD
```

**回滚**

Serving 版本不可变。发布失败不会移动 current 指针；已发布版本出现问题时，Owner 把
current 指针切回上一稳定版本并记录原因，不删除失败批次。方法页的版本历史用于比较数据
生产成熟度和确认回滚目标，不应解释成独立开发者生态趋势。

浏览器公开目录只保留 `current.json` 指向的可部署数据包；发布器在新版本完整校验并切换
指针后自动清理旧包。紧凑版本历史仍保存在当前数据包中，完整文件可通过 Git 恢复。不要
把 `apps/web/public/data` 当作长期对象存储或依赖旧目录做线上回滚。

## 5. 运行状态速查

查看当前恢复队列使用 `inspect-runs --active-only`；审计最近完成运行的研究尝试和失败历史
时去掉 `--active-only`：

```powershell
uv run python -m cid_insights inspect-runs --limit 20
```

每个运行同时报告 `research_attempt_count`、`failed_research_attempt_count`、
`interrupted_research_attempt_count`、`retried_research_job_count` 和
`retry_authorization_count`。这些是执行生命周期指标；正式成功资产的模型、Prompt、耗时、
证据、用量遥测和人工修正仍由网页方法页的 `analysis-health.json` 提供。

| 状态 / 建议动作 | Owner 应做什么 |
| --- | --- |
| `safe_to_start_daily_run=true` | 可以执行 `Prepare`；维护运行不阻塞日常同步 |
| `selected_active_run_id` | 优先恢复日常来源运行 |
| `selected_maintenance_run_id` | 日常完成后恢复人工复核或历史回填 |
| `research` | 让本地 ChatGPT 继续同一运行 |
| `wait` | 已有未超时研究尝试在执行；不并发启动、不重复消耗额度 |
| `process` | 执行 `Finalize` |
| `review` | 执行 `Review`，按本地工作台定位文件，修订后 `resume-review` |
| `publish` | `Finalize` 会自动发布 |
| `repair` | 停止自动化，按 `issues` 修复状态或文件 |
| `research_retry_limit_reached` | 审阅尝试账本和归档输出；只有故障原因改变后才显式授权一次重试 |
| `new_source_parse_errors` | 检查本次新增解析错误及缺失记录；其余研究任务可以继续 |
| `stale_source_identity_decisions` | 旧裁决与当前完整冲突组不匹配；重新复核身份策略后重建运行 |
| 维护运行 `partial` 且有 approved | `Finalize` 增量发布 approved，保留 pending 和来源基线 |
| 维护运行全部解决且为 `publish` | `Finalize` 完成维护运行，保留当前来源基线 |
| 日常运行 `partial` 且只有 pending | 正常增量积压，不推进来源基线 |
| completed | 检查发布摘要、网页与 Git 变化 |

## 6. 文件和结果去哪里

| 内容 | 路径 | 是否提交 Git |
| --- | --- | --- |
| 运行现场 | `data/runs/{run_id}` | 否 |
| Owner 本地复核工作台 | `data/owner/review-workspace.html` | 否 |
| Owner 分析历史索引 | `data/owner/analysis-history.{json,csv}` | 否 |
| 最近成功增量基线 | `data/current` | 否 |
| 正式项目分析资产 | `data/analysis-artifacts/{project_id}` | 是，仅私有仓库 |
| 作废分析审计记录 | `data/quarantine/analysis-artifacts/{project_id}` | 是，仅私有仓库 |
| 完整 Serving | `data/serving/{data_version}` | 否 |
| DuckDB / Parquet | `data/analytical/{data_version}` | 否 |
| 生产持久化数据 | 阿里云 RDS MySQL 的 Raw / Core / Insight / Analytics / Report / Web Release | 否，由程序同步 |
| 浏览器发布数据 | `apps/web/public/data/{data_version}` | 是，仅私有仓库；部署后公开 |
| Web 构建 | `apps/web/dist` | 否 |
| 稳定配置与 Prompt | `config`、`prompts` | 是 |

## 7. 推荐节奏

| 周期 | 自动 / 人工 | 结果 |
| --- | --- | --- |
| 每日（当前手动） | Owner 触发程序和本地 ChatGPT | 新增/变化项目 Insight、当前数据版本 |
| 每周 | 程序冻结总体、周度和趋势统计；聚合级 Agent 解释；Owner 审阅 | 周报、图表数据和必要趋势说明 |
| 每月 | 程序冻结月度和对照统计；聚合级 Agent 解释；Owner 审阅 | 月报、业务/社会/技术趋势和必要独立趋势报告 |
| 按需 | Owner | Taxonomy、身份冲突、Prompt、质量策略和部署变更 |
| 有界回填（当前手动） | Owner 触发本地 ChatGPT | 使用本轮剩余研究额度提升历史覆盖，不挤占新增 |

### 历史项目全部覆盖

“所有项目最终至少有一份 GPT-5.6 或后续模型 Insight”是覆盖目标，不等于一次性创建
数千个任务。每天新增链路优先；当前由 Owner 手动决定是否把空闲容量用于有界回填，恢复
Scheduled task 后再自动分配。Owner 可以只读检查：

```powershell
uv run python -m cid_insights inspect-coverage
```

同一个循环的总研究额度是 8，而不是日常 8 个再额外回填 8 个。该额度来自一次真实的
8 项目有界回填：8 项全部通过结构、证据与来源校验，观测中位分析时长约 5.6 分钟，
按顺序执行约 44.7 分钟。重复运行
`prepare-backfill` 会跳过已有合格且输入新鲜的正式资产与活动队列；旧 DeepSeek、GPT-5、
隔离资产和过期分析不计入覆盖，因此会重新入队，直到正式分析覆盖达到项目总数。

## 8. 当前已实现与明确未实现

已实现：

- 四板面同步、格式化、稳定身份与增量变化检测；
- 本地 ChatGPT 可执行的 Scheduled task Prompt；
- 单项目证据化 Analysis Artifact；
- GPT-5.6 最低模型来源门槛和前端逐项目模型标识；
- 任务分流、人工复核审计、幂等恢复与原子发布；
- DuckDB / Parquet、确定性指标、报告、网页和版本历史；
- 阿里云 RDS MySQL Migration、增量 Store、周期资源接口和轻量 Web Release 已实现；
  真实实例联调、备份与恢复演练待完成；
- 受控 README 数据摘要生成、幂等更新和 CI 漂移检查；
- 模型策略感知的覆盖巡检、日常与维护双队列选择、剩余额度自动回填；
- 本地只读 Owner 复核工作台，集中展示真实 review / rejected 队列与恢复命令；
- 代表性项目语义回归集及 Agent 筛选 / Owner 批准状态分离；
- 本地预览、完整验证和可选 GitHub Pages 发布框架；
- 私有生产仓库与公开成果分发的决策边界。

尚未实现：

- 可在浏览器中直接编辑或批准的写入型复核界面；
- RDS 生产实例的创建、网络白名单、密钥注入和真实数据首次同步验收；
- 个人博客子域名与正式部署脚本；
- 公开成果摘要的自动筛选与更新流程；
- 大规模历史项目覆盖；
- 将本地 ChatGPT 研究替换为云端 API 或 GitHub Actions Agent。

这些缺口不应通过文档措辞伪装成已经自动化。Macro Insight 的人工执行、Owner 不可变批准
和 Web 发布门槛已经可用；无人值守的周期调度仍留到流程手动跑通后启用。
