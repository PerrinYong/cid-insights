# Project Insight 内容刷新进度

> 本文由 `InsightRefreshProgress` 确定性更新；采用固定模板并仅保留最近 10 条分配和事件。

- 快照时间：`2026-08-13T19:14:13.637522+00:00`
- 当前 Prompt：`project-research-2.18`
- 当前 Campaign：内容质量刷新（运行定位符 `content-quality-refresh-all-20260814-005549`）
- Worker 配置：10 / 上限 20
- 执行面：`codex_cli`
- 自动监督进程：running（PID 26772）
- 语义抽查模式：`sampled_parallel`
- 语义抽查状态：`sampling_active`
- 待审抽样检查点：0
- 全局刷新范围：2,788
- 全局已完成：2,741
- 全局剩余：47
- 待语义审计候选：0
- 持久进度标记：`data/owner/task-progress.json`
- 进度标记更新时间：`2026-08-13T19:14:13.619509Z`
- Campaign 目标：234
- 已分配：207
- 已晋级：187
- 活动中：9
- 待分配：27
- Review：0
- Failed：1
- 已释放/取代：10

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
| 198 | worker-03 | project-d271a61dcc3ebf9c6d99 | `analysis-content-quality-refresh-all-20260814-005549-worker-03-item-0198` | promoted |
| 199 | worker-07 | project-d28a388916e0518596f7 | `analysis-content-quality-refresh-all-20260814-005549-worker-07-item-0199` | in_progress |
| 200 | worker-06 | project-d2aa50337c6ff70d88b9 | `analysis-content-quality-refresh-all-20260814-005549-worker-06-item-0200` | in_progress |
| 201 | worker-04 | project-d2c3c714a64473ff6321 | `analysis-content-quality-refresh-all-20260814-005549-worker-04-item-0201` | in_progress |
| 202 | worker-09 | project-d2d62d62c2e0579e344a | `analysis-content-quality-refresh-all-20260814-005549-worker-09-item-0202` | in_progress |
| 203 | worker-01 | project-d2dc238c1253c8dfc1b5 | `analysis-content-quality-refresh-all-20260814-005549-worker-01-item-0203` | in_progress |
| 204 | worker-08 | project-d2e52dc42bf54009e317 | `analysis-content-quality-refresh-all-20260814-005549-worker-08-item-0204` | in_progress |
| 205 | worker-05 | project-d2e5d137a41401c5975c | `analysis-content-quality-refresh-all-20260814-005549-worker-05-item-0205` | in_progress |
| 206 | worker-03 | project-d2e5fbcf8c94cb1e4802 | `analysis-content-quality-refresh-all-20260814-005549-worker-03-item-0206` | in_progress |
| 207 | worker-02 | project-d2fa5dffc79ea7e5c173 | `analysis-content-quality-refresh-all-20260814-005549-worker-02-item-0207` | queued |

## 待审语义样本

| 检查点 | Project | Worker | 可直接读取的 Run |
| --- | --- | --- | --- |
| - | - | - | - |

## 最近检查点

| 时间 | 步骤 | Campaign | 结果 | 说明 |
| --- | --- | --- | --- | --- |
| 2026-08-13T16:57:27.723710+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T17:14:14.452936+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T17:34:18.736906+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T17:54:11.866663+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T18:14:14.465454+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T18:34:24.854259+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T18:35:28.368055+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T18:37:41.059905+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T18:54:16.453480+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T19:14:13.637522+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |

## 当前门禁

- Schema、ID、Evidence、Taxonomy、prior 叙述锚点和跨文件关系继续由程序逐项并行校验；失败项目不会晋级。
- Main Session 只审程序冻结的 Pilot/每 300 项/最终样本；抽读期间 Worker 不停机。
- 系统性缺陷执行 InsightRefreshStop；孤立缺陷只处理对应项目，不重跑整批。
- 全量完成后只 Compile 一次，再刷新必要的 Macro/趋势报告。
