# Project Insight 内容刷新进度

> 本文由 `InsightRefreshProgress` 确定性更新；采用固定模板并仅保留最近 10 条分配和事件。

- 快照时间：`2026-08-11T16:41:17.756301+00:00`
- 当前 Prompt：`project-research-2.18`
- 当前 Campaign：内容质量刷新（运行定位符 `content-quality-refresh-pilot-20260812-004022`）
- Worker 配置：20 / 上限 20
- 执行面：`codex_cli`
- 自动监督进程：running（PID 64968）
- 语义抽查模式：`sampled_parallel`
- 语义抽查状态：`sampling_active`
- 待审抽样检查点：0
- 全局刷新范围：2,788
- 全局已完成：537
- 全局剩余：2,251
- 待语义审计候选：0
- 持久进度标记：`data/owner/task-progress.json`
- 进度标记更新时间：`2026-08-11T16:41:17.747287Z`
- Campaign 目标：40
- 已分配：20
- 已晋级：0
- 活动中：20
- 待分配：20
- Review：0
- Failed：0
- 已释放/取代：0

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
| 11 | worker-11 | project-31be230a91ad47515cb3 | `analysis-content-quality-refresh-pilot-20260812-004022-worker-11-item-0011` | queued |
| 12 | worker-12 | project-31c289066f0b7a4c2552 | `analysis-content-quality-refresh-pilot-20260812-004022-worker-12-item-0012` | queued |
| 13 | worker-13 | project-31cba614f3dbe4e794d0 | `analysis-content-quality-refresh-pilot-20260812-004022-worker-13-item-0013` | queued |
| 14 | worker-14 | project-31e430c39f795ccb94e3 | `analysis-content-quality-refresh-pilot-20260812-004022-worker-14-item-0014` | queued |
| 15 | worker-15 | project-31fa50cd4a925d3101d4 | `analysis-content-quality-refresh-pilot-20260812-004022-worker-15-item-0015` | queued |
| 16 | worker-16 | project-322601f1aba533bd5424 | `analysis-content-quality-refresh-pilot-20260812-004022-worker-16-item-0016` | queued |
| 17 | worker-17 | project-322d2b55825be7d85670 | `analysis-content-quality-refresh-pilot-20260812-004022-worker-17-item-0017` | queued |
| 18 | worker-18 | project-3235df3b974d185dc3da | `analysis-content-quality-refresh-pilot-20260812-004022-worker-18-item-0018` | queued |
| 19 | worker-19 | project-323c5522df7205bedc66 | `analysis-content-quality-refresh-pilot-20260812-004022-worker-19-item-0019` | queued |
| 20 | worker-20 | project-323d7eba8adfa989e97a | `analysis-content-quality-refresh-pilot-20260812-004022-worker-20-item-0020` | queued |

## 待审语义样本

| 检查点 | Project | Worker | 可直接读取的 Run |
| --- | --- | --- | --- |
| - | - | - | - |

## 最近检查点

| 时间 | 步骤 | Campaign | 结果 | 说明 |
| --- | --- | --- | --- | --- |
| 2026-08-11T16:41:17.756301+00:00 | AutomatedWorkerStart | content-quality-refresh-pilot-20260812-004022 | success | 已启动 20 槽程序 Worker；单项目独立 Codex 上下文，完成后自动 Finalize 并立即补位。 |

## 当前门禁

- Schema、ID、Evidence、Taxonomy、prior 叙述锚点和跨文件关系继续由程序逐项并行校验；失败项目不会晋级。
- Main Session 只审程序冻结的 Pilot/每 300 项/最终样本；抽读期间 Worker 不停机。
- 系统性缺陷执行 InsightRefreshStop；孤立缺陷只处理对应项目，不重跑整批。
- 全量完成后只 Compile 一次，再刷新必要的 Macro/趋势报告。
