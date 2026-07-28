# CID Insights Pipeline

这里是 V1.1 的新数据生产骨架。它提供领域契约、每日运行状态机、分析任务目录、Agent 结果校验和 JSON Schema 导出；抓取、解析、研究执行、DuckDB 指标与生产发布留给后续垂直切片实现。

```bash
$env:PYTHONPATH = "apps/pipeline/src"
python -m cid_insights export-schemas
python -m cid_insights scaffold-run --run-id local-demo
python -m cid_insights validate-bundle --directory tests/fixtures/analysis-bundle
```

旧的 DeepSeek 批处理原型保存在 `legacy/2025-prototype/`，不会被新包导入。
