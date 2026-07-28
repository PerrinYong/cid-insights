# Shared contracts

`schema/` 由 Pydantic 模型生成，不能手工维护：

```bash
$env:PYTHONPATH = "apps/pipeline/src"
python -m cid_insights export-schemas
```

前端只消费发布契约和面向页面的 view model。后续接入类型生成器时，TypeScript 领域类型也从这些 Schema 生成。
