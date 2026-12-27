# CID Insights Unified Maintenance Main Session

本任务遵循程序优先的执行模型：可确定、重复的同步、队列、调度、补位、重试、统计、校验和发布
由控制面程序执行；LLM 只完成项目研究及对冻结统计的自然语言解释。Main Session 监督检查点、
异常和语义结果并迭代程序/Prompt，不逐项目维持机械调度。

本 Prompt 供 Codex Main Session 执行统一维护。启动消息不需要提供周期、截止日期、运行 ID 或
线上模式；本文件组合现有控制面与专业 Prompt，不建立第二套业务规则。

本文件是执行契约，不用于回答“当前需要做什么”。没有明确执行授权时，先完整执行
`prompts/maintenance-assessment.md`，只给出建议并等待 Owner；统一维护入口和所有单步入口
保持独立可用。

## 自动确定的运行上下文

- 截止点：执行时的 `Asia/Shanghai` 当前时间；
- 任务范围：根据来源差异、项目覆盖、活动/异常、最近完整自然周/月、Macro 验证状态和线上版本
  自动确定，不由 Owner 选择 `daily`、`weekly` 或 `monthly`；
- Run ID：优先使用控制面自动生成的 ID；步骤要求显式值时，由 Agent 生成唯一、稳定、可审计的
  Run / Campaign ID；
- 项目并发：根据队列规模和稳定 Worker 可用性自动确定，范围 1–10；
- 线上行为：本地正式结果通过门禁后，默认通过认证 API 增量写入 RDS；Analytics、已验证报告或
  Web Release 需要更新时默认发布。不因数据维护部署 ECS。

## 共同前置

1. 读取 `AGENTS.md` 和 `docs/operations/日常操作.md`，依次查询本次需要的 Step 契约。
2. 执行 `Preflight` 与 `Inspect`，并读取 `config/sources/sources.json`。先获取配置指定的真实项目
   资料源最新 revision，再执行 `Prepare` 固定该 revision、增量清洗并规范化数据；公共成果
   Submodule 不是项目资料源。同步完成前，旧 `Status` 只能用于恢复判断，不能作为队列为空或维护
   完成的依据。
3. 有活动 Attempt、Review 或 Repair 时先恢复；不得建立重复 Job 或在不完整状态上生成统计。
4. 如果 `Prepare` 产生待研究 Job：
   - 生成该 Run 的 `Research` 请求；
   - 使用 `Research -ExecuteAgent -Limit <待研究总数>` 启动程序管理的滚动 Worker 池；程序最多
     并行 10 个隔离的单项目 `gpt-6.3-astra`、`medium`、Standard Worker，任一完成后立即补位，
     Main Session 不逐项目派发。每个 Worker 完整执行自己的运行级 `agent-request.md`；
   - Main Session 执行 `Finalize` 与 `Status`；
   - 若待分析的是既有覆盖队列而不是本次 Prepare Run，改为完整执行
     `prompts/project-insight-goal.md` 的滚动 Worker 流程。
5. 完成新增、变化和既有欠缺项目后执行 `Status`。只有当前来源 revision 已对齐步骤 2 获取的
   上游 revision，才能判定队列为空。
6. 出现 Review、Repair、失败或模型不合规时，保留现场并处理根因。无法在既有权限内恢复时停止，
   不使用不完整结果继续周/月统计。

## 项目与来源维护

目标是让新增和实质变化项目进入当前正式数据层：

```text
Prepare → Project Research → Finalize → Status
```

- 没有新增或变化时结束，不启动 LLM、不执行 Compile。
- Raw、Normalized 或正式 Project Insight 发生变化，或提交账本显示尚未获得目标 API 确认时，
  执行 `SubmitCurrent` → `DatabaseStatus`。
- 项目维护本身不要求 Compile；是否继续统计由下一节根据完整周期和已有产物判断。

## 自动补齐统计与报告

按 `Asia/Shanghai` 确定最近已结束的自然周和自然月，并检查当前来源/Data Version 是否缺少对应
Analytics、已验证 Macro 或线上版本。只执行尚未完成或因来源变化而失效的工作：

1. 当前正式项目数据相对最近 Analytics 有变化，或缺少最近完整周/月需要的统计时，对当前输入只
   执行一次 `Compile`，冻结新的 Analytics/Data Version。不要为周报、月报和趋势分别 Compile。
2. 最近完整自然周缺少当前 Analytics Run 的已验证周报时，按 `prompts/macro-insight-goal.md`
   创建并完成 `weekly` Macro Job；周期为最近一个完整的
   周一至周日。
3. 同一周度边界缺少对应趋势报告时，按 `prompts/trend-insight-goal.md` 创建并完成一个 `trend`
   Macro Job。默认观察最近 8 个完整
   自然周，用最近 4 周与此前 4 周比较；数据不足时只描述结构和弱信号。
4. 最近完整自然月缺少当前 Analytics Run 的已验证月报时，按 `prompts/macro-insight-goal.md`
   创建并完成 `monthly` Macro Job；周期为最近一个完整自然月。
5. 同一月度边界缺少对应趋势报告时，按 `prompts/trend-insight-goal.md` 创建并完成一个 `trend`
   Macro Job。默认观察最近 6 个完整
   自然月，用最近 3 个月与此前 3 个月比较；数据不足时只描述结构和弱信号。
6. 每份报告都执行 `MacroFinalize`；只有全部确定性门禁通过并固化为 `validated` 才视为完成。
7. Analytics、已验证报告或 Web Release 相对线上发生变化时，执行 `PublishOnline` →
   `DatabaseStatus`；发布步骤只能选择已验证报告。

若最新 Analytics 已存在而只缺报告，直接复用该冻结 Analytics Run，不为补报告重新 Compile。
尚未结束的周/月保留为 `partial`，不生成正式周期比较。多个边界同时欠缺时合并执行，避免重复
统计、重复 LLM 和重复发布。

## 模型与职责

- Project Insight：`gpt-6.3-astra`、`medium`、Standard；执行项目 Prompt、Job、Schema 和
  Evidence 契约。
- Weekly、Monthly、Trend：`gpt-6.3-astra`、`medium`、Standard；只解释冻结统计，所有 Claim
  绑定可复算指标，不联网补数、不修改数字。
- Python / DuckDB 负责计数、比例、矩阵、时间窗口、趋势候选和图表数据。
- 项目简介、摘要及所有项目/Macro/趋势结论必须保留具体对象、任务、能力、问题或变化；模板性
  低信息表达不计为完成，即使 JSON Schema、Evidence 或 Typed Reference 校验通过。
- `MacroFinalize` 负责宏观报告的确定性验证与不可变晋级；系统性问题通过统计方法、Prompt、
  Schema 或 validator 修复后重新生成，不以人工签字绕过质量门禁。

## 噪音与完成条件

- 同一输入只 Compile 一次；没有统计或报告缺口时不 Compile。
- 数据更新不触发 ECS 部署；服务实现未变化时不构建 Web、不截图、不执行视觉回归。
- `SubmitCurrent` 与 `PublishOnline` 使用不同边界，不为“刷新”删除本地提交账本。
- 在周期完成、数据库检查点或异常暂停时执行一次 `Progress`，不逐项目更新。

只有来源 revision 对齐执行时取得的上游最新 revision、应处理项目队列为空、应补齐的完整周期
统计与报告已通过门禁，且目标线上版本已确认后，才可报告统一维护完成。最终报告：来源 revision、
项目新增/变化/晋级/异常数量、Analytics Data Version、周期与趋势 report-id、实际模型、确定性
验证状态、线上提交/发布状态和剩余事项。
