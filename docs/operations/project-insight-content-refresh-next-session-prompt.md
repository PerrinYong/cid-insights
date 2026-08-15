# 新 Main Session 启动 Prompt

> **历史启动 Prompt（已失效）**：本文保留旧 Campaign 的操作上下文，仅用于审计，不得继续执行。
> 当前 2,788/2,788 全量刷新已经完成；后续只按当前正式资产和持久进度处理新增、实质变化或明确重分析项目。
> 当前入口见[日常操作](日常操作.md)和[当前状态与差距](../planning/current-state.md)。

请接手 CID Insights Project Insight 全量内容质量刷新。先完成程序化 Worker 资源优化的新契约验证，
再从持久进度继续全量任务；不要恢复旧 Campaign，也不要跳过 Verify 或新 Pilot。

工作目录：`E:\1-Projects\chinese-independent-developer-insights`

分支：`codex/docs-positioning-architecture`

先读取 `AGENTS.md`，再完整读取并遵循：

1. `docs/product/positioning.md`
2. `docs/engineering/architecture.md`
3. `docs/planning/project-insight-content-refresh.md`
4. `docs/operations/project-insight-content-refresh-session-handoff.md`
5. `docs/operations/项目 Insight 内容刷新进度.md`
6. `prompts/project-insight-content-refresh-goal.md`
7. `prompts/project-insight-content-refresh-worker.md`

执行 `git status --short` 并保留全部已有任务改动。当前全局进度为 899/2788，剩余 1889；旧 Campaign
`content-quality-refresh-all-20260812-014326` 已 stopped 并 superseded，0 活动、0 残留进程。不要
Resume 它。

上一 Session 已实现程序管理 Worker 的精简执行面：忽略桌面用户配置，禁用 Apps、插件/MCP、
code-mode host、多 Agent、Goals、Hooks、多媒体和工作区依赖，只保留文件/Shell 与 live Web Search；
Pipeline 校验和 Finalize 直接复用监督器当前 Python，不再嵌套 `uv run`。模型、Prompt、Evidence、
Schema、Taxonomy 和内容质量要求不变。

相关控制面单测 51/51 已通过，Ruff 已格式化；但第二次完整 Verify 因 Session 交接被中断，残留进程
已清理，因此必须从头执行：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step Verify
.\scripts\cid-insights.ps1 -Phase Verify
```

Verify 完整通过后，以新 ID 启动 15 槽、40 项 Pilot：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step InsightRefresh
$pilot = 'content-quality-refresh-pilot-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
.\scripts\cid-insights.ps1 -Phase InsightRefresh -RunId $pilot -WorkerCount 15 -Limit 40
```

Pilot 运行早期实际核验进程树和内存：登记 Worker 与 `codex.exe` 一一对应，不应再为每槽长期创建
code-mode-host 或插件 Node，也不得存在未登记/旧 Campaign 进程。若本机仍明显卡顿，优雅停止并改用
10 槽，不强杀正在写输出的 Worker。

Pilot 完成后实际阅读程序冻结的 8 项语义样本，确认真实信息、业务/技术双视角、prior 语义保留、
Evidence 边界、自然中文及 `one_sentence` 不收敛为模板骨架；通过后记录 `InsightRefreshAudit`，再以
新全量 Campaign 从持久进度继续。Main Session 不逐项目调度，正常热循环中不 Compile、构建、上传、
发布或部署。全量完成且异常清零后，才按 Goal Prompt Compile 一次并生成必要 Macro/Trend。

未经 Owner 明确授权，不执行 Git、生产 RDS、上传、发布或部署。
