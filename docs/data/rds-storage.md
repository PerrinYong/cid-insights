# 阿里云 RDS MySQL 数据存储

> 实现状态：MySQL Migration、Store、增量 API 与控制面已实现，并完成真实 RDS 基础联调；
> 备份恢复、告警和长期容量仍需持续生产验收
> 决策依据：[ADR 0011](../adr/0011-rds-mysql-incremental-storage-and-web-release.md)

RDS 属于 Web 产品层：Store 与 Migration 的权威实现位于
`apps/api/src/cid_insights_api/database/`。数据生产与分析层只生成通过契约验证的资产，再经认证 API
提交；`pipeline/src/cid_insights/storage/` 仅保留旧命令兼容入口，不承载新实现。

## 1. 结论

生产数据库采用阿里云 RDS MySQL 8.0、InnoDB 和 `utf8mb4`；当前生产实例版本为 8.0.36。
数据库长期
保存领域数据和周期分析结果，不按天复制完整 Web Serving Bundle。

数据增长遵循三条规则：

1. 原始资料和项目只在真实变化时新增；
2. 单项目 Insight 只在首次分析或需要重分析时新增；
3. 统计和报告按周、月或明确专题保存，Web Release 只保存版本引用。

当前代码、Migration 和 API Store 使用 MySQL 8 方言与 PyMySQL。私网连接、Migration、认证
API、增量写入与公开读取已经在真实 RDS 上完成基础验收；仓库不保存生产凭据。TLS 配置、
最小权限、备份恢复、告警和容量仍必须在生产环境持续演练。

## 2. 数据层与写入节奏

| 逻辑层 | 主要内容 | 新增条件 |
| --- | --- | --- |
| Raw | 上游 revision、原始 Markdown、哈希、采集时间 | revision 或文件内容变化 |
| Core | Developer、Project、规范 URL、状态、来源记录、解析问题 | 项目新增或属性变化 |
| Project Insight | 分析正文、标签、Evidence、Agent、Model、Prompt、审核 | 首次、实质变化、质量升级或 Owner 指定 |
| Analytics | Analytics Run、Metric、Matrix、Trend、Chart Dataset | 每周、每月、专题或规则升级 |
| Reports | 周报、月报、趋势和专题报告及 LLM 运行证明 | 对应周期或专题完成 |
| Web Release | 当前 Web 引用的数据与报告版本 | 正式上线时 |
| Ops | Migration、API Submission 和失败审计 | 每次数据库操作 |

线上 Web 只通过 FastAPI 查询 RDS。本地 `data/` 承担活动 Agent 文件交接、current 契约证明、
DuckDB / Parquet 计算和故障恢复，不被 RDS 取代；已完成工作区不作为历史正文仓库。

## 3. 原始和规范数据

### Raw Source

每日任务可以检查上游，但不等于每日新增一份原始数据：

```text
检查上游 revision
  → 无变化：结束，不写数据库
  → 有变化：计算文件 SHA-256
  → 已存在内容：复用 Blob，只新增 revision 引用
  → 新内容：保存 Blob 和 revision 引用
```

目标实体：

```text
raw_source_revisions
raw_source_files
raw_content_blobs
```

`raw_content_blobs` 以 SHA-256 去重。Git revision、路径、字节数、抓取时间和 Manifest
单独保存，以便恢复任意真实来源版本。

### Normalized Project

`core_projects` 保存当前规范项目。只有名称、URL、状态、描述、开发者或来源身份等字段发生
变化时才执行 Upsert。需要审计时，由 `core_project_versions` 保存变化字段和来源 revision，
不复制全部未变化项目。

## 4. 单项目 Insight

每个项目至少有一份当前有效分析，但不会随 Web 发布重复复制。分析版本包含：

- `analysis_id`、`project_id` 和 `source_fingerprint`；
- Agent、精确 Model、Reasoning Effort、Service Tier、Prompt Version 和执行界面；
- 项目标签、现状、业务、商业模式和技术实现结论；
- Evidence、来源快照、质量结果和 Owner Review；
- `is_current` 或等价 current 指针。

只有项目首次出现、发生实质变化、旧结果低于质量门槛、分析体系升级或 Owner 指定时才新增
分析版本。DeepSeek、GPT-5、未知模型或缺少运行证明的旧结果不进入当前正式分析。

## 5. 程序统计与图表数据

所有可确定计算的内容由 Python / DuckDB 完成，MySQL 不在在线请求中重算：

- 项目、开发者和分析覆盖盘点；
- 领域、用户、Job To Be Done、产品形态、AI Role 和技术构成；
- 时间窗口、周期总体、置信区间、两期变化、FDR、来源调整趋势和敏感性分析；
- 交叉矩阵、关联、相似项目和代表项目；
- 图表直接消费的类别、序列、坐标、注释和限制。

每次计算形成冻结的 `analytics_run`，并保存：

```text
analytics_runs
analytics_period_populations
analytics_metric_definitions
analytics_metric_observations
analytics_comparisons
analytics_trend_results
analytics_matrices
analytics_chart_datasets
analytics_chart_specs
analytics_insight_candidates
```

观察按 ISO 周和自然月计算；当前未结束周期不进入正式比较。`period_populations` 保存周期分母，
观察按 snapshot 与非零周期稀疏存储；比较和模型在稀疏化前完成。统计方法、门槛和可复算规则见
[研究统计与 Macro Insight](research-analytics.md)。`analytics_chart_datasets` 与
`analytics_chart_specs` 是前端图表的唯一统计输入，前端只负责交互和呈现，不重新解释口径。
RDS 与本地 Serving 保存完整研究资产；Web current projection 只发布页面所需图表、候选及其
引用闭包，不复制未使用的观察表、全量关联规则和全量相似度到浏览器响应。
单份 Analytics 研究文档的上限为 128,000,000 个字符；整个请求另受 API 解压后字节上限约束。
该限制不适用于浏览器文档，后者仍不得超过 500,000 字节。发布前应先确认线上 API 已支持
当前研究文档大小，再提交统计包。
Analytics 提交还以 `compiled_document` 保存小型原始文档；超过安全 SQL 包大小的文档保存为一条
`compiled_document_manifest` 与多条确定性 `compiled_document_fragment`。分片携带原文 SHA-256、
JSON Pointer、数组起始下标和完整值，可无损重组，但不会把完整大文档作为单条 MySQL SQL 包发送。
Web Release 上传先提交 Manifest 生成内容寻址计划：已经存在于 Blob 表或同一 Release 暂存区的
SHA-256 正文直接复用，只为缺失哈希选择一份代表文档上传。缺失文档仍按有界请求批次暂存；每批
使用一次集合冲突检查与批量 Upsert，避免应用与异地 MySQL 之间为每份浏览器文档执行独立往返。
上传请求使用标准 gzip 内容编码，API 按解压后大小执行上限与契约校验。最终 Release 校验通过前，
staged 文档不会成为 current。

## 6. 周报、月报和趋势报告

### 生产节奏

| 内容 | 节奏 | 说明 |
| --- | --- | --- |
| 当前总体统计 | 每周 | 基于全部当前合格项目与 Insight |
| 周度统计和周报 | 每周一份 | 本周新增、变化、构成、弱信号和代表项目 |
| 月度统计和月报 | 每月一份 | 完整月份、对照窗口、业务和技术变化 |
| 趋势统计 | 每周或每月 | 程序计算窗口、变化和门槛 |
| 趋势洞察报告 | 有显著且可信变化时 | 可独立发布，也可并入周报或月报 |
| 专题报告 | 按需 | 领域、用户、产品机制或技术专题 |

每份报告由两部分组成：

1. **程序统计部分**：时间范围、样本量、Metric、Chart Dataset、代表项目和限制；
2. **LLM 解释部分**：业务、商业、社会、技术和跨视角说明，以及不确定性。

LLM 只能读取 `MacroPrepare` 从已冻结 `analytics_run_id` 裁剪的 `research-pack.json`。每项
结论必须以 Typed Reference 绑定 Metric、Comparison、Trend、Matrix、Chart 或代表项目；不得
重新计算或修改数字。程序解析引用、验证证据等级和受限措辞，并确定性编译 Markdown。报告保存
Agent、精确 Model、Reasoning、Service Tier、Prompt、Claim、Reference、Evidence Map 和验证状态。

Agent 生成的 `macro-insight.json` 固定为 `validation_status=pending_validation`。
`MacroFinalize` 复算引用、方向、证据等级和受限措辞，只有全部门禁通过才把候选报告写为
`validation_status=validated` 并替换同一报告范围的 current。数据库保存 `validation_status`，不保存日常 Owner 审批记录；
未验证报告不能进入 Report 上传与 Web Release。Migration 0007 将历史 `approved` 映射为
`validated`，其余旧审批状态标记为 `legacy_unvalidated`，不会伪装成当前待验证报告。

Web 前端通过 `GET /api/v1/reports` 读取当前 Web Release 的报告引用，通过
`GET /api/v1/reports/{report_id}` 下钻；两个入口都只返回 `validated` 报告。

实体使用 `report_insight_jobs` 与 `report_insight_reports`，`report_type` 支持 `weekly`、`monthly`、
`quarterly`、`trend` 和 `topic`。Research Analytics 2.0 对应 Migration
`0005_research_analytics_v2.sql`、`0006_research_measurement_contract.sql` 与
`0007_automatic_macro_validation.sql`。后者将旧报告审批列迁移为确定性验证状态。

## 7. Web Release，不保存每日完整 Publication

现有 Serving Bundle 是供网页直接消费的一组完整 JSON，包含项目列表、全部项目详情、统计、
趋势、报告和方法数据。它用于本地预览和静态部署；本地与 RDS 都只保留 current 正文。

`web_releases` 保存 current 引用和候选提交所需元数据：

```text
release_id
released_at
source_revision
project_dataset_fingerprint
analytics_run_id
report_ids
schema_version
status
```

`web_current_documents` 保存可替换的当前 Browser Projection，并由 `web_current_release`
原子切换指针。候选阶段的 `web_release_documents` 保存 Release、路径和内容哈希映射，
`web_release_document_blobs` 按 SHA-256 校验正文；切换成功后删除旧映射和不再被 current 引用的
Blob。完整 Analytics 仍由 `analytics_*` 表持久化，不进入浏览器文档。

上传时不把整份 Serving Bundle 放进一个请求。客户端先用 Manifest 请求 Upload Plan；API 按
SHA-256 返回持久 Blob 和同一 Release 暂存区都不存在的最小文档集合。客户端按约 8 MB 只将这些
正文分批写入 `web_release_staged_documents`，超过批次目标的单个冻结文档独立提交；每批都有稳定
内容寻址幂等键不依赖批次序号，因此部分成功后重新规划剩余正文不会与旧回执冲突。最后只提交
轻量 Manifest，API 在同一事务中核对“已存在 Blob + 本次暂存正文”完整覆盖
全部路径、字节数和 SHA-256，再建立完整版本映射、替换当前投影并切换指针，然后删除暂存数据。
同一内容出现在多个路径时只上传一次正文；未完整上传的批次不会影响线上当前版本。

Web Release 门禁拒绝 `canonical.json`、`projects.json`、完整 observations 和 association rules，
并限制每个文档最多 500 KB。项目分页、搜索索引、页面 Analytics、Chart Dataset 与下钻分片均由
确定性 Browser Projection 编译器生成。

因此正文存储增长取决于真实内容变化，发布频率主要增加轻量版本映射。

## 8. MySQL 物理设计

使用一个 `cid_insights` Database。逻辑层通过表名前缀表达，例如：

```text
raw_*
core_*
insight_*
analytics_*
report_*
web_*
ops_*
```

关键映射：

| 语义 | MySQL 实现 |
| --- | --- |
| 结构化 Payload | `JSON` |
| 原始 Markdown | `LONGTEXT` |
| 原始文件和 Evidence 内容 | `LONGBLOB` |
| 稳定 ID | 明确长度的 ASCII `VARCHAR` |
| 内容哈希 | `CHAR(64)` |
| UTC 时间 | `DATETIME(6)` |
| Upsert | 唯一键 + `ON DUPLICATE KEY UPDATE` |
| 单个 current | 生成列 + 唯一索引，或受事务保护的 current 指针表 |
| JSON 维度唯一性 | canonical JSON SHA-256 + 原始 JSON |

高频筛选和关联字段必须是普通关系列；JSON 用于保存完整版本化契约，不作为所有查询的替代品。

## 9. API 与幂等边界

日常生产路径保持：

```text
本地确定性校验
  → HTTPS 上传客户端
  → FastAPI 认证与 Pydantic 校验
  → MySQL 单事务写入
  → API Submission 回执
```

目标提交资源为：

- Raw Source Revision / Blob；
- Normalized Project Change；
- Project Insight；
- Analytics Run 与 Chart Dataset；
- Insight Report；
- Web Release。

每次提交继续携带 Bearer Token、稳定 `Idempotency-Key`、资源 ID 和内容 SHA-256。同一稳定
ID 或幂等键对应不同内容时失败。Agent 和浏览器都不能直接连接数据库。

当前 API 只使用 `raw-snapshots`、`normalized-snapshots`、`project-insights`、`analytics`、
`reports`、`web-release-documents` 和 `web-releases`。前者暂存有界文档批次，后者完成 Manifest
核对和原子提交。整包 `publications`、旧 `macro-insights` 和直连
`DatabaseSync` 均已删除，因为旧版本从未上线，无兼容对象。

## 10. 新 MySQL 实例初始化

```text
DatabaseMigrate
  → 只执行版本化 SQL Migration
  → 启动 FastAPI
  → SubmitCurrent
  → API 按 Raw → Normalized → Project Insight 装载当前项目数据
  → 首次需要展示版本时显式 Compile → PublishOnline
```

`DatabaseMigrate` 不读取 `data/`，也不写业务数据；`SubmitCurrent` 不持有数据库账号，只使用
`CID_API_BASE_URL` 与 `CID_API_WRITE_TOKEN`。首次装载和日常增量因此共用相同的认证、Schema、
依赖、幂等和审计边界。本机成功账本先过滤完全相同的重复请求，API / MySQL 幂等记录负责最终
一致性；账本丢失只会触发安全重传。

产品包的直接 CLI 为 `cid-insights-product database-migrate` 和
`cid-insights-product database-status`。Owner 仍应优先使用 `DatabaseMigrate`、`DatabaseStatus`
控制面步骤；旧 `cid-insights mysql-migrate/mysql-status` 作为过渡兼容别名保留。

## 11. 运维与成本边界

- ECS 与 RDS 位于同地域和 VPC，生产连接优先使用私网；
- 数据库凭据只保存在 API / 维护环境的 Secret 中；
- 开启自动备份、监控、告警和恢复演练；
- 验证期可以使用基础系列，但要接受单节点维护和故障期间的可用性风险；
- 业务形成稳定访问或收入后，再升级高可用系列；
- 监控表容量、JSON / Blob 增长和最慢查询，不按 Web 发布次数预留存储；
- 如果 Evidence 或静态资源成为主要容量来源，再评估内容寻址去重或 OSS 归档，不提前引入。

## 12. 可迁移边界

当前只实现 `MySqlApiStore` 和 MySQL Migration。上层 FastAPI 依赖数据库无关的 `ApiStore`
Protocol，请求契约也不包含 MySQL 类型。未来转 PostgreSQL 时实现新的 Store Adapter 与
Migration 即可；在真正迁移前，不维护 PostgreSQL 类别名、配置或双数据库兼容代码。

## 13. 实现与验收边界

已实现：

1. MySQL 8 Migration 与单一 PyMySQL Store；
2. 现有实现为 Raw Blob 去重、Core current + version、不可变 Project Insight；需要迁移为各层只保留 current；
3. 周/月/趋势 Analytics Run 与 LLM Report 的独立提交；
4. 现有实现为轻量 `web_releases` 历史和单份 `web_current_documents`；需要清理旧 Release 元数据与正文；
5. Bearer Token、Schema、依赖顺序、内容哈希和幂等回执；
6. `sh`、PowerShell、Batch 与 Python CLI 控制入口；
7. `DatabaseMigrate`、`SubmitCurrent`、`PublishOnline` 分工明确，无直连同步旁路。
8. Research Analytics 的指标及派生标识使用 `utf8mb4_bin`，可稳定保存包含原始中文维度值的标识。

已完成真实 RDS Migration、ECS 私网连接、访问控制、首次项目数据装载和公开读取基础验收。
仍需持续生产验收：TLS CA 强制校验、并发连接、事务回滚、自动备份、监控告警和恢复演练。
