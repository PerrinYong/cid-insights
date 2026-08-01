# CID Insights 宏观 Insight 运行任务

工程根目录：

```text
{{WORKSPACE_ROOT}}
```

切换到该目录，读取：

- `data/macro-runs/{{MACRO_JOB_ID}}/macro-insight-job.json`
- `prompts/macro-insight.md`
- Job 指定的输入文件
- `packages/contracts/schema/macro-insight-report.schema.json`
- `packages/contracts/schema/macro-evidence-map.schema.json`
- `packages/contracts/schema/macro-agent-run.schema.json`

执行界面：`{{EXECUTION_SURFACE}}`。

约束：

1. 实际使用 `gpt-5.6-sol`、`medium`、Standard（非 Fast）；不符合时停止，不得伪造记录。
2. 输入是确定性统计产物；不联网、不重算、不修改、不引入外部数字。
3. 同时输出业务/产品/商业、社会需求、技术实现/技术栈视角。
4. 每个 Claim 必须绑定可复算的 Metric、Matrix 或 Insight Candidate。
5. 只写 Job 的输出目录，不修改单项目分析、统计、RDS、Web 或历史报告。
6. 完成后运行：

   ```text
   uv run python -m cid_insights validate-macro-insight --repository-root . --job data/macro-runs/{{MACRO_JOB_ID}}/macro-insight-job.json --output-directory data/macro-runs/{{MACRO_JOB_ID}}/output
   ```

   不执行 Promote、在线提交或发布。
7. `agent-run.json` 使用 Macro Agent Run 1.1，记录 `service_tier=standard`；
   `orchestration_prompt` 写 `prompts/macro-insight-run.md`。

结束时报告 Report ID、数据版本、Claim 数、校验结果，以及实际 Agent、模型、推理强度和服务档位。
