# Project Insight 内容刷新进度

> 本文由 `InsightRefreshProgress` 确定性更新；采用固定模板并仅保留最近 10 条分配和事件。

- 快照时间：`2026-08-11T08:34:14.792844+00:00`
- 当前 Prompt：`project-research-2.17`
- 当前 Campaign：内容质量刷新（运行定位符 `content-quality-refresh-pilot-v11-20260811-155642`）
- Worker 配置：20 / 20
- 执行面：`codex_cli`
- 自动监督进程：complete（PID 55500）
- Pilot 语义审计：`pending`
- Campaign 目标：40
- 已分配：40
- 已晋级：40
- 活动中：0
- 待分配：0
- Review：0
- Failed：0

## 执行原则

- 固定运行 20 个程序 Worker 槽；任一项目完成后立即 Finalize 并补位。
- Campaign 启动时一次冻结项目和 pre-refresh baseline；单项补位只检查本项目正式目录。
- Campaign/Run ID 只用于恢复和审计；当前方案、程序类型和字段不编码试跑轮次。
- 每 200 个晋级结果执行 Status 与 Main Session 语义抽读；循环中不 Compile、不发布、不部署。
- 程序校验格式、ID、Evidence、Taxonomy 与关系；自然语言具体性、真实性和表达质量由 Prompt、Worker 自检及 Main Session 阅读负责。
- Pilot 在 Main Session 语义审计通过前保持当前目录隔离；程序只记录审计决定，不自行判断语义。

## 最近分配

| 序号 | Worker | Project | Run | 状态 |
| ---: | --- | --- | --- | --- |
| 31 | worker-19 | project-0266271774faa0e1e875 | `analysis-content-quality-refresh-pilot-v11-20260811-155642-worker-19-item-0031` | promoted |
| 32 | worker-18 | project-0287d57d03161c5b768e | `analysis-content-quality-refresh-pilot-v11-20260811-155642-worker-18-item-0032` | promoted |
| 33 | worker-14 | project-029999680ce6a54f573f | `analysis-content-quality-refresh-pilot-v11-20260811-155642-worker-14-item-0033` | promoted |
| 34 | worker-02 | project-02a12323a1f816cb6994 | `analysis-content-quality-refresh-pilot-v11-20260811-155642-worker-02-item-0034` | promoted |
| 35 | worker-07 | project-02b1bed75d0c9c8a91e3 | `analysis-content-quality-refresh-pilot-v11-20260811-155642-worker-07-item-0035` | promoted |
| 36 | worker-10 | project-02b9690f48f75d9c71e4 | `analysis-content-quality-refresh-pilot-v11-20260811-155642-worker-10-item-0036` | promoted |
| 37 | worker-17 | project-02d31207b2c35b33373b | `analysis-content-quality-refresh-pilot-v11-20260811-155642-worker-17-item-0037` | promoted |
| 38 | worker-13 | project-02ee0814ee0639d337d0 | `analysis-content-quality-refresh-pilot-v11-20260811-155642-worker-13-item-0038` | promoted |
| 39 | worker-08 | project-03222cd275bff9cf1c60 | `analysis-content-quality-refresh-pilot-v11-20260811-155642-worker-08-item-0039` | promoted |
| 40 | worker-05 | project-03378eba7431fc4863f6 | `analysis-content-quality-refresh-pilot-v11-20260811-155642-worker-05-item-0040` | promoted |

## 最近检查点

| 时间 | 步骤 | Campaign | 结果 | 说明 |
| --- | --- | --- | --- | --- |
| 2026-08-11T08:26:36.609290+00:00 | SchemeAlignment | content-quality-refresh-pilot-v11-20260811-155642 | success | 当前方案已收敛为最新有效契约；试跑轮次仅保留在不可变运行定位符中，不作为方案、类型或字段版本。 |
| 2026-08-11T08:34:14.792844+00:00 | SessionHandoff | content-quality-refresh-pilot-v11-20260811-155642 | success | 程序、Prompt 与流程已达到稳定执行边界；Pilot 40/40 完成且保持语义隔离，下一 Session 从完整语义审计开始。 |

## 当前门禁

- Pilot 必须 40/40 晋级，并由 Main Session 逐项确认语言、项目信息、证据边界和句式多样性。
- 逐项与跨项目审计通过后必须执行 InsightRefreshAudit，才解除 Pilot 当前目录隔离。
- 任一系统性缺陷先更新 Prompt/流程并重跑 Pilot；不得带缺陷进入全量 Campaign。
- 全量完成后只 Compile 一次，再刷新必要的 Macro/趋势报告。
