# CID Insights 手动项目 Insight 任务

在当前本地仓库中，只处理运行 `{{RUN_ID}}` 的待研究项目，本次最多处理
`{{RESEARCH_LIMIT}}` 个 Job。

开始前完整读取并严格执行：

- `config/prompts/project-research-v2.md`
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
4. 按固定 Schema 生成项目分析、Brief、Evidence、来源快照和 Agent Run 1.1。
   `agent-run.json` 必须记录实际 `agent`、`model`、`reasoning_effort`、Prompt、
   Schema、Taxonomy、输入指纹和真实 UTC 时间。
5. 对每个 Bundle 执行带 Analysis Job 的 `validate-bundle`。通过后执行
   `finish-research-attempt --outcome success`；明确失败时使用受控错误码完成失败尝试，
   不覆盖其他项目。
6. 不执行 `process-run`、`publish-run`、`publish-approved`、`build-serving`、
   `build-analytical`、`publish-web-data`、前端构建、Git commit 或 push。
7. 完成后只报告成功、失败、仍待处理和需要人工复核的 Job 数，以及实际 Agent、模型和
   推理强度。确定性校验、合并、分析和编译由 Owner 随后运行 `Finalize`。
