# CID Insights 单项目 Insight 运行任务（兼容入口）

工程根目录的绝对路径是：

```text
{{WORKSPACE_ROOT}}
```

先将工作目录切换到该目录。本文后续所有工程内路径均相对于这个工程根目录解析，不把
机器相关的绝对路径写入 Analysis Artifact。

只处理运行 `{{RUN_ID}}` 的待研究项目，本次最多处理 `{{RESEARCH_LIMIT}}` 个 Job。
本次执行界面是 `{{EXECUTION_SURFACE}}`。

命令行宿主会同时提供以下环境变量；ChatGPT Desktop Session 没有这些环境变量时，使用
上面的绝对工程根目录和本文中的相对路径，语义完全相同：

```text
CID_INSIGHTS_WORKSPACE_ROOT
CID_INSIGHTS_RUN_ID
CID_INSIGHTS_RUN_DIRECTORY
CID_INSIGHTS_PENDING_JOBS_DIRECTORY
CID_INSIGHTS_RESEARCH_PROMPT
CID_INSIGHTS_ORCHESTRATION_PROMPT
CID_INSIGHTS_HANDOFF_PATH
CID_INSIGHTS_RESEARCH_LIMIT
CID_INSIGHTS_EXECUTION_SURFACE
CID_INSIGHTS_AGENT_MODEL
CID_INSIGHTS_REASONING_EFFORT
PYTHONPATH
```

开始前完整读取并严格执行：

- `prompts/project-insight.md`
- `config/schedules/daily.json`
- 每个 Job 自己的 `analysis-job.json`
- `packages/contracts/schema/agent-run.schema.json`
- 其他由项目研究 Prompt 指定的公共 Schema

执行边界：

1. 当前 ChatGPT / Codex 任务必须实际使用 `gpt-5.6-sol`、推理强度 `medium`。如果当前
   宿主配置不符合，停止并报告；不得伪造 `agent-run.json`。
2. 只读取 `data/runs/{{RUN_ID}}/jobs/pending/` 中的 Job，不同步来源、不创建新运行、
   不执行历史回填。
3. 每个项目开始前执行 `begin-research-attempt`；只有
   `started_new_attempt=true` 才开始访问公开资料和写入。
   如果程序报告当前输入已经存在正式分析，必须跳过该项目，不得以任何方式绕过检查。
4. 按固定 Schema 生成项目分析、Brief、Evidence、来源快照和 Agent Run 1.1。
   `agent-run.json` 必须记录实际 `agent`、`model`、`reasoning_effort`、Prompt、
   Schema、Taxonomy、输入指纹、`execution_surface` 和真实 UTC 时间。执行界面必须
   使用本文声明的 `{{EXECUTION_SURFACE}}`，`orchestration_prompt` 必须写为
   `prompts/research-run.md`；不得根据 Agent 名称猜测。新控制面使用语义更明确的
   `prompts/project-insight-run.md`，本文件保留用于兼容已有自动化入口。
5. 对每个 Bundle 执行带 Analysis Job 的 `validate-bundle`。通过后执行
   `finish-research-attempt --outcome success`；明确失败时使用受控错误码完成失败尝试，
   不覆盖其他项目。
6. 不执行 `process-run`、`publish-run`、`publish-approved`、`build-serving`、
   `build-analytical`、`publish-web-data`、前端构建、Git commit 或 push。
7. 完成后只报告成功、失败、仍待处理和需要人工复核的 Job 数，以及实际 Agent、模型和
   推理强度。确定性校验、合并、分析和编译由 Owner 随后运行 `Finalize`。
