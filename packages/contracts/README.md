# Shared contracts

`schema/` 由 Pydantic 模型生成，不能手工维护：

```bash
$env:PYTHONPATH = "pipeline/src"
python -m cid_insights export-schemas
```

前端只消费发布契约和面向页面的 view model。后续接入类型生成器时，TypeScript 领域类型也从这些 Schema 生成。

身份治理由两个公开契约组成：

- `project-identity-policy.schema.json`：版本化、可撤销的合并或保持独立决策；
- `identity-review.schema.json`：每次来源准备产生的候选、处置和质量汇总。

`research-attempts.schema.json` 约束单个 Analysis Job 的研究尝试、失败原因、超时状态、
部分输出归档和 Owner 额外重试授权。它记录执行生命周期，不替代
`agent-run.schema.json` 中实际 Agent、模型和研究结果来源证明。

`analysis-execution.schema.json` 是正式 Analysis Artifact 的执行索引。它连接
Analysis Job、研究运行、触发模式、触发入口、请求与完成时间、实际 Agent / LLM 模型、
执行界面、正式结果目录和文件清单，使指定项目、增量队列和定时任务使用同一套可审计
记录。

`project-analysis.schema.json` 的当前写入版本为 2.2。业务视角显式保存现实问题和需求来源，
并以 `human_need_tags` 分类人类需要；技术视角显式保存技术问题、技术栈事实/推断，并以
`technical_domain_tags`、`technical_layer_tags` 分类技术范围和层级。2.0 / 2.1 只用于读取
历史资产，不能作为当前正式覆盖的新产物。

`analytical-snapshot-manifest.schema.json` 描述每个 DuckDB / Parquet 分析版本的
catalog、关系表、行数、校验和与 SQL 对账结果。它约束可重建分析产物，不替代
Source Record 或 Analysis Artifact 事实来源。
