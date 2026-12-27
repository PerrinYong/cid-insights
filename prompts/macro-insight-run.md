# CID Insights Macro Insight 运行任务

读取并完整执行：

- `data/macro-runs/{{MACRO_JOB_ID}}/macro-insight-job.json`
- `prompts/macro-insight.md`
- Job 指定的冻结输入
- Macro Report、Evidence Map 与 Agent Run 的 JSON Schema

执行界面：`{{EXECUTION_SURFACE}}`。

硬约束：

1. 使用 `gpt-6.3-astra`、`medium`、Standard（非 Fast）；不符合时停止，不伪造记录。
2. 只解释 Research Analytics 2.0；不联网、不计数、不重算、不修改统计。
3. 业务、技术和跨视角结论必须同时存在；Claim 区分观察、解释、假设和行动含义。
4. 数字只使用 typed metric reference；每个引用在 Evidence Map 中解析到精确标量。
5. 案例只从 Job 的代表项目集合选择；低覆盖、混杂或敏感性冲突必须进入限制。
6. 每个 Claim 和执行摘要必须通过信息密度替换测试：明确具体维度/群体、实际观察或变化、窗口
   和解释含义；可套用于任意指标的模板句即使引用合法也必须重写。没有具体结论时不生成 Claim。
7. 只写 Job 输出目录，不生成 Markdown，不修改项目 Insight、RDS、Web 或历史报告。
8. 完成后运行：

   ```text
   uv run python -m cid_insights validate-macro-insight --repository-root . --job data/macro-runs/{{MACRO_JOB_ID}}/macro-insight-job.json --output-directory data/macro-runs/{{MACRO_JOB_ID}}/output
   ```

   不执行 Promote、在线提交或发布。
9. `agent-run.json` 使用 Macro Agent Run 2.0，记录 `service_tier=standard`、
   `prompt_version=macro-insight-2.8`、`report_schema_version=2.1`、`status=success`；
   `macro-insight.json` 写入 `validation_status=pending_validation`。

结束时报告 Report ID、Analytics Run ID、Claim 数、引用数、校验结果及实际模型配置。
