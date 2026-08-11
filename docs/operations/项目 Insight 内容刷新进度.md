# Project Insight 内容刷新进度

> 本文由 `InsightRefreshProgress` 确定性更新；采用固定模板并仅保留最近 10 条分配和事件。

- 快照时间：`2026-08-11T19:17:37.533141+00:00`
- 当前 Prompt：`project-research-2.18`
- 当前 Campaign：内容质量刷新（运行定位符 `content-quality-refresh-all-20260812-014326`）
- Worker 配置：20 / 上限 20
- 执行面：`codex_cli`
- 自动监督进程：stopped（PID 18576）
- 语义抽查模式：`sampled_parallel`
- 语义抽查状态：`sampling_active`
- 待审抽样检查点：0
- 全局刷新范围：2,788
- 全局已完成：899
- 全局剩余：1,889
- 待语义审计候选：0
- 持久进度标记：`data/owner/task-progress.json`
- 进度标记更新时间：`2026-08-11T19:17:37.519587Z`
- Campaign 目标：2,167
- 已分配：289
- 已晋级：278
- 活动中：0
- 待分配：1,878
- Review：0
- Failed：1
- 已释放/取代：9

## 执行原则

- 所有启动先读取持久任务进度标记，并以 Source、执行契约和 Project ID 集合与 current 权威资产对账；不依赖 Agent 会话记忆。
- 运行 10、15 或 20 个程序 Worker 槽；任一项目完成后立即 Finalize 并补位。
- Campaign 启动时一次冻结项目和 pre-refresh baseline；单项补位只检查本项目正式目录。
- Campaign/Run ID 只用于恢复和审计；当前方案、程序类型和字段不编码试跑轮次。
- 每 300 个晋级结果冻结 8 个跨 Worker 样本，Main Session 可直接读取并与 Worker 推进并行；循环中不 Compile、不发布、不部署。
- 程序校验格式、ID、Evidence、Taxonomy 与关系；自然语言具体性、真实性和表达质量由 Prompt、Worker 自检及 Main Session 阅读负责。
- 新 Campaign 的抽样审读不阻塞单项晋级或 Worker 补位；发现系统性缺陷时才请求优雅停止，单项缺陷只隔离对应项目。

## 最近分配

| 序号 | Worker | Project | Run | 状态 |
| ---: | --- | --- | --- | --- |
| 280 | worker-01 | project-516aba31989d552ef2c0 | `analysis-content-quality-refresh-all-20260812-014326-worker-01-item-0280` | promoted |
| 281 | worker-19 | project-519c2b9dad6a2f9a3dfb | `analysis-content-quality-refresh-all-20260812-014326-worker-19-item-0281` | unknown |
| 282 | worker-12 | project-51ac380cafb23c2daa5d | `analysis-content-quality-refresh-all-20260812-014326-worker-12-item-0282` | promoted |
| 283 | worker-16 | project-51c5a4233349acba46e8 | `analysis-content-quality-refresh-all-20260812-014326-worker-16-item-0283` | promoted |
| 284 | worker-20 | project-51cb5c2b313af31e75ee | `analysis-content-quality-refresh-all-20260812-014326-worker-20-item-0284` | promoted |
| 285 | worker-15 | project-51e0a9bc044ee02e4595 | `analysis-content-quality-refresh-all-20260812-014326-worker-15-item-0285` | promoted |
| 286 | worker-07 | project-51e64b63864cfe0d5139 | `analysis-content-quality-refresh-all-20260812-014326-worker-07-item-0286` | promoted |
| 287 | worker-11 | project-52027d012546a995c738 | `analysis-content-quality-refresh-all-20260812-014326-worker-11-item-0287` | promoted |
| 288 | worker-18 | project-52100bd13c4b3e273f30 | `analysis-content-quality-refresh-all-20260812-014326-worker-18-item-0288` | promoted |
| 289 | worker-06 | project-523f58f7e90156a605ae | `analysis-content-quality-refresh-all-20260812-014326-worker-06-item-0289` | promoted |

## 待审语义样本

| 检查点 | Project | Worker | 可直接读取的 Run |
| --- | --- | --- | --- |
| - | - | - | - |

## 最近检查点

| 时间 | 步骤 | Campaign | 结果 | 说明 |
| --- | --- | --- | --- | --- |
| 2026-08-11T17:44:17.676417+00:00 | AutomatedWorkerStart | content-quality-refresh-all-20260812-014326 | success | 已启动 20 槽程序 Worker；单项目独立 Codex 上下文，完成后自动 Finalize 并立即补位。 |
| 2026-08-11T19:17:37.533141+00:00 | AutomatedWorkerRun | content-quality-refresh-all-20260812-014326 | partial | Gracefully stopped after 278 promoted projects. |

## 当前门禁

- Schema、ID、Evidence、Taxonomy、prior 叙述锚点和跨文件关系继续由程序逐项并行校验；失败项目不会晋级。
- Main Session 只审程序冻结的 Pilot/每 300 项/最终样本；抽读期间 Worker 不停机。
- 系统性缺陷执行 InsightRefreshStop；孤立缺陷只处理对应项目，不重跑整批。
- 全量完成后只 Compile 一次，再刷新必要的 Macro/趋势报告。
