# CID Insights API

> 当前实现：RDS MySQL 8、分层增量提交和轻量 Web Release，见
> [ADR 0011](../../docs/adr/0011-rds-mysql-incremental-storage-and-web-release.md)与
> [ADR 0013](../../docs/adr/0013-two-layer-project-framework.md)。API、RDS 与 Web 已上线；实时状态
> 以控制面检查为准。

CID Insights 的独立后端服务，提供：

- Vue Web 使用的公开只读发布接口；
- `GET /sitemap.xml` 和 `HEAD /sitemap.xml`，按当前 Web Release 生成站点地图。
  主域取自部署注入的 `CID_API_BASE_URL`。响应头 `X-CID-Release` 标识版本，缺少必需文档、
  版本错配或当前指针不可读时返回 503。每个 API 进程仅缓存一份当前 XML；
- 管理员令牌保护的数据质量、方法、版本与完整成果对账接口；
- 当前 Web Release 引用的已验证报告列表与报告详情接口；
- 原始上游快照和规范化快照上传接口；
- 本地 Project Insight、周期 Analytics、Insight Report 和 Web Release 上传接口；
- 基于 `Idempotency-Key`、内容哈希和稳定资源 ID 的幂等写入；
- Agent、精确模型版本、Prompt、证据和数据版本的完整来源记录。

模块边界：

- `app.py`：HTTP 路由、异常映射和应用装配；
- `dependencies.py`：Store 可用性、写入认证与独立管理员认证依赖；
- `contracts.py`：线上提交协议及跨字段完整性校验；
- `submission_artifacts.py`：从本地产物构造提交协议；
- `client.py`：HTTP 提交与命令行入口；
- `store.py`：读写 API 使用的 MySQL 增量持久化边界。
- `database/mysql.py`：MySQL 配置、连接、Migration 与数据库状态；
- `database/migrations/`：只由产品层执行的版本化 SQL；
- `cli.py`：`cid-insights-product` 数据库维护入口。

本地启动：

```powershell
$env:CID_MYSQL_DSN = "mysql://cid_writer:<secret>@<rds-private-host>:3306/cid_insights"
$env:CID_MYSQL_SSLMODE = "verify-full"
$env:CID_MYSQL_SSLROOTCERT = "C:\secure\aliyun-rds-ca.pem"
$env:CID_API_WRITE_TOKEN = "<至少 32 字符的随机令牌>"
$env:CID_API_ADMIN_TOKEN = "<至少 32 字符且不同于写入令牌的随机令牌>"
$env:CID_API_CORS_ORIGINS = "http://localhost:4173,https://cid.example.com"
$env:CID_API_MAX_UPLOAD_BYTES = "67108864"

uv run cid-insights-product database-migrate
uv run uvicorn cid_insights_api.app:app --host 127.0.0.1 --port 8080
```

生产环境应由 ECS 反向代理提供 HTTPS。写接口不得暴露匿名访问，RDS 只允许 API 服务和
维护环境通过私网连接。服务端日志不得记录 Bearer Token、完整请求体或未公开分析内容；
契约错误响应也不会回显提交数据。

Web Release 上传包含一次当前 Serving 投影，以便现有前端 GET 协议直接读取；数据库在事务中
替换 `web_current_documents`，只保留一份当前投影。`web_releases` 历史表只保存轻量版本、
Analytics 和 Report 引用，不为每次发布复制全部项目详情。反向代理请求体上限应与
`CID_API_MAX_UPLOAD_BYTES` 一致（默认 64 MiB）。

新实例初始化与正式提交顺序：

```text
DatabaseMigrate（只建表）
  → 启动 API
  → SubmitCurrent（Raw → Normalized → Project Insight → Analytics → Report → Web Release）
```

后续增量写入继续使用相同资源 API，不使用直连数据库的目录同步。`ApiStore` 是数据库无关
端口；未来若迁移 PostgreSQL，新增 Store Adapter 与 Migration 即可，不在当前版本维护
PostgreSQL 别名、SQL 或双实现。

Report 不是 Agent 草稿直传：Agent 输出固定为 `pending_validation`，`MacroFinalize` 复算
Typed Reference、方向、证据等级和受限措辞并生成 `validated` 不可变报告。Report 接口只接受
`validated` 报告，Web Release 也会再次检查数据库验证状态。

公开读取入口为 `GET /api/v1/reports` 和 `GET /api/v1/reports/{report_id}`；列表只返回当前
Web Release 引用、仍为 `validated` 且非周度的报告，详情接口不会暴露未验证或周度报告。数据质量、
版本历史和完整 Coverage Manifest 只能通过
`GET /api/v1/admin/web-releases/current/documents/{document_path}` 读取，并要求独立
`CID_API_ADMIN_TOKEN`。管理员令牌只保存在浏览器 `sessionStorage`，不得写入 `VITE_*`、URL、
localStorage 或镜像。

本地完整编译后一键发布：

```powershell
.\scripts\cid-insights.ps1 -Phase PublishOnline -Target all
```

首次装载全套当前数据：

```powershell
.\scripts\cid-insights.ps1 -Phase SubmitCurrent -Target all
```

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

环境文件必须由生产服务账号独占读取。定时任务安装、锁和日志要求见
[`构建与部署`](../../docs/operations/构建与部署.md)。
