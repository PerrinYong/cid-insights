# CID Insights Pipeline

这里是 V1.1 的确定性数据生产程序。它负责固定上游 revision、解析四个来源板面、
稳定身份、变化检测、Analysis Job、Agent 结果审查、正式分析晋级、基础指标、
交叉矩阵、关联规则、相似度、洞察候选、不可变 serving bundle、浏览器数据发布和
JSON Schema 导出。Codex / ChatGPT 负责研究任务；DuckDB / Parquet 持久分析表仍在
后续迭代。

```bash
$env:PYTHONPATH = "apps/pipeline/src"
python -m cid_insights export-schemas
python -m cid_insights scaffold-run --run-id local-demo
python -m cid_insights validate-bundle --directory tests/fixtures/analysis-bundle
python -m cid_insights prepare-run --run-id local-demo
python -m cid_insights process-run --run-directory data/runs/local-demo
python -m cid_insights publish-run --run-directory data/runs/local-demo
```
