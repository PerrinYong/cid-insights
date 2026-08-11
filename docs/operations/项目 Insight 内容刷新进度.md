# Project Insight 内容刷新进度

> 本文由 `InsightRefreshProgress` 确定性更新；采用固定模板并仅保留最近 10 条分配和事件。

- 快照时间：`2026-08-11T08:54:27.539653+00:00`
- 当前 Prompt：`project-research-2.18`
- 当前 Campaign：内容质量刷新（运行定位符 `content-quality-refresh-language-boundary-pilot-20260811-165341`）
- Worker 配置：20 / 20
- 执行面：`codex_cli`
- 自动监督进程：launching（PID 45420）
- Pilot 语义审计：`pending`
- Campaign 目标：40
- 已分配：20
- 已晋级：0
- 活动中：20
- 待分配：20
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
| 11 | worker-11 | project-0102628b003366374831 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-11-item-0011` | queued |
| 12 | worker-12 | project-010b2bd3b14ffc3e6149 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-12-item-0012` | queued |
| 13 | worker-13 | project-011b17f0b4ebf4407e51 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-13-item-0013` | queued |
| 14 | worker-14 | project-011c6b5dc56b9233b681 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-14-item-0014` | queued |
| 15 | worker-15 | project-011dd4e0a6b7faf16530 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-15-item-0015` | queued |
| 16 | worker-16 | project-01338611b82c1253c98e | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-16-item-0016` | queued |
| 17 | worker-17 | project-0134d6816ee765d53d3b | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-17-item-0017` | queued |
| 18 | worker-18 | project-014913a39ed5c3819a68 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-18-item-0018` | queued |
| 19 | worker-19 | project-0182790332b82488d0ca | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-19-item-0019` | queued |
| 20 | worker-20 | project-01d6e97c65d268fbe690 | `analysis-content-quality-refresh-language-boundary-pilot-20260811-165341-worker-20-item-0020` | queued |

## 最近检查点

| 时间 | 步骤 | Campaign | 结果 | 说明 |
| --- | --- | --- | --- | --- |
| 2026-08-11T08:54:27.539653+00:00 | AutomatedWorkerStart | content-quality-refresh-language-boundary-pilot-20260811-165341 | success | 已启动 20 槽程序 Worker；单项目独立 Codex 上下文，完成后自动 Finalize 并立即补位。 |

## 当前门禁

- Pilot 必须 40/40 晋级，并由 Main Session 逐项确认语言、项目信息、证据边界和句式多样性。
- 逐项与跨项目审计通过后必须执行 InsightRefreshAudit，才解除 Pilot 当前目录隔离。
- 任一系统性缺陷先更新 Prompt/流程并重跑 Pilot；不得带缺陷进入全量 Campaign。
- 全量完成后只 Compile 一次，再刷新必要的 Macro/趋势报告。
