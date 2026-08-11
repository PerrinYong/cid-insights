# 新 Main Session 启动 Prompt

请接手 CID Insights Project Insight 全量内容质量刷新。这个 Session 只负责 Insight 进度推进，不负责
数据清理、存储重构、旧文件盘点或工程瘦身；这些工作已由上一 Session 完成。

工作目录：`E:\1-Projects\chinese-independent-developer-insights`

分支：`codex/docs-positioning-architecture`
已推送 HEAD：`e11bcdaa498f708e1a7ccda9b2e90c620e9f7d37`

先完整读取：

- `AGENTS.md`
- `docs/operations/project-insight-content-refresh-session-handoff.md`
- `docs/operations/项目 Insight 内容刷新进度.md`
- `docs/planning/project-insight-content-refresh.md`
- `prompts/project-insight-content-refresh-goal.md`
- `prompts/project-insight-content-refresh-worker.md`

然后执行 `git status --short`，保留现有未提交的 current-only 生命周期实现和交接文档；不得 reset、
checkout、覆盖或另行清理。未经 Owner 新的明确授权，不 commit/push，不上传、发布、部署或写生产
RDS。

当前唯一第一任务是完成 40 项 Pilot 的 Main Agent 语义审计：

`content-quality-refresh-language-boundary-pilot-20260811-165341`

Campaign 已 40/40 promoted，Supervisor `complete`，语义审计 `pending`，候选仍与 current 隔离。
不要重启、重跑、删除、手工修补或提前放行这 40 项。

从 Campaign JSON 的 assignments 取得每项 `project_id`、`run_id` 和 Job 目录。Main Agent 亲自阅读
上游 `source_record.description`、稳定 prior、新 Analysis、Evidence、Claims、unknown 边界、全部
自由文本、`project-brief.md` 和 `content-quality-self-review.json`。逐项确认身份、真实功能、具体
任务/能力/输入输出/机制/结果、Evidence 边界、prior 信息保留、Brief 一致性和中文自然度；禁止跨
项目污染、虚假事实、不当确定性、整句英文结论、内部 `unknown`、Taxonomy ID、snake_case、字段名
或内部状态泄漏。

跨 40 项审计 `editorial.one_sentence` 的句法骨架与编辑角度，识别“面向—通过—帮助”“项目名 +
把/将能力 + 供/让用户”及同义变体是否形成新模板。程序扫描只能辅助定位，不能替代真实性、信息
密度、证据边界和语言审美判断。

审计失败：先查询 `InsightRefreshAudit` 契约，记录 `Outcome failed` 和具体系统性缺陷，然后停止；
不得启动全量，不得用个别资产修补掩盖系统性问题。

审计通过：先查询契约，再执行：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step InsightRefreshAudit
.\scripts\cid-insights.ps1 -Phase InsightRefreshAudit `
  -RunId content-quality-refresh-language-boundary-pilot-20260811-165341 `
  -Outcome success -ProgressNote <逐项与跨项目语义审计结论>
.\scripts\cid-insights.ps1 -Phase Verify
```

只有 Audit、语义回归与完整 Verify 全部通过，才查询 `InsightRefresh` 契约并启动：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step InsightRefresh
$campaign = 'content-quality-refresh-all-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
.\scripts\cid-insights.ps1 -Phase InsightRefresh -RunId $campaign -WorkerCount 20
```

程序维护 20 个 Worker 槽、Finalize 和完成即补位。Main Agent 只监督心跳、异常、专用进度和每 200
项语义样本；不逐项目调度，不在热循环中 Compile、构建 Web、上传、发布或部署。系统性问题按
`InsightRefreshStop/Resume/Supersede` 契约处理。全量完成后只 Compile 一次，再刷新必要 Macro/Trend。

数据清理已完成：当前 Source、2,788 个 current Analysis、40 个待审计候选、单一当前 Serving /
Analytical / Web 投影和 3 个当前 Macro/Trend 报告都已验证；DataCompact dry-run 为 0。不要把这项
已完成工作重新加入计划。
