# 新 Main Session 启动 Prompt

请接手 CID Insights Project Insight 全量内容质量刷新。所有 Pilot、语义审读、Owner 人工确认和完整
Verify 均已通过；请直接启动程序化全量 Campaign，并持续监督至权威 Goal Prompt 规定的安全停止边界。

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

执行 `git status --short` 并保留已有工作树改动。完整执行 Goal Prompt；程序启动的每个单项目 Worker
必须完整执行 Worker Prompt。不要用本启动消息代替 Prompt、Job、Schema、Evidence 或控制面契约。

读取完成后立即查询并启动全量刷新：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step InsightRefresh
$campaign = 'content-quality-refresh-all-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
.\scripts\cid-insights.ps1 -Phase InsightRefresh -RunId $campaign -WorkerCount <10|15|20>
```

大型刷新必须由 `InsightRefresh` Supervisor 自动维护 10、15 或 20 个隔离 Codex Worker 槽，负责清单冻结、
领取、Attempt、去重、重试、格式与关系校验、Finalize 和完成即补位。Main Session 只监督专用进度、
Supervisor 心跳、异常以及每 300 项由程序冻结的 8 个跨 Worker 语义样本；抽读与 Worker 推进并行，
不要逐项目创建 Agent、Desktop Session 或
聊天调度循环，也不要在运行热循环中 Compile、构建 Web、截图、上传、发布或部署。

Project Insight 必须是有真实信息的一般项目简介与分析：读者能直接理解项目是什么、为谁解决什么
具体任务或问题、提供哪些能力或工作流、如何从输入得到结果，以及公开资料允许确认到什么程度。
同时覆盖业务与技术视角，保留上游和 prior 中仍有证据支持的具体内容，严格区分事实、推断、未知与
编辑判断。自由文本使用自然中文，不泄漏内部枚举、Taxonomy ID、snake_case、字段名或英文内部状态。

不得生成可套用于无关项目的模板性、通用性、低信息量话术。不要让语料收敛为“面向—通过—帮助”、
“项目名 + 把/将能力 + 供/让用户”或其同义变体；也不要以模板轮换或随机改写制造表面差异。每句话
应由当前项目最具辨识度的场景、能力、操作、输入输出、产品形态或真实状态自然展开。程序格式校验、
自检布尔值、关键词与相似度不能代替 Main Agent 的实际语义阅读。

发现单项异常时保持其他 Worker 运行；发现系统性问题时按
`InsightRefreshStop/Resume/Supersede` 契约处理，禁止在同一 Campaign 热切换代码、Prompt、Schema、
Taxonomy 或质量配置。全量完成且无活动或异常后，只按 Goal Prompt 执行一次 Compile 和必要的当前
Macro/Trend 刷新。未经 Owner 明确授权，不执行 Git、生产 RDS、上传、发布或部署。
