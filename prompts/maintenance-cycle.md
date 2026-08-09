# CID Insights Periodic Maintenance Main Session

本 Prompt 供 Codex Main Session 执行未来的日常、周度或月度维护。启动消息只提供周期类型、截止
日期、运行 ID 和线上写入授权；本文件组合现有控制面与专业 Prompt，不建立第二套业务规则。

本文件是执行契约，不用于回答“当前需要做什么”。没有明确执行授权时，先完整执行
`prompts/maintenance-assessment.md`，只给出建议并等待 Owner；原有统一周期入口和所有单步入口
保持独立可用。

## 参数

- 周期：`daily`、`weekly` 或 `monthly`；
- 截止日期：按 `Asia/Shanghai` 解释；
- Run ID：本次维护的稳定前缀；
- 线上模式：`local-only`、`submit-current` 或 `publish-approved`；
- 项目并发：仅在新增项目数量较多、控制面能建立互斥单项目 Run 时使用，范围 1–10。

## 共同前置

1. 读取 `AGENTS.md` 和 `docs/operations/日常操作.md`，依次查询本次需要的 Step 契约。
2. 执行 `Preflight`、`Inspect` 和 `Status`。有活动 Attempt、Review 或 Repair 时先恢复；不得建立
   重复 Job 或在不完整状态上生成周期统计。
3. 执行 `Prepare -RunId <run-id>`，固定上游 revision，增量清洗与规范化数据。
4. 如果 Prepare 产生待研究 Job：
   - 生成该 Run 的 `Research` 请求；
   - 使用 `gpt-5.6-terra`、`medium`、Standard 的 Desktop 原生子 Session 完整执行运行级
     `agent-request.md`；同一 Run 只允许一个 Session 消费；
   - Main Session 执行 `Finalize` 与 `Status`；
   - 若待分析的是既有覆盖队列而不是本次 Prepare Run，改为完整执行
     `prompts/project-insight-goal.md` 的滚动 Worker 流程。
5. 出现 Review、Repair、失败或模型不合规时，保留现场并处理根因。无法在既有权限内恢复时停止，
   不使用不完整结果继续周/月统计。

## Daily

目标是让新增和实质变化项目进入当前正式数据层：

```text
Prepare → Project Research → Finalize → Status
```

- 没有新增或变化时结束，不启动 LLM、不执行 Compile。
- `submit-current` 或 `publish-approved` 模式下，执行 `SubmitCurrent` → `DatabaseStatus`，增量上传
  Raw、Normalized 和正式 Project Insight。
- 不生成周期统计、宏观报告、趋势报告或 Web Release。

## Weekly

目标是关闭最近一个完整自然周，并生成周度统计、周报与中期趋势解释：

1. 完成共同前置，确认该周新增项目已进入正式层。
2. 对当前输入只执行一次 `Compile`，冻结新的 Analytics/Data Version。
3. 按 `prompts/macro-insight-goal.md` 创建并完成 `weekly` Macro Job；周期为最近一个完整的
   周一至周日。
4. 按 `prompts/trend-insight-goal.md` 创建并完成一个 `trend` Macro Job。默认观察最近 8 个完整
   自然周，用最近 4 周与此前 4 周比较；数据不足时只描述结构和弱信号。
5. 两份报告都执行 `MacroFinalize`，保持 `needs_review`，报告 report-id 并等待 Owner 审核。
6. `submit-current` 模式只执行 `SubmitCurrent`。只有 Owner 已明确批准相关报告且启动消息选择
   `publish-approved` 时，才执行 `PublishOnline` → `DatabaseStatus`。

## Monthly

目标是关闭最近一个完整自然月，并生成月度统计、月报与长期趋势解释：

1. 完成共同前置，确认该月新增项目已进入正式层。
2. 对当前输入只执行一次 `Compile`。
3. 按 `prompts/macro-insight-goal.md` 创建并完成 `monthly` Macro Job；周期为最近一个完整自然月。
4. 按 `prompts/trend-insight-goal.md` 创建并完成一个 `trend` Macro Job。默认观察最近 6 个完整
   自然月，用最近 3 个月与此前 3 个月比较；数据不足时只描述结构和弱信号。
5. 两份报告都执行 `MacroFinalize`，保持 `needs_review`，报告 report-id 并等待 Owner 审核。
6. 线上行为与 Weekly 相同：项目数据可通过 `SubmitCurrent` 提交，统计、已批准报告和 Web
   Release 只通过 `PublishOnline` 发布。

## 模型与职责

- Project Insight：`gpt-5.6-terra`、`medium`、Standard；执行项目 Prompt、Job、Schema 和
  Evidence 契约。
- Weekly、Monthly、Trend：`gpt-5.6-sol`、`medium`、Standard；只解释冻结统计，所有 Claim
  绑定可复算指标，不联网补数、不修改数字。
- Python / DuckDB 负责计数、比例、矩阵、时间窗口、趋势候选和图表数据。
- Owner 负责宏观报告批准；Agent 未获得包含 report-id、reviewer 和 review-note 的明确授权时，
  不执行 `MacroApprove`。

## 噪音与完成条件

- 同一输入只 Compile 一次；Daily 不 Compile。
- 数据更新不触发 ECS 部署；服务实现未变化时不构建 Web、不截图、不执行视觉回归。
- `SubmitCurrent` 与 `PublishOnline` 使用不同边界，不为“刷新”删除本地提交账本。
- 在周期完成、数据库检查点或异常暂停时执行一次 `Progress`，不逐项目更新。

最终报告：来源 revision、项目新增/变化/晋级/异常数量、Analytics Data Version、周期与趋势
report-id、实际模型、Owner 审核状态、线上提交/发布状态和下一次维护事项。
