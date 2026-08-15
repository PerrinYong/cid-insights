# ADR 0011：RDS MySQL、增量数据资产与轻量 Web Release

> 状态：已接受
> 日期：2026-08-01
> 决策者：Project Owner
> 实现：工程代码与真实 RDS 基础联调已完成；生产恢复和长期运维仍需持续验收

## 背景

CID Insights 的生产数据库需要长期保存上游原始资料、规范化项目、单项目 LLM Insight、
程序统计结果、图表数据，以及周报、月报和趋势洞察。项目的统计计算在本地 Python /
DuckDB 中完成，线上数据库主要承担持久化、版本引用和 API 查询，不执行重型分析。

先前方案选择 RDS PostgreSQL，并把每个 Serving Bundle 作为完整 Publication 写入数据库。
该方式可以恢复任意 Web 快照，但会在频繁发布时重复保存数千份未变化的项目详情。与此同时，
Project Owner 在阿里云控制台确认 RDS MySQL 的实际采购成本显著更低，而当前业务不依赖
PostgreSQL 独有的查询能力。

## 决策

1. 生产持久化采用阿里云 RDS MySQL 8.0、InnoDB 和 `utf8mb4`；当前实例为 8.0.36，工程不
   依赖 8.4 专有能力。
2. 使用一个 `cid_insights` Database；原始、规范、项目 Insight、统计、报告和运维仍保持
   逻辑分层，但不依赖 PostgreSQL Schema。
3. 数据只在真实变化时新增：
   - 上游 revision 未变化时不写 Raw Snapshot；
   - 相同内容通过 SHA-256 复用 Content Blob；
   - 规范项目只对新增或变化记录执行 Upsert；
   - Project Insight 只在首次分析、实质变化、质量策略升级或 Owner 指定时新增版本。
4. Python / DuckDB 负责所有可确定计算的统计、交叉矩阵、趋势和图表数据。生产数据库保存
   已冻结的 Analytics Run、Metric 与 Chart Dataset，不在在线请求中重算。
5. 每周生成一份周度统计包和周报；每月生成一份月度统计包和月报。每份报告同时引用：
   - 程序计算的精确指标、图表数据、样本和限制；
   - LLM 基于冻结统计生成的自然语言解释；
   - Agent、精确 Model、Reasoning、Prompt 与 Evidence Map。
6. 趋势统计由程序按周或按月更新；趋势解释可以进入周报/月报，也可以在满足样本门槛且
   出现显著变化时形成独立 Trend Report。
7. 将 `Publication` 收敛为轻量 `WebRelease`：只记录当前 Web 使用的来源 revision、
   Project Dataset、Analytics Run、周报、月报和 Schema 版本引用，不复制全部项目和详情。
8. Serving Bundle 仍可作为本地预览、静态部署和短期回滚产物，但不作为 RDS 中逐版本永久
   复制的业务数据。数据库只保存当前投影、领域资产和轻量 Release Manifest。
9. FastAPI、认证上传、幂等键、内容哈希和前后端分离边界保持不变；数据库驱动、Migration、
   SQL 方言和上传契约在后续实现迭代中迁移。
10. 新 MySQL 实例只由版本化 Migration 初始化 Schema；首次数据装载和后续增量写入都通过
    Raw、Normalized、Project Insight、Analytics、Report、Web Release 六类正式 API。
    删除未上线的整包 Publication 和直连 `DatabaseSync` 兼容实现。
11. 保留数据库无关的 `ApiStore` 端口和 HTTP 领域契约。未来若转向 PostgreSQL，通过新增
    PostgreSQL Store Adapter 与 Migration 完成；当前不维护别名、兼容 SQL 或双数据库测试。

## 数据节奏

| 数据 | 产生节奏 | 保留方式 |
| --- | --- | --- |
| Raw Source | 上游实际变化时 | Revision 引用 + 内容寻址 Blob |
| Normalized Project | 项目新增或变化时 | 当前行 + 必要变化历史 |
| Project Insight | 首次、变化、重分析时 | 不可变分析版本 + 单个 current 指针 |
| Overall Analytics | 每周 | 冻结 Analytics Run、Metric、Chart Dataset |
| Trend Analytics | 每周或每月 | 窗口化统计快照 |
| Weekly Report | 每周一份 | 统计证据 + LLM Narrative |
| Monthly Report | 每月一份 | 统计证据 + LLM Narrative |
| Trend Report | 达到门槛且有解释价值时 | 趋势统计引用 + LLM Narrative |
| Web Release | 正式上线时 | 轻量引用 Manifest |

## MySQL 建模约束

- PostgreSQL `JSONB` 改为 MySQL `JSON`；高频筛选字段保持为关系列；
- 被索引的稳定 ID 使用明确长度的 `VARCHAR`，原文和大文本使用 `LONGTEXT`；
- 原始文件和证据内容使用 `LONGBLOB`；
- 所有应用时间使用 UTC `DATETIME(6)`；
- Upsert 使用唯一键与 `INSERT ... ON DUPLICATE KEY UPDATE`；
- PostgreSQL 部分唯一索引用生成列加唯一索引表达“只有一个 current”；
- JSON 维度不能直接作为主键，使用 canonical JSON 的 SHA-256 作为稳定键，并保留原 JSON；
- 每次上传继续在单一事务中校验前置依赖、幂等键和内容哈希。

## 影响

- ADR 0008 被本决策取代；ADR 0010 的数据库引擎部分由本决策修订；
- 不保留当前 PostgreSQL 实现；未来迁移能力由数据库无关端口保障；
- 不同时维护 PostgreSQL 与 MySQL 两套长期生产实现；
- HTTP 公共行为、LLM 分析契约和 Web 用户行为在数据库迁移中保持兼容；
- RDS 存储增长由真实数据变化、分析版本和周期报告决定，不再与 Web 发布次数线性绑定；
- 基础系列可以用于验证期，但必须配置备份并接受单节点可用性边界；业务稳定后可升级高可用。

## 不采用的方案

### 每日永久保存完整 Serving Publication

会重复保存绝大多数未变化项目和详情，存储成本与发布频率绑定，不采用。

### 同时维护 PostgreSQL 和 MySQL

当前没有第二个真实生产需求。双实现会扩大 Migration、SQL、测试和运维成本，不采用。

### 让 MySQL 在线计算全局统计

会把确定性分析规则重复实现到在线数据库。继续由 Python / DuckDB 计算，MySQL 只保存
冻结结果。
