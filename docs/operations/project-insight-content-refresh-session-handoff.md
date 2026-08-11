# Project Insight 内容质量刷新 Session 交接

> 更新时间：2026-08-11（Asia/Shanghai）
> 工作区：`E:\1-Projects\chinese-independent-developer-insights`
> 分支：`codex/docs-positioning-architecture`
> HEAD：`42a610a88a5f6cf7d1dae19eb9eb43803854e449`
> 当前边界：Pilot、Main Agent 语义审读、Owner 人工确认与完整 Verify 均已通过；全量 Campaign 尚未启动。

## 1. 下一 Session 的唯一主任务

立即启动并持续监督 Project Insight 全量内容质量刷新，直至全量项目完成、异常清零并达到 Goal
Prompt 规定的安全停止边界。所有启动前置工作已在上一 Session 完成；不要重跑 Pilot，也不需要再次
执行 Pilot 审计。

CID Insights 不是简单复述项目目录。Project Insight 应把公开资料转化为能解释具体需求、产品机制、
技术选择和现实边界的项目简介与分析。Owner 已确认本次 Pilot 的输出符合一般项目简介的定位：读者
能够直接看出项目是什么、做什么、如何工作及适用于什么场景，而不是模板性、通用性、低信息量话术。

## 2. 已完成的质量门禁

Pilot Campaign：

`content-quality-refresh-language-boundary-pilot-20260811-165341`

- 40/40 assigned，40/40 promoted，0 active，0 review，0 failed；Supervisor `complete`。
- Main Agent 已逐项阅读上游简介、prior、新 Analysis、Evidence、Claims、全部业务/产品/商业/技术
  自由文本、`project-brief.md` 与内容自检。
- 跨 40 项审阅确认 `one_sentence` 以真实输入输出、操作、场景、产品形态和历史状态等不同角度展开，
  未收敛为“面向—通过—帮助”或“项目名 + 把/将能力 + 供/让用户”的批量骨架。
- `InsightRefreshAudit` 已记录 `passed`，结果已进入 current Analysis 选择。
- Owner 已人工复核 40 项简介，并确认这些结果具备真实项目信息和一般项目简介应有的信息密度。
- 语义回归锚点已对齐明确历史证据：GPT Image 2 的历史产品机制以 AI 为核心，但当前官网、实现和
  可用性仍保持未核验边界；回归配置版本为 `2026-08-11.1`。
- 完整 `Verify` 已通过：语义回归 8/8；Python/API 371 passed；Web 17 passed；Playwright 50 passed /
  14 skipped；类型检查、Vite 构建与契约一致性通过。只有既有 `StarletteDeprecationWarning`。

## 3. 当前执行契约

Main Session 开始后完整读取并执行：

1. `AGENTS.md`
2. `docs/product/positioning.md`
3. `docs/engineering/architecture.md`
4. `docs/planning/project-insight-content-refresh.md`
5. `docs/operations/项目 Insight 内容刷新进度.md`
6. `prompts/project-insight-content-refresh-goal.md`
7. `prompts/project-insight-content-refresh-worker.md`

当前生产契约：

- Project Prompt：`project-research-2.18`
- 内容策略：`content-quality-refresh-1.4`
- Worker Prompt：1.9
- Project Analysis：2.2；Analysis Job：1.7
- 模型：`gpt-5.6-terra`、`medium`、Standard，禁止 Fast
- 执行面：`codex_cli`
- 并发：程序维护 10、15 或 20 个隔离 Worker 槽；资源紧张时使用 10

Main Agent 完整执行 Goal Prompt；程序启动的每个单项目 Worker 完整执行 Worker Prompt。若代码、
Prompt、Schema、Taxonomy、质量配置或其他冻结契约在 Campaign 启动后变化，不得在原 Campaign 中
热切换。

## 4. 直接启动全量 Campaign

先查询控制面契约，再生成不含方案轮次的新运行定位符并启动：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step InsightRefresh
$campaign = 'content-quality-refresh-all-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
.\scripts\cid-insights.ps1 -Phase InsightRefresh -RunId $campaign -WorkerCount <10|15|20>
```

`InsightRefresh` 程序负责冻结清单、current prior、来源与执行契约，维护 10、15 或 20 个独立 Codex Worker，
执行 Attempt、领取、去重、重试、格式与关系校验、Finalize 和完成即补位。Main Session 不逐项目创建
Agent、不逐项唤醒 Worker，也不使用聊天循环承担机械调度。

## 5. 长任务中的质量与监督

Main Agent 监督 `docs/operations/项目 Insight 内容刷新进度.md`、Supervisor 心跳、异常和每 300 项
检查点。每个 Project Insight 必须：

- 直接说明具体用户任务或场景、产品能力或工作流、输入输出、问题和结果；
- 保留上游简介和 prior 中仍受 Evidence 支持的定位、功能、机制、边界与 Claim；
- 覆盖业务与技术双视角，严格区分事实、推断、未知和编辑判断；
- 使用自然、独立可懂的中文，不泄漏 Taxonomy ID、snake_case、字段名或内部状态；
- 由项目最有辨识度的信息自然展开，不用模板轮换、同义词替换或通用话术制造表面多样性。

程序只判断 Schema、ID、文件、Evidence、Taxonomy 和关系；格式通过、自检布尔值、关键词或相似度
不能替代语义质量判断。每 300 项由程序冻结 8 个跨 Worker 代表样本，Main Agent 可与 Worker 推进
并行抽读，并审阅 prior 信息保留、证据边界、简介
信息密度、中文自然度及 `one_sentence` 语料骨架是否重新收敛。

正常运行时不在热循环中 Compile、构建 Web、截图、上传、发布或部署。单项异常只影响对应槽；系统性
问题先执行 `InsightRefreshStop`，让活动项目完成后停止补位。冻结契约未变化时使用
`InsightRefreshResume`；契约变化时待监督进程终止后使用 `InsightRefreshSupersede`，再以新 ID 建立
Pilot，不在旧 Campaign 中混用契约。

## 6. 完成边界

- 冻结清单全部生成符合当前契约的 current Analysis，或留下明确异常记录；
- Supervisor 无活动 Worker，且无未处理的 attention、review 或 failed；
- 每 300 项及最终语义抽读均未发现未处置的系统性内容问题；
- 全量结束后只执行一次 Compile，再按 Goal Prompt 生成当前所需 Macro/Trend；
- 默认不上传、不发布、不部署、不写生产 RDS，也不执行 Git 操作。
