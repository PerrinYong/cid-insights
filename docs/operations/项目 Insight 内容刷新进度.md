# Project Insight 内容刷新进度

> 本文由 `InsightRefreshProgress` 确定性更新；采用固定模板并仅保留最近 10 条分配和事件。

- 快照时间：`2026-08-11T11:06:58.930966+00:00`
- 当前 Prompt：`project-research-2.18`
- 当前 Campaign：内容质量刷新（运行定位符 `content-quality-refresh-language-boundary-pilot-20260811-165341`）
- Worker 配置：20 / 20
- 执行面：`codex_cli`
- 自动监督进程：complete（PID 51876）
- Pilot 语义审计：`passed`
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
| 31 | worker-04 | project-0266271774faa0e1e875 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-04-item-0031` | promoted |
| 32 | worker-12 | project-0287d57d03161c5b768e | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-12-item-0032` | promoted |
| 33 | worker-09 | project-029999680ce6a54f573f | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-09-item-0033` | promoted |
| 34 | worker-13 | project-02a12323a1f816cb6994 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-13-item-0034` | promoted |
| 35 | worker-08 | project-02b1bed75d0c9c8a91e3 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-08-item-0035` | promoted |
| 36 | worker-14 | project-02b9690f48f75d9c71e4 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-14-item-0036` | promoted |
| 37 | worker-07 | project-02d31207b2c35b33373b | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-07-item-0037` | promoted |
| 38 | worker-01 | project-02ee0814ee0639d337d0 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-01-item-0038` | promoted |
| 39 | worker-15 | project-03222cd275bff9cf1c60 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-15-item-0039` | promoted |
| 40 | worker-06 | project-03378eba7431fc4863f6 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-06-item-0040` | promoted |

## 最近检查点

| 时间 | 步骤 | Campaign | 结果 | 说明 |
| --- | --- | --- | --- | --- |
| 2026-08-11T08:54:27.539653+00:00 | AutomatedWorkerStart | content-quality-refresh-language-boundary-pilot-20260811-165341 | success | 已启动 20 槽程序 Worker；单项目独立 Codex 上下文，完成后自动 Finalize 并立即补位。 |
| 2026-08-11T09:06:39.725284+00:00 | AutomatedWorkerRun | content-quality-refresh-language-boundary-pilot-20260811-165341 | success | Automatic campaign completed 40/40. |
| 2026-08-11T11:06:58.930966+00:00 | PilotSemanticAudit | content-quality-refresh-language-boundary-pilot-20260811-165341 | success | 已逐项审读40个项目的上游简介、prior与新Analysis、Evidence/Claims、全部业务产品技术自由文本、Brief及自检；项目身份、证据边界、已知能力保留和中文自然度均通过。跨项目one_sentence覆盖输入输出、工作流、场景、产品定义及历史状态等多种切入，未收敛为面向—通过—帮助或项目名+把/将能力的批量骨架，且每项均含可辨识的真实能力或状态。 |

## 当前门禁

- Pilot 必须 40/40 晋级，并由 Main Session 逐项确认语言、项目信息、证据边界和句式多样性。
- 逐项与跨项目审计通过后必须执行 InsightRefreshAudit，才解除 Pilot 当前目录隔离。
- 任一系统性缺陷先更新 Prompt/流程并重跑 Pilot；不得带缺陷进入全量 Campaign。
- 全量完成后只 Compile 一次，再刷新必要的 Macro/趋势报告。
