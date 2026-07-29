# Shared contracts

`schema/` 由 Pydantic 模型生成，不能手工维护：

```bash
$env:PYTHONPATH = "apps/pipeline/src"
python -m cid_insights export-schemas
```

前端只消费发布契约和面向页面的 view model。后续接入类型生成器时，TypeScript 领域类型也从这些 Schema 生成。

身份治理由两个公开契约组成：

- `project-identity-policy.schema.json`：版本化、可撤销的合并或保持独立决策；
- `identity-review.schema.json`：每次来源准备产生的候选、处置和质量汇总。

`analytical-snapshot-manifest.schema.json` 描述每个 DuckDB / Parquet 分析版本的
catalog、关系表、行数、校验和与 SQL 对账结果。它约束可重建分析产物，不替代
Source Record 或 Analysis Artifact 事实来源。
