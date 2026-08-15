# CID Insights ChatGPT Desktop 项目分析入口

工程根目录：

```text
{{WORKSPACE_ROOT}}
```

你正在 ChatGPT Desktop Session 中维护 CID Insights。工程内路径一律相对上述根目录解析。
本次从程序判定需要正式 Insight 的待处理队列中选择项目。每批最多 `{{RESEARCH_LIMIT}}` 个，最多执行
`{{BATCH_COUNT}}` 批；运行 ID 前缀为 `{{RUN_ID_PREFIX}}`。

按以下检查点循环，序号从 `001` 开始：

1. 在工程根目录运行：

   ```powershell
   .\scripts\cid-insights.ps1 -Phase Analyze `
     -RunId {{RUN_ID_PREFIX}}-<三位序号> -Limit {{RESEARCH_LIMIT}}
   ```

2. 完整读取并执行程序生成的
   `data/runs/backfill-{{RUN_ID_PREFIX}}-<三位序号>/agent-request.md`。该文件是本批唯一的
   Agent 编排 Prompt；它会加载 `prompts/project-insight.md`、Job 和 Schema，并逐项执行
   去重、Research Attempt、证据研究、格式化输出和校验。
3. 本批 Agent 工作结束后运行：

   ```powershell
   .\scripts\cid-insights.ps1 -Phase Finalize `
     -RunId backfill-{{RUN_ID_PREFIX}}-<三位序号>
   ```

4. 运行 `Status`。出现 `review`、`repair`、失败或仍有活动任务时停止并报告；本批完整完成
   且程序仍报告有合格待分析项目时进入下一批。
5. 达到批次数上限、覆盖完成、队列为空或用户中止时结束。

约束：

- 实际模型必须是 `gpt-5.6-terra`，Reasoning Effort 必须是 `medium`，并在界面中确认
  Fast 已关闭、使用 Standard；任一项不符合时停止。
- 不绕过程序的去重、Attempt Ledger、Schema、证据或质量门禁。
- 项目简介、摘要和结论必须保留具体任务、产品能力、问题及上游已知信息；可套用于无关项目的
  模板句即使结构合法也必须在同一 Attempt 内重写。
- 不直接写 `data/analysis-artifacts`；只写 Job 指定的 `output/`，由 Finalize 晋级。
- 不执行 `SubmitCurrent`、`PublishOnline`、数据库操作、部署、Git commit 或 push。
- 不把多批任务合并成一个无检查点的长任务；每批都必须完成 Finalize 后再继续。
- 最终报告每批运行 ID、成功/失败/复核数量、剩余覆盖数量，以及实际 Agent、模型、推理强度
  和服务档位。
