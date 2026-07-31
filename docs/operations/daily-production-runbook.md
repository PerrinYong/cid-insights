# 每日内容生产运行手册

> 存储状态：RDS MySQL 增量资产、周期 Analytics / Report 和轻量 Web Release 已实现。
> Serving Bundle 继续作为本地编译产物和 current Web projection 输入，不按发布版本永久
> 复制到数据库。

> 状态：prepare、确定性审核、恢复、晋级、聚合与前端数据发布可运行。当前暂停本地
> Scheduled task，由 Owner 手动执行并验收完整流程；恢复自动化时使用
> `prompts/daily-production.md`、`gpt-5.6-sol` 和 `medium` 推理强度。

日常操作先查询 [统一任务控制面](control-plane.md)。人类和 Agent 使用相同步骤与脚本；
本 Runbook 只补充失败恢复和底层诊断，不定义第二套入口。

## 1. 运行边界

日常流程由两种执行者协作：

- 确定性程序：准备任务、校验、合并、统计、生成 DuckDB / Parquet 分析快照与
  serving bundle，再由上传客户端经认证 API 提交生产版本；
- Codex / ChatGPT：当前由 Owner 手动触发研究；流程验收后可恢复 Scheduled task。

Agent 只能写入单个任务的 `output/` 目录。它不修改正式数据、不计算全局指标、不发布网站。

## 2. 目标自动化节奏

| 时间（Asia/Shanghai） | 阶段 | 执行者 | 失败处理 |
|---|---|---|---|
| 01:00 | prepare | 程序 | 保留最近成功来源版本 |
| 01:15 | research | Codex / ChatGPT Scheduled | 单项目失败隔离 |
| 02:00 | validate | 程序 | 失败项进入 review queue |
| 02:15 | aggregate | 程序 | 聚合、持久化并 SQL 对账，不合并未通过产物 |
| 02:30 | publication-ready | 程序 | 不影响当前公开版本 |
| 工作日白天 | review | 人工 | 只处理异常和重点案例 |

当前手动执行相同阶段，不受表中时刻约束。目标定时配置见 `config/schedules/daily.json`；
该文件保存未来恢复自动化时的期望运行契约，桌面应用保存真正触发器。
`inspect-production-readiness` 只作为恢复无人值守运行前的门禁，会把实际
`automation.toml` 与该契约确定性对账；任务暂停期间报告 `automation_inactive` 属于预期。
每个 `agent-run.json` 仍必须写入执行宿主在该次运行中报告的实际模型，不能用配置值替代
运行证明。

## 3. Codex / ChatGPT 定时任务（当前暂停）

当前官方能力允许桌面端 Scheduled task 在本地项目目录或隔离 worktree 中运行。需要：

- 机器保持开机；
- ChatGPT 桌面应用保持运行；
- 项目路径在运行时仍可访问；
- 默认沙箱允许读取项目、访问必要的公开网页并写入工作区；
- 在正式启用前先手动测试提示词，并检查最初几次运行。

恢复自动化时使用“独立 scheduled task”，而不是依赖长期聊天上下文。完整生命周期提示词使用
`prompts/daily-production.md`；单项目研究约束仍由
`prompts/project-insight.md` 定义。任务选择当前本地仓库，以便在多次运行间
保留 `data/current` 和未完成运行；开始前必须检查工作树，避免覆盖维护者修改。

参考：[OpenAI Scheduled tasks](https://learn.chatgpt.com/docs/automations.md)。

## 4. 本地框架命令

项目 Owner 的日常入口由一个共享控制面和三个薄系统适配脚本组成。以下是 Windows
PowerShell 形式：

```powershell
.\scripts\cid-insights.ps1 -Phase Preflight
.\scripts\cid-insights.ps1 -Phase Inspect
.\scripts\cid-insights.ps1 -Phase Status
.\scripts\cid-insights.ps1 -Phase Review
.\scripts\cid-insights.ps1 -Phase Prepare -RunId 2026-07-29
.\scripts\cid-insights.ps1 -Phase Research -RunId 2026-07-29 -ExecuteAgent
# 若当前宿主不能调用 Codex CLI，则省略 -ExecuteAgent，并在
# gpt-5.6-sol / medium 的 ChatGPT Desktop 中执行生成的交接文件。
.\scripts\cid-insights.ps1 -Phase Finalize -RunId 2026-07-29
.\scripts\cid-insights.ps1 -Phase Analyze -RunId analysis-selected-2026-07-29 -ProjectId project-abc -ExecuteAgent
.\scripts\cid-insights.ps1 -Phase Analyze -RunId backfill-2026-07-29-01 -Limit 8 -ExecuteAgent
.\scripts\cid-insights.ps1 -Phase AnalyzeLoop -RunId bulk-2026-07-29 -Limit 8 -BatchCount 10 -ExecuteAgent
.\scripts\cid-insights.ps1 -Phase DesktopAnalyze -RunId desktop-2026-07-29 -Limit 8 -BatchCount 10
.\scripts\cid-insights.ps1 -Phase Backfill -RunId 2026-07-29
.\scripts\cid-insights.ps1 -Phase Compile
.\scripts\cid-insights.ps1 -Phase DatabaseMigrate
.\scripts\cid-insights.ps1 -Phase DatabaseStatus
.\scripts\cid-insights.ps1 -Phase SubmitCurrent
.\scripts\cid-insights.ps1 -Phase PublishOnline
.\scripts\cid-insights.ps1 -Phase Verify
.\scripts\cid-insights.ps1 -Phase Preview
```

Windows CMD 使用：

```bat
scripts\cid-insights.bat status
scripts\cid-insights.bat prepare --run-id 2026-07-29
scripts\cid-insights.bat research --run-id 2026-07-29 --execute-agent
scripts\cid-insights.bat finalize --run-id 2026-07-29
scripts\cid-insights.bat analyze --run-id analysis-selected-2026-07-29 --project-id project-abc --execute-agent
scripts\cid-insights.bat analyze --run-id backfill-2026-07-29-01 --limit 8 --execute-agent
scripts\cid-insights.bat analyzeloop --run-id bulk-2026-07-29 --limit 8 --batch-count 10 --execute-agent
```

macOS / Linux 使用：

```sh
./scripts/cid-insights.sh status
./scripts/cid-insights.sh prepare --run-id 2026-07-29
./scripts/cid-insights.sh research --run-id 2026-07-29 --execute-agent
./scripts/cid-insights.sh finalize --run-id 2026-07-29
./scripts/cid-insights.sh analyze --run-id analysis-selected-2026-07-29 --project-id project-abc --execute-agent
./scripts/cid-insights.sh analyze --run-id backfill-2026-07-29-01 --limit 8 --execute-agent
./scripts/cid-insights.sh analyzeloop --run-id bulk-2026-07-29 --limit 8 --batch-count 10 --execute-agent
```

三个入口最终执行同一个 `scripts/cid_insights.py`，不会形成三份编排逻辑。系统需要
Python 3.12、`uv`、Node.js 24 和 npm；只有 `Research / Analyze / AnalyzeLoop
--execute-agent` 需要可用的 Codex CLI。`DesktopAnalyze` 生成
`data/owner/project-insight-desktop-request.md`，供 Windows ChatGPT Desktop Session 执行。

每个阶段的 Owner 语义、输入输出、README 与部署边界见
[`docs/operations/owner-daily-workflow.md`](../../docs/operations/owner-daily-workflow.md)。
底层 CLI 仍是自动任务和故障诊断的权威入口：

```powershell
$env:PYTHONPATH = "pipeline/src"

python -m cid_insights export-schemas
python -m cid_insights bootstrap-baseline
python -m cid_insights inspect-production-readiness
python -m cid_insights inspect-runs --active-only
python -m cid_insights render-review-workspace
python -m cid_insights inspect-coverage
python -m cid_insights scaffold-run --run-id 2026-07-29
python -m cid_insights prepare-backfill `
  --run-id backfill-2026-07-29-01 `
  --limit 8
python -m cid_insights prepare-projects `
  --run-id analysis-selected-2026-07-29 `
  --project-id project-abc
python -m cid_insights prepare-run `
  --run-id 2026-07-29 `
  --sources config/sources/sources.json `
  --identity-decisions config/identity/project-decisions.json `
  --baseline data/current/source-snapshot.json
python -m cid_insights begin-research-attempt `
  --job-directory data/runs/2026-07-29/jobs/pending/<job-id>
python -m cid_insights finish-research-attempt `
  --job-directory data/runs/2026-07-29/jobs/pending/<job-id> `
  --outcome success
python -m cid_insights process-run `
  --run-directory data/runs/2026-07-29
python -m cid_insights resume-review `
  --run-directory data/runs/2026-07-29 `
  --job-id <job-id> `
  --note "<what was reviewed and changed>"
python -m cid_insights publish-run `
  --run-directory data/runs/2026-07-29
python -m cid_insights publish-approved `
  --run-directory data/runs/backfill-2026-07-29
python -m cid_insights validate-bundle --directory tests/fixtures/analysis-bundle

cd apps/web
npm run build
npm run test:e2e
```

首次接入现有上游时，维护者显式运行一次 `bootstrap-baseline`，建立增量比较起点而不产生
数千个全历史 Agent 任务。已有基线时该命令幂等返回；只有明确接受跳过尚未处理变化时才
允许使用 `--force`。定时任务发现基线缺失必须停止，不得自行初始化。

`scaffold-run` 只建立幂等目录和初始状态，不伪造来源变化或 Agent 结果。
`inspect-production-readiness` 是任何无人值守写入前的只读门禁：它验证仓库根和当前
commit、阻断所有未提交且未被 Git 忽略的变化，解析增量基线与全部关键生产配置，并检查已有链接健康和
身份审计状态是否仍与来源基线兼容；同时从日程里的 automation id 定位本机
`automation.toml`，核对 ACTIVE 状态、每日时间、实际配置模型及 GPT-5.6 门槛、推理强度、
通知、执行环境、具体 Codex 项目、唯一仓库目录和 Prompt 引用。任何失败都以
`safe_to_start=false` 和非零退出返回，不得由 Agent 自行忽略或重建状态。
`inspect-runs` 是所有自动恢复之前的只读门禁。它从任务目录重新计算 pending、approved、
review required 和 rejected 数量，识别 pending 输出是否已经形成完整 Bundle，并分别返回
日常来源运行与维护运行。它读取 pending Job 的 active、超时和重试耗尽状态以决定
`wait`、`research` 或 `repair`；同时跨 pending、completed、review queue 和 rejected
目录累计总尝试、明确失败、中断、发生重试的 Job 和 Owner 授权次数，使任务移动后仍保留
生产审计。多条未完成日常运行、损坏状态、完成运行仍有遗留任务或状态计数漂移都会显式
进入问题列表；历史 backfill 与日常来源同步分开判断。
`render-review-workspace` 把同一真实运行现场中的 `review-queue` 与 `jobs/failed`
渲染为 `data/owner/review-workspace.html`。页面只用于 Owner 定位异常、核对实际 Agent /
Model 与执行恢复命令，不写回任务、不读取或公开 Evidence 摘录，也不会把 pending
研究积压解释成人工复核任务。该本地文件受 Git 忽略，不属于产品网页。
Owner `Finalize` 在调用 `process-run` 前再次读取该报告：`wait` 表示 Agent 仍可能写入
任务目录，因此脚本直接返回，不并发读取或移动输出；`review` 和 `repair` 也在任何处理
写入前阻断。
`Status` 将当前质量策略下的正式覆盖与当前 Web 项目索引对账，并生成本地
`data/owner/analysis-progress.csv`、`analysis-history.json` 和 `analysis-history.csv`。
后两份历史索引逐项目记录正式分析时间、任务触发方式、Agent、精确模型版本、执行界面、
编排 Prompt、结果目录和文件清单。`Research` 从
`prompts/project-insight-run.md` 生成只针对
指定运行、包含
唯一绝对工程根目录的共享 Prompt；工程内路径仍全部使用相对路径。传入
`-ExecuteAgent` 时，它通过 Codex CLI 固定
`gpt-5.6-sol` / `medium`、工作区写入沙箱和实时 Web 检索执行研究。省略该参数时只生成
供 ChatGPT Desktop Session 执行的同一份 Prompt。CLI 子进程通过 `CID_INSIGHTS_*`
环境变量接收工程根、运行目录、pending 输入、Prompt、交接文件、结果摘要、额度、模型和
执行界面。两种模式都不执行在线发布。`Compile` 从当前来源基线和正式 Analysis Artifact
重建 Serving、DuckDB / Parquet 和 Web JSON，不连接 MySQL；线上提交由 `PublishOnline`
单独完成。
新建日常运行后必须再次巡检，因为身份裁决失配等问题只能在固定本次来源 revision 后判定；
Owner `Prepare` 脚本和 Scheduled task 都在任何 Agent 研究前执行这道运行后门禁。
`inspect-coverage` 依据当前质量策略中的 Agent、最低模型版本和当前规范来源输入，计算
合格正式分析、不合格资产、过期分析、活动队列和未排队项目。它同时读取
`config/schedules/daily.json`，返回统一研究额度、尚待研究总数、当前额度下的理论最少
完整循环数，以及按日程配置的 30 / 90 / 180 / 365 天目标情景。容量情景只使用当前合格
Agent Run 的实际起止时间计算中位耗时和日研究时间，不根据墙钟耗时猜测 token 或费用。
这些估算假设每天执行一个完整循环、当前中位数可代表剩余项目，且未计入未来新增、复核、
失败、重分析、停机或并行执行，因此只用于 Owner 调整额度，不是完成日期承诺。
`Analyze` 是 Owner 的统一分析入口：带一个或多个 `--project-id` 时执行指定项目模式，
不带项目 ID、带 `--limit N` 时从确定性覆盖队列选择接下来的 N 个项目。底层分别使用
`prepare-projects` 和 `prepare-backfill`。两个入口和日常 `prepare-run` 都会排除已有
可复用正式分析和活动队列；`begin-research-attempt` 在 Agent 开始前再次检查正式资产，
防止任务创建与执行之间发生重复。
`AnalyzeLoop` 在 Windows 上用 Codex CLI 执行有界多批循环，每批完成后运行 Finalize；
`DesktopAnalyze` 则生成含绝对工程根的 Session 入口 Prompt，由 ChatGPT Desktop 执行相同
循环。两者遇到 review、repair、失败或活动任务都会停止。
`prepare-backfill` 只从仍缺少合格且输入新鲜的正式 Insight、且未被活动运行排队的项目中
选择；Scheduled task 的循环研究额度以日程配置为唯一来源，日常新增优先，剩余额度才使用
日程指定的 `trend_balanced` 补齐历史：先轮转覆盖两个趋势窗口内欠覆盖的 30 天分段，
达到时间平衡门槛后再自动退回全局稳定抽样。
`prepare-run` 固定上游 revision、保存原始文件、解析来源记录、生成身份候选审计、
应用 active 身份决策、输出质量问题与变化事件，并创建幂等 Analysis Job。身份决策
来自 `config/identity/project-decisions.json`；`merge` 合并 canonical 身份但保留原始
记录，`keep_separate` 关闭共享仓库等已复核误报，`reverted` 停止应用但保留历史。
同 URL 的来源级身份裁决只有在分配的 Source Record 集合与当前完整冲突组精确匹配时
才会生效；部分缺失、出现新增记录或 URL 不一致都会产生
`stale_source_identity_decisions` 阻断错误，避免旧裁决只改写部分项目身份。
它还读取 `config/quality/link-health.json` 和
`data/current/link-health.json`，每次最多检查 100 个到期主链接；首次建立基线时
省略 `--baseline`。
`prepared-summary.json.confirmed_unreachable_count` 是当前快照的累计确认数，
`newly_confirmed_unreachable_count` 才是本次运行新增确认数；检查单次限流时必须使用
后者。
Agent 只写入任务输出目录；`process-run` 由程序执行跨文件关系、证据来源、
taxonomy、置信度与复核阈值检查，并将任务独立路由到 approved、review required、
rejected 或 pending。一个任务失败不会阻断其他已完成任务。
Agent 在研究前必须执行 `begin-research-attempt`。默认策略是每个 Job 最多 3 次、
单次 120 分钟；失败和超时都有结构化记录，重试前的部分输出移动到
`attempt-history/attempt-NNN-output`，不被静默覆盖。成功校验后执行
`finish-research-attempt --outcome success`；明确失败时用受控错误码和安全摘要结束尝试。
达到上限后，只有 Owner 审阅账本和归档输出，才能执行
`authorize-research-retry --additional-attempts 1 --note "<reason>"`。不能删除账本或调高
配置来绕过已有 Job 的上限。
通过校验后，`research-attempts.json` 与 Agent Run、Evidence 和分析正文一同晋级为正式
Analysis Artifact，并参与 Bundle SHA-256。方法页只公开尝试次数、失败 / 中断和 Owner
授权的聚合结果，不公开失败消息或归档输出；2026-07-29 前没有账本的资产保持“未知”，
不得回填为零。
处于 `partial` 的运行可以在下次任务中继续处理；累计完成数量不会因重试被清零。
复核人员先运行 `Review` 生成本地只读索引，修改其中指向的任务输出后，必须执行
`resume-review` 并记录理由；任务会
返回 pending，再经过完整确定性校验。该命令不会提供绕过 taxonomy 或证据门禁的批准。
`publish-run` 晋级 approved 产物，构建不可变 serving 与
`data/analytical/{data_version}` DuckDB / Parquet 快照，完成 SQL 对账后发布浏览器
所需数据，并在所有发布步骤成功后原子推进 `data/current/source-snapshot.json`。
分析快照失败时运行保持 `aggregating`，浏览器指针和各项基线均不推进。重复执行已完成
的运行会返回同一发布摘要。存在本次链接健康快照时同时推进
`data/current/link-health.json`，日常身份审计同时推进
`data/current/identity-review.json`；没有新快照的历史回填只会复用与来源 revision、
正式项目 ID 和全部规范 URL 身份指纹兼容的现有健康与身份基线。存在 pending、rejected 或
review-required 任务时不会推进完整运行或来源基线，必须先解决或做出明确复核决定。

Owner 控制面的 `Finalize` / `Compile` 生成并校验可上传资产，不要求本地 Agent 环境持有
生产 RDS DSN。正式实现按依赖顺序通过认证 API 上传增量 Raw / Core / Project Insight、
周期 Analytics / Report 和轻量 Web Release。上传失败保留本地不可变资产，修复后使用相同
`Idempotency-Key` 幂等重试。新实例只用 `DatabaseMigrate` 建表，再用 `SubmitCurrent` 通过
正式 API 首次装载；不存在直连 `DatabaseSync`。Agent 从不持有数据库写权限。
人工复核和历史回填运行处于 `partial`、不存在 review-required / rejected、同时已有
approved 资产时，可以使用 `publish-approved` 晋级这些资产并重建分析快照与公开数据。
该检查点发布不改变运行状态、不移动来源、链接健康或身份审计基线，pending Job 继续留在
原运行中；重复执行保持同一数据版本。日常来源运行不使用该入口。

发布成功后执行 `render-readme-summary`、`render-owner-status` 和
`npm --prefix apps/web run capture:previews`。前两个命令验证浏览器 Serving manifest
和校验和，只替换各自文档中受标记约束的摘要区块；截图命令从同一当前数据版本重建 README
预览，并写入包含来源 revision、详情样本 Agent / 模型、尺寸和 SHA-256 的清单。
`--check` 与 `npm run test:previews` 用于 CI 和本地验证，不会改写文件。Scheduled task
与 Owner `Finalize` 入口执行相同步骤，避免 README、Owner 当前状态、产品预览和网页出现
多套手工维护版本。活动运行与覆盖队列仍以 `inspect-runs`、`inspect-coverage` 的本地实时
输出为准，不写入持久化状态摘要。

前端 `dist/` 是 `npm run build` 时对 `public/data` 的快照。`publish-run` 成功后必须
重新构建，再执行浏览器回归或部署；否则本地预览可能仍显示上一 serving 版本。
浏览器发布只在新版本校验完成并原子更新 `current.json` 后清理旧的版本目录；紧凑的
`version-history.json` 和 Git 历史保留审计与回滚信息，不依赖旧目录常驻工作树。

## 5. 运行目录

```text
data/runs/{run_id}/
├── run-state.json
├── input/source-snapshots/
├── parsed/source-snapshot.json
├── change-events/
├── jobs/
│   ├── pending/
│   ├── completed/
│   └── failed/
├── review-queue/
├── quality/parse-issues.json
├── quality/identity/review.json
├── quality/link-health/snapshot.json
├── validated/
├── metrics/
├── serving/
└── logs/
```

运行数据默认不进入 Git。`publish-run` 将通过审核的项目分析以不可变版本晋级到
`data/analysis-artifacts/`；同一 analysis ID 内容冲突时拒绝覆盖。可重建分析快照
位于 `data/analytical/`，每个版本同时包含 catalog、Parquet 和校验 manifest。

新建 Analysis Job 使用契约 1.2 和 Prompt 2.3，并要求 Evidence 1.1 来源快照。契约 1.2
固定记录触发模式、触发入口和请求时间；正式发布时同时保存原 Job 与
`analysis-execution.json`，后者连接运行、模型、执行界面、完成时间、正式结果目录和文件
清单。Prompt 2.3 保留 `taxonomy_suggestions` 的例外约束，并要求记录实际执行界面；只有
受控词表无法表达可跨项目复用的核心概念时才提交建议，具体实现名词和单项目描述不触发
Owner 治理复核。
Agent 输出中的 `source-snapshots.json` 与其引用的有界 UTF-8 文本会参与 Bundle
SHA-256、自动校验、人工复核指纹和不可变晋级。缺失快照的任务保持“研究未完成”，
不会被误判为可校验；旧 Analysis Job 1.0 资产继续按显式兼容模式读取。

## 6. 人工复核

优先处理：

1. 官网与 README 冲突；
2. 项目身份或主入口不确定；
3. 首页重点和专题代表案例；
4. 技术或商业信息主要依赖推断；
5. Schema、证据或 taxonomy 校验失败；
6. Agent 主动标记 `needs_review`。

`resume-review` 会把首次自动分流原因、首次与当前 Agent Bundle 的 SHA-256、是否
发生内容修正及人工说明写入 `review-resolution.json`。任务如因第二项规则再次进入
review queue，后续复核仍保留最初审计起点；只有通过确定性校验后，该记录才随正式
分析晋级。公开前端只展示复核状态，不发布人工备注或内容指纹。

## 7. 安全与恢复

- Scheduled task 使用最窄可行权限；
- 凭据只来自环境或平台密钥，不写入任务产物；
- 每轮首先执行 `inspect-production-readiness`；只有 `safe_to_start=true` 才能继续；
- 随后执行 `inspect-runs --active-only`；只有
  `safe_to_start_daily_run=true` 才能创建新日常运行；
- 日常运行成功完成后才恢复 `selected_maintenance_run_id`，没有维护运行时通过
  `inspect-coverage` 决定是否创建一个有界回填；
- `operator_attention_required=true` 时保留现场并停止，禁止手工改写
  `run-state.json` 来跳过异常；
- `stale_source_identity_decisions` 必须由 Owner 依据当前来源重新裁决；无人值守任务
  不研究、不发布，也不让旧裁决部分生效；
- 同一 `job_id` 重试不得产生第二个逻辑结果；研究尝试默认最多 3 次，超过 120 分钟的
  active 尝试才会自动中断，达到上限必须由 Owner 显式授权；
- 发布失败不回滚已完成研究，也不替换当前公开版本；
- 发布失败不推进来源基线；修复后可从同一运行目录重试；
- 无新增项目时任务成功结束，不生成空洞报告；
- 链接必须连续失败两次才确认失效；每次运行最多新增 5 个确认，单次超时或 5xx
  只保留为待复查状态；
- 401、403、405、429 和 3xx 限制视为目标存在；本地、私有和保留网络目标在请求前阻断；
- worktree 定期清理，重要运行结果通过正式合并流程保留。
