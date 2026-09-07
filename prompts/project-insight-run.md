# CID Insights 单项目 Insight 运行任务

工程根目录：

```text
{{WORKSPACE_ROOT}}
```

切换到该目录；工程内路径一律相对该目录解析。只处理运行 `{{RUN_ID}}` 的待研究项目，
最多 `{{RESEARCH_LIMIT}}` 个 Job。执行界面：`{{EXECUTION_SURFACE}}`。

本运行由控制面以以下不可变参数启动：模型 `{{MODEL}}`、推理强度 `{{REASONING_EFFORT}}`、
服务档位 `{{SERVICE_TIER}}`。CLI 子 Shell 不需要重新发现宿主模型；它必须核对这些运行级参数与
Job 的 `required_model`、`required_reasoning_effort`、`required_service_tier` 完全一致。

CLI 会提供 `CID_INSIGHTS_*` 环境变量；Desktop Session 没有环境变量时，使用上述绝对
根目录和工程内相对路径。

执行前完整读取：

- `prompts/project-insight.md`
- `config/schedules/daily.json`
- 每个 Job 的 `analysis-job.json`
- Job 指定的 JSON Schema
- 当 `analysis_mode=content_quality_refresh` 时，额外完整读取
  `prompts/project-insight-content-refresh-worker.md` 和
  `content-quality-self-review.schema.json`

约束：

1. 实际使用 `gpt-5.6-terra`、`medium`、Standard（非 Fast）；上述控制面参数或 Job 要求不符合时
   停止，不得伪造运行记录。
2. 只处理 `data/runs/{{RUN_ID}}/jobs/pending/`，不创建运行、不重算已分析项目。
   当前进程已经是 Research Worker；不得再次调用 `Research`、`Analyze`、`DesktopWorkers`、
   `InsightRefresh` 或任何带 `ExecuteAgent` 的控制面来启动嵌套 Agent。若末尾存在“程序分配的唯一
   Job”，只能直接处理该 Job，不扫描或领取其他 Job。
3. 每项开始前执行 `begin-research-attempt`；只有 `started_new_attempt=true` 才继续。
4. 先读取 Job 的 `analysis_mode`。Job 提供 prior analysis 时，把它作为隔离的只读研究上下文，
   只为证据缺口、冲突或关键状态补充研究；否则执行完整研究。两种模式均按
   `project-analysis-2.2` 同时输出业务/产品、商业模式、技术实现视角及证据。业务视角
   必须覆盖现实问题、需求来源与人类需要；技术视角必须覆盖技术问题、技术范畴、技术层级
   以及技术栈事实与推断。
5. 项目简介、摘要和全部分析字段必须通过 `prompts/project-insight.md` 的信息密度自检：保留
   上游已知信息，明确具体任务/场景、具体能力/工作流和具体问题/结果；可套用于无关项目的
   模板句即使 Schema 合法也必须重写。
6. `agent-run.json` 使用 Agent Run 1.2，记录实际 Agent、模型、推理强度、`service_tier`、
   执行界面、Prompt 与真实 UTC 时间。时间必须取自本次 Job 和
   `begin-research-attempt` 返回的 Attempt：`started_at` 不早于 Job 的 `requested_at`，
   `completed_at` 不早于 `started_at`，分析与 Evidence 时间均位于该区间内；不得复用旧任务
   时间或凭记忆填写；
   `orchestration_prompt` 写 `prompts/project-insight-run.md`，`prompt_version` 写
`project-research-2.18`。
7. 每项执行带 Job 的 `validate-bundle`；该命令同时检查 Schema、Job、Evidence 与受控 Taxonomy。
   失败时在同一 Attempt 内修正并重跑，通过后才以 success 完成 Research Attempt。该程序命令
   不判断自然语言具体性、真实性、项目归属或句式质量；语义通过只能来自本 Prompt 要求的 Agent
   第二遍审阅。
8. 不执行合并、统计、宏观 Insight、发布、前端构建、Git commit 或 push。

结束时只报告成功、失败、待处理、待复核数量，以及实际 Agent、模型、推理强度和服务档位。
