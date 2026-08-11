# 新 Main Session 启动 Prompt

请接手 CID Insights 数据生命周期瘦身和 Project Insight 全量内容质量刷新长期任务。

工作目录：`E:\1-Projects\chinese-independent-developer-insights`

分支：`codex/docs-positioning-architecture`
已推送 HEAD：`4e6dfc6e95f3c63e3a8a98ab57aa76b85cd63148`

先完整读取：

- `AGENTS.md`
- `docs/operations/project-insight-content-refresh-session-handoff.md`
- `docs/data/data-model.md`
- `docs/engineering/architecture.md`
- `docs/operations/日常操作.md`
- `docs/operations/项目 Insight 内容刷新进度.md`
- `docs/planning/project-insight-content-refresh.md`
- `prompts/project-insight-content-refresh-goal.md`
- `prompts/project-insight-content-refresh-worker.md`

然后执行 `git status --short`、`git diff --stat` 和 `git diff`。保留当前进度、交接资料和 current-only
设计改动，不得丢弃或覆盖。未经 Owner 新的明确授权，不 commit/push，不部署 ECS，不写生产 RDS，
不上传或发布。

当前第一优先级不是立即审计 Pilot，而是完整实现数据生命周期收敛。遵循第一性原理：不丢失唯一
Source、Evidence、当前 Insight、当前分析结论或复算当前结论所需的信息；同时避免同一语义正文被
多个 Run、版本目录、Serving、Analytical 或报告目录重复保存。

目标不变量是“一对象一份 current”：

1. 当前线上上游真实 Source 和规范化 Source Record；
2. 每项目一份当前完整 Insight Bundle；
3. 一份当前确定性 Analytics；
4. 每个报告类型 + 专题/有效窗口一份当前 Macro/Trend 结果；
5. 一份当前 Serving / Web 投影与 current Release；
6. 活动 Run、Review 和待语义审计 Pilot 只在终态前临时保留。

Schema、Prompt、Taxonomy、模型、质量策略和生成器版本继续记录，但只用于新鲜度判断。输入指纹或
生成契约落后时，用当前真实来源和最新方案重建；候选先在隔离工作区完整生成与校验，再原子替换
current，成功后回收旧正文与完成工作区。ID、哈希和 Run ID 只承担关系、幂等、完整性和活动执行
定位，不承担历史正文存储。

按交接文档第 5 节依次完成 Source、Project Job/Bundle、Run、Analytics、Macro/Trend、Serving/Web/
RDS 与控制面重构。特别注意：

- 把当前原始 manifest 和真实源文件迁入稳定 current 位置，`SubmitCurrent` 不再从历史 Run 搜索；
- 单项目 Job 不再复制整份 parsed catalog；
- 当前 Bundle 必须自包含 Source Record、Evidence、来源证明和生成契约；
- 正常候选通过门禁后只保留该项目一份 current；待审计 Pilot 在审计终态前不得替换或删除 prior；
- 当前刷新结果以后可以作为新的 prior，失败或被取代候选不可以；
- Analytical、Serving 和 Web 新候选完成校验并切换 current 后删除旧完整目录；
- Macro/Trend 按语义范围替换，不按 Run/report ID 无限累积；
- `SubmitCurrent` 只提交 current 对象，不扫描上传全部旧版；
- 新增带 dry-run、闭包校验、保留/删除原因和空间统计的确定性清理步骤，禁止用临时 shell 删除规则
  冒充生命周期实现。

补齐相关测试、Schema、API/RDS 和运维文档，运行相关测试及完整 `Verify`。只有新程序验证通过后，
才对现有数据执行迁移和清理。迁移必须先保存当前指纹、文件数和字节数，保护当前 Source、每项目
current、质量基线、待审计 Pilot 和 `.local/`，再删除交接文档第 6 节列出的旧 Serving/Analytical、
旧 Analysis、完成 Run 重复正文、旧 Macro/Trend、旧 public data/Release、弃用临时目录与未引用方案
文件。清理后再次校验 current 闭包并运行完整 `Verify`。

当前 Pilot 为：

`content-quality-refresh-language-boundary-pilot-20260811-165341`

它已完成 40/40 promoted，Supervisor `complete`，语义审计 `pending`。不要重启、重跑、删除或让其
进入 current。存储重构与数据迁移验证完成后，Main Agent 再亲自逐项审读 40 项的上游简介、prior、
新 Analysis、Evidence、Claims、全部自由文本、Brief 和自检，并跨项目审计 `one_sentence` 句法骨架。
程序格式通过或关键词扫描不能替代真实性、信息密度、证据边界和语言审美判断。

审计失败则执行 `InsightRefreshAudit -Outcome failed` 并停止；审计通过则先查询步骤契约，再执行：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step InsightRefreshAudit
.\scripts\cid-insights.ps1 -Phase InsightRefreshAudit `
  -RunId content-quality-refresh-language-boundary-pilot-20260811-165341 `
  -Outcome success -ProgressNote <逐项与跨项目语义审计结论>
```

随后运行语义回归和完整 `Verify`。全部通过后才查询 `InsightRefresh` 契约并启动
`content-quality-refresh-all-<yyyyMMdd-HHmmss>`、20 Worker 的全量 Campaign。后台程序负责领取、
Attempt、校验、Finalize 和立即补位；Main Agent 只监督心跳、异常及每 200 项语义样本。全量完成后
只 Compile 一次，再刷新必要 Macro/Trend。保持当前权限和部署边界。
