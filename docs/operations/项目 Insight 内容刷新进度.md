# Project Insight 内容刷新进度

> 本文由 `InsightRefreshProgress` 确定性更新；采用固定模板并仅保留最近 10 条分配和事件。

- 快照时间：`2026-08-13T20:06:35.317151+00:00`
- 当前 Prompt：`project-research-2.18`
- 当前 Campaign：内容质量刷新（运行定位符 `content-quality-refresh-all-20260814-005549`）
- Worker 配置：10 / 上限 20
- 执行面：`codex_cli`
- 自动监督进程：complete（PID 17804）
- 语义抽查模式：`sampled_parallel`
- 语义抽查状态：`samples_passed`
- 待审抽样检查点：0
- 全局刷新范围：2,788
- 全局已完成：2,788
- 全局剩余：0
- 待语义审计候选：0
- 持久进度标记：`data/owner/task-progress.json`
- 进度标记更新时间：`2026-08-13T20:06:35.301590Z`
- Campaign 目标：234
- 已分配：234
- 已晋级：234
- 活动中：0
- 待分配：0
- Review：0
- Failed：0
- 已释放/取代：13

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
| 238 | worker-08 | project-cc12633b724a37dc60d1 | `analysis-content-quality-refresh-all-20260814-005549-worker-08-item-0238` | promoted |
| 239 | worker-06 | project-cc5a49ecb26e68bbeda9 | `analysis-content-quality-refresh-all-20260814-005549-worker-06-item-0239` | promoted |
| 240 | worker-02 | project-ccdade589a1a6975e803 | `analysis-content-quality-refresh-all-20260814-005549-worker-02-item-0240` | promoted |
| 241 | worker-05 | project-ccc4563d23879a027942 | `analysis-content-quality-refresh-all-20260814-005549-worker-05-item-0241` | promoted |
| 242 | worker-10 | project-cc5aaf95ee887bb9d3cd | `analysis-content-quality-refresh-all-20260814-005549-worker-10-item-0242` | promoted |
| 243 | worker-07 | project-cc69371354bbdd55a93c | `analysis-content-quality-refresh-all-20260814-005549-worker-07-item-0243` | promoted |
| 244 | worker-01 | project-d12aec409a974d58a8e5 | `analysis-content-quality-refresh-all-20260814-005549-worker-01-item-0244` | promoted |
| 245 | worker-03 | project-d2fa5dffc79ea7e5c173 | `analysis-content-quality-refresh-all-20260814-005549-worker-03-item-0245` | promoted |
| 246 | worker-09 | project-d42e0d9af336c5e131db | `analysis-content-quality-refresh-all-20260814-005549-worker-09-item-0246` | promoted |
| 247 | worker-04 | project-c4aae21feaefa8d06eb8 | `analysis-content-quality-refresh-all-20260814-005549-worker-04-item-0247` | promoted |

## 待审语义样本

| 检查点 | Project | Worker | 可直接读取的 Run |
| --- | --- | --- | --- |
| - | - | - | - |

## 最近检查点

| 时间 | 步骤 | Campaign | 结果 | 说明 |
| --- | --- | --- | --- | --- |
| 2026-08-13T18:37:41.059905+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T18:54:16.453480+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T19:14:13.637522+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T19:34:12.347406+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T19:50:59.615622+00:00 | AutomatedWorkerRun | content-quality-refresh-all-20260814-005549 | partial | Automatic campaign paused with 233 promoted projects and 1 Worker slots requiring attention. |
| 2026-08-13T19:54:10.318286+00:00 | manual_check | content-quality-refresh-all-20260814-005549 | success |  |
| 2026-08-13T20:03:02.900952+00:00 | AutomatedWorkerRun | content-quality-refresh-all-20260814-005549 | success | Automatic campaign completed 234/234. |
| 2026-08-13T20:05:38.725624+00:00 | SampleSemanticAuditfinal-233 | content-quality-refresh-all-20260814-005549 | success | 最终冻结样本语义抽读通过：逐项核对项目特定 one_sentence、摘要、业务价值、技术实现、Claims/Evidence、unknown 边界与 prior 语义保留；自然中文具体，句式未收敛为统一骨架，历史/不可核验信息均明确限定，无系统性质量缺陷。 |
| 2026-08-13T20:06:06.740407+00:00 | SampleSemanticAuditfinal-234 | content-quality-refresh-all-20260814-005549 | success | 最终 234 项边界冻结样本语义抽读通过：8 项覆盖不同 Worker，真实项目能力与场景明确，业务/技术双视角完整；Claims 与 Evidence 边界清楚，资料不可核验时保留精确 unknown，prior 具体语义未被泛化，中文自然且 one_sentence 结构分散，无系统性质量缺陷。 |
| 2026-08-13T20:06:35.317151+00:00 | InsightRefreshAudit | content-quality-refresh-all-20260814-005549 | success | 全量 234/234 晋级；全局 2788/2788。最终两组冻结样本均已语义抽读通过，retry/exhausted 为 0，准备进入一次性提交、Compile、Macro/Trend 与在线发布链路。 |

## 当前门禁

- Schema、ID、Evidence、Taxonomy、prior 叙述锚点和跨文件关系继续由程序逐项并行校验；失败项目不会晋级。
- Main Session 只审程序冻结的 Pilot/每 300 项/最终样本；抽读期间 Worker 不停机。
- 系统性缺陷执行 InsightRefreshStop；孤立缺陷只处理对应项目，不重跑整批。
- 全量完成后只 Compile 一次，再刷新必要的 Macro/趋势报告。
