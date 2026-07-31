# ADR 0008：阿里云 RDS PostgreSQL 作为生产持久化层

- 状态：Superseded；由 ADR 0011 取代
- 日期：2026-07-30
- 决策者：Project Owner

## 背景

CID Insights 需要长期保存原始来源、清洗后的规范数据、带模型来源的项目 Insight，以及
面向 Web 的统计和聚合洞察。Git 和本地文件适合 Agent 工作、审计与恢复，但不适合作为未来
在线产品的唯一查询和持久化设施。

## 决策

1. 采用阿里云 RDS for PostgreSQL 17，代码最低兼容 PostgreSQL 16。
2. RDS 是生产持久化层；本地不可变文件继续作为 Agent 工作区、审计证据、构建输入和灾难
   恢复资产。
3. 数据按职责分为五个 PostgreSQL Schema：
   - `cid_raw`：上游快照和原始文件；
   - `cid_core`：开发者、项目、格式化来源记录和解析问题；
   - `cid_insight`：LLM 分析、Agent / Model、Evidence 和来源快照；
   - `cid_analytics`：发布版本、统计指标、Insight Candidate 和最终 Web 文档；
   - `cid_ops`：迁移与同步运行记录。
4. Agent 不能直写数据库。只有通过 Schema、证据和质量校验的正式资产，才由确定性程序在
   单个事务中同步到 RDS。
5. 数据版本、来源快照和分析版本保持不可变；重复同步幂等，内容哈希冲突直接失败。
6. DuckDB / Parquet 继续承担本地统计计算和 SQL 对账，不与 RDS 重复实现分析规则。
7. 正式环境通过 VPC 私网访问 RDS，使用 IP 白名单和 TLS；凭据只存放在本地环境或部署
   Secret，不进入 Git。

## 影响

- 日常生产由本地确定性上传客户端经认证 API 写入 RDS；本地 Agent 环境不持有生产
  Writer DSN；
- `Finalize` 和 `Compile` 负责生成并校验可上传资产，不以直连生产 RDS 作为完成条件；
- `DatabaseMigrate`、`DatabaseSync` 和 `DatabaseStatus` 只用于 ECS、数据库维护主机等
  可信环境中的迁移、恢复和对账；
- `CID_RDS_REQUIRED=true` 只适用于明确承担数据库写入的 API 或维护环境；
- 未来 Web 后端可以读取 `cid_analytics` 和经过授权的 `cid_core / cid_insight`，不读取
  Agent 运行目录；
- 数据库迁移是前向、版本化和可审计的，不在应用启动时隐式改表；
- 没有 RDS 凭据时，本地开发和验证仍可运行，但不代表生产持久化已完成。

## 安全边界

- 生产优先使用 RDS 私网地址，不长期开放公网地址；
- Writer、Reader 和 Migration 权限分离；
- 浏览器永远不直接连接 RDS；
- 日志不得打印 DSN、密码或证书内容；
- 数据库备份、时间点恢复、监控和告警在实例开通后由阿里云控制台配置。

## 后续决策

生产写入边界、ECS 上游同步和本地分析结果提交方式见
[ADR 0010](0010-separate-web-api-and-online-submission.md)。ADR 0010 与本决策冲突时，以
ADR 0010 为准。

数据库引擎、增量存储和 Web Release 语义已由
[ADR 0011](0011-rds-mysql-incremental-storage-and-web-release.md)重新决策。本文只保留为
历史背景，不再作为目标实现依据。

## 替代方案

### 仅使用 Git、JSON、DuckDB 和 Parquet

适合离线构建，但不利于未来后端查询、权限隔离、持续备份和在线演进，不采用为唯一生产
存储。

### RDS MySQL

可以满足基础关系存储，但 PostgreSQL 的 JSONB、约束和复杂查询更适合当前版本化契约与
分析结果模型，不采用。

### 让 Agent 直接写数据库

会绕过幂等、校验、审核和发布边界，不采用。
