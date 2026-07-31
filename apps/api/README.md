# CID Insights API

CID Insights 的独立后端服务，提供：

- Vue Web 使用的公开只读发布接口；
- 原始上游快照和规范化快照上传接口；
- 本地 Project Insight、Macro Insight 和编译发布包上传接口；
- 基于 `Idempotency-Key`、内容哈希和稳定资源 ID 的幂等写入；
- Agent、精确模型版本、Prompt、证据和数据版本的完整来源记录。

模块边界：

- `app.py`：HTTP 路由、异常映射和应用装配；
- `dependencies.py`：RDS 可用性与写入认证依赖；
- `contracts.py`：线上提交协议及跨字段完整性校验；
- `submission_artifacts.py`：从本地产物构造提交协议；
- `client.py`：HTTP 提交与命令行入口；
- `store.py`：读写 API 使用的 PostgreSQL 持久化边界。

本地启动：

```powershell
$env:CID_RDS_DSN = "postgresql://..."
$env:CID_RDS_SSLMODE = "verify-full"
$env:CID_RDS_SSLROOTCERT = "C:\secure\aliyun-rds-ca.pem"
$env:CID_API_WRITE_TOKEN = "<至少 32 字符的随机令牌>"
$env:CID_API_CORS_ORIGINS = "http://localhost:4173,https://cid.example.com"
$env:CID_API_MAX_UPLOAD_BYTES = "67108864"

uv run python -m cid_insights rds-migrate
uv run uvicorn cid_insights_api.app:app --host 127.0.0.1 --port 8080
```

生产环境应由 ECS 反向代理提供 HTTPS。写接口不得暴露匿名访问，RDS 只允许 API 服务和
维护环境通过私网连接。服务端日志不得记录 Bearer Token、完整请求体或未公开分析内容；
契约错误响应也不会回显提交数据。

当前 Publication 采用一个不可变数据包提交，已发布样本约 22 MiB。ECS 反向代理的请求体
上限应与 `CID_API_MAX_UPLOAD_BYTES` 一致（默认 64 MiB）；超过阈值后再引入分片上传，
不在首阶段同时维护两种协议。

## ECS 上游同步

生产环境不使用 GitHub Actions 获取上游数据。ECS cron 调用
`scripts/cid-insights-sync-upstream.sh`，脚本先上传不可变 Raw Snapshot，再上传确定性
Normalized Snapshot。它通过 loopback API 复用正式认证、校验、幂等和审计边界，不直接
写 RDS。

脚本默认读取 `/etc/cid-insights/sync-upstream.env`，该文件至少包含：

```dotenv
CID_API_BASE_URL=http://127.0.0.1:8080
CID_API_WRITE_TOKEN=<至少 32 字符的独立同步令牌>
```

环境文件必须由生产服务账号独占读取。定时任务安装步骤、锁和日志要求见
[`Owner 日常维护手册`](../../docs/operations/owner-daily-workflow.md#step-37把本地结果提交到线上)。
