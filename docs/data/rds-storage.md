# 阿里云 RDS 数据存储

> 状态：框架已实现；RDS 实例、网络和生产凭据待 Owner 配置

## 1. 作用

RDS 保存四类长期数据：

| 数据层 | PostgreSQL Schema | 内容 |
| --- | --- | --- |
| 原始数据 | `cid_raw` | 上游 revision、原始 Markdown 文件、SHA-256 和采集时间 |
| 清洗与格式化数据 | `cid_core` | 开发者、项目、规范 URL、状态、来源记录、属性和解析问题 |
| LLM Insight | `cid_insight` | Project Analysis、Agent、精确 Model、Prompt、Evidence、来源快照和审核 |
| 编译与呈现数据 | `cid_analytics` | 发布版本、Web JSON、指标、关联/趋势、Insight Candidate、Macro Insight Job / Report 及模型证明 |

`cid_ops` 记录数据库迁移和每次同步的状态、版本、计数与失败原因。

本地 `data/` 不会被删除。它继续承担 Agent 文件交接、不可变审计、DuckDB / Parquet 计算
和故障恢复；生产查询和长期持久化以 RDS 为准。线上 Web 只通过后端 API 查询 RDS。

## 2. 为什么选择 PostgreSQL

目标版本是阿里云 RDS PostgreSQL 17，最低兼容 PostgreSQL 16。关系字段提供稳定约束和
索引，JSONB 保存完整的 Pydantic 契约，使新字段可以先进入版本化 Payload，再按真实查询
需求提升为关系列。

阿里云当前支持 PostgreSQL 16、17 和 18，并按 PostgreSQL 社区生命周期维护版本：
[RDS PostgreSQL 版本生命周期](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/lifecycles-of-major-engine-versions)。

## 3. 实例准备

Owner 在阿里云完成：

1. 创建 RDS PostgreSQL 17 实例和 `cid_insights` 数据库；
2. 让 ECS 与 RDS 位于同地域、同 VPC；
3. 将应用服务器私网 IP 加入 RDS 白名单；
4. 启用 TLS，下载 CA 证书；
5. 创建 Migration、Writer 和只读 Web 账户；
6. 配置自动备份、时间点恢复、监控和告警。

阿里云建议生产使用私网连接；公网地址默认不开放，并应受 IP 白名单限制：
[连接与网络](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/connections-and-networks/)、
[配置 IP 白名单](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-postgresql-instance)。

## 4. 本地环境

凭据只写入环境变量，不写入仓库：

```powershell
$env:CID_RDS_DSN = "postgresql://cid_writer:<password>@<private-endpoint>:5432/cid_insights"
$env:CID_RDS_SSLMODE = "verify-full"
$env:CID_RDS_SSLROOTCERT = "C:\secure\aliyun-rds-ca.pem"
$env:CID_RDS_REQUIRED = "false"
```

macOS / Linux：

```sh
export CID_RDS_DSN='postgresql://cid_writer:<password>@<private-endpoint>:5432/cid_insights'
export CID_RDS_SSLMODE='verify-full'
export CID_RDS_SSLROOTCERT='/secure/aliyun-rds-ca.pem'
export CID_RDS_REQUIRED='false'
```

连接由 Psycopg 3 管理，写入使用明确事务。DSN、密码和证书不得提交或打印。

## 5. 操作入口

首次创建或升级数据库：

```powershell
.\scripts\cid-insights.ps1 -Phase DatabaseMigrate
```

把当前原始、格式化、Insight 和 Serving 数据同步到 RDS：

```powershell
.\scripts\cid-insights.ps1 -Phase DatabaseSync
```

查看迁移、当前发布版本和各层行数：

```powershell
.\scripts\cid-insights.ps1 -Phase DatabaseStatus
```

macOS / Linux 和 Windows BAT 使用同一阶段名的小写形式：

```sh
./scripts/cid-insights.sh databasemigrate
./scripts/cid-insights.sh databasesync
./scripts/cid-insights.sh databasestatus
```

```bat
scripts\cid-insights.bat databasemigrate
scripts\cid-insights.bat databasesync
scripts\cid-insights.bat databasestatus
```

`DatabaseMigrate`、`DatabaseSync` 和 `DatabaseStatus` 是受信维护环境使用的直连入口，服务于
首次装载、灾难恢复和数据库对账。为保持已有控制命令兼容，`Finalize` / `Compile` 在显式
配置 `CID_RDS_DSN` 的可信维护环境中仍可调用该入口；本地 ChatGPT 生产环境不应配置生产
Writer DSN。

日常生产发布的标准路径是“本地校验 → 上传客户端 → FastAPI → RDS”。生产 API 环境设置
`CID_RDS_REQUIRED=true`；此时缺少 DSN 或同步失败必须使操作失败并支持幂等重试。

## 6. 线上上传接口

本地 LLM 与 Python 流水线不直接持有生产 Writer 数据库账户。完成校验后，使用 HTTPS
上传接口：

| 接口 | 写入层 | 前置依赖 |
| --- | --- | --- |
| `POST /api/v1/submissions/raw-snapshots` | `cid_raw` | 无 |
| `POST /api/v1/submissions/normalized-snapshots` | `cid_core` | 对应 Raw Snapshot |
| `POST /api/v1/submissions/project-insights` | `cid_insight` | 对应 Canonical Project |
| `POST /api/v1/submissions/publications` | `cid_analytics` | 本地编译和质量门槛通过 |
| `POST /api/v1/submissions/macro-insights` | `cid_analytics` | 对应 Publication |

每次写入必须提供 Bearer Token、稳定 `Idempotency-Key`、Pydantic 契约和内容 SHA-256。
Project / Macro Insight 还必须记录 Agent、精确模型、Prompt 和数据版本。回执写入
`cid_ops.api_submissions`；同一幂等键不能用于不同内容。

当前 Publication 整包约 22 MiB，API 默认上限为 64 MiB。ECS 反向代理必须配置相同或更小
且明确的请求体上限；数据包接近上限时再升级为分片协议。

```powershell
$env:CID_API_BASE_URL = "https://api.cid.example.com"
$env:CID_API_WRITE_TOKEN = "<secret>"

.\scripts\cid-insights-upload.ps1 capture-source
.\scripts\cid-insights-upload.ps1 project-insight <analysis-directory>
.\scripts\cid-insights-upload.ps1 publication <serving-manifest>
.\scripts\cid-insights-upload.ps1 macro-insight <macro-report-directory>
```

## 7. 上游原始数据策略

不把上游完整 Markdown 按日提交回本仓库。采用：

```text
ECS cron / Owner 手动命令
  → 浅克隆上游指定分支
  → 固定 revision，生成 Raw Snapshot
  → 确定性解析与身份规则，生成 Normalized Snapshot
  → 先上传 cid_raw，再上传 cid_core
```

RDS 保存原始文件内容、revision、文件路径、字节数和 SHA-256。仓库只保存来源清单、解析器、
身份规则、Schema、ECS 同步脚本和测试，避免 Git 体积增长与自动提交噪声。

生产调度由 ECS cron 调用 `scripts/cid-insights-sync-upstream.sh`。安装 crontab 前先用同一
脚本人工验收；同步任务与本地 LLM 自动化是否启用相互独立。

## 8. 同步语义

- 每次同步先执行版本化 Migration；
- 原始快照、Project Analysis、Macro Insight 和发布版本使用稳定 ID 与 SHA-256 去重；
- 同一稳定 ID 对应不同内容时直接失败，不覆盖不可变历史；
- 清洗后的当前项目和开发者使用确定性 Upsert；
- Source Record 和解析问题按 Source Snapshot 保留历史版本，项目和开发者以
  `is_current` 及 current view 区分当前集合；
- 一次同步的数据写入位于同一事务中，失败时整体回滚；
- 成功或失败记录写入 `cid_ops.sync_runs`；
- LLM 不能绕过程序直接写表；
- 浏览器不能直接连接 RDS。

## 9. 当前未验证项

代码和迁移已通过本地单元、格式和完整工程回归，但当前工作区没有 RDS 凭据，也没有运行中
的本地 PostgreSQL / Docker，因此尚未执行真实 RDS Migration 和全量数据同步。实例就绪后
必须依次运行 `DatabaseMigrate → DatabaseSync → DatabaseStatus`，并对行数、版本和备份
进行首次验收。

Migration `0002_macro_insights.sql` 已加入 Macro Insight 表，`0003_api_submissions.sql`
已加入上传幂等回执。当前未验证项包括实际阿里云实例上的 Migration、全量上传、ECS API、
只读查询账户和备份恢复演练。
