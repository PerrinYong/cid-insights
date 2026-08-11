# Project Insight 内容质量刷新与数据瘦身 Session 交接

> 更新时间：2026-08-11（Asia/Shanghai）
>
> 工作区：`E:\1-Projects\chinese-independent-developer-insights`
>
> 分支：`codex/docs-positioning-architecture`
>
> 已推送 HEAD：`4e6dfc6e95f3c63e3a8a98ab57aa76b85cd63148`
>
> 安全停止边界：第二个 40 项 Pilot 已完成且语义审计仍为 `pending`；全量 Campaign 未启动；历史
> 数据尚未删除。

## 1. 当前目标

Project Insight 内容刷新仍要修复低信息、模板化、英文结论和内部枚举泄漏。Owner 同时明确了更高
优先级的数据生命周期原则：完整链路必须遵循第一性原理和最小必要存储，不丢失唯一数据或信息，
但不保存多代完整结果、重复快照或可由当前权威输入重建的副本。

每个语义对象只保留一份当前权威数据：

- 当前线上上游真实 Source 与规范化 Source Record；
- 每个项目一份当前完整 Insight Bundle，含 Evidence、来源证明和生成契约；
- 一份当前确定性 Analytics（DuckDB / Parquet / 图表数据）；
- 每个有效报告范围一份当前 Macro / Trend LLM 结果；
- 一份当前 Serving / Web 投影和 current Release；
- 活动 Run、待处置 Review、待语义审计 Pilot 只在终态前保留。

Schema、Prompt、Taxonomy、模型、质量策略和生成器版本仍然需要，但只用于判断当前对象是否由最新
契约生成。若输入指纹或契约不一致，使用当前真实来源和最新方案重建；候选完整校验后原子替换
current，随后回收旧正文与工作区。ID、哈希和 Run ID 是关系、幂等、完整性和活动执行定位符，不是
保存历史副本的理由。

## 2. 已完成的语言边界修复

首次 Pilot `content-quality-refresh-pilot-v11-20260811-155642` 已完成 40/40，但 Main Agent 审计失败：

- `one_sentence` 的项目特异性与句法分布总体合格；
- 一个新 Bundle 含完整英文 Claim；
- 多个自由文本泄漏内部 `unknown`；
- 多个技术分类使用 snake_case 内部枚举；
- 根因是 Worker 未逐字段清理从 prior 保留的用户可读内容。

失败已通过 `InsightRefreshAudit -Outcome failed` 留痕，未启动全量。随后升级到
`project-research-2.18`、`content-quality-refresh-1.3` 和 Worker Prompt 1.6，明确所有用户可读字段
使用自然中文、未知边界以具体中文表达、禁止整句英文结论和内部分类泄漏。相关测试 74 项以及完整
`Verify` 均通过；修订提交为 `4e6dfc6 fix: tighten project insight language boundaries`。

## 3. 当前 Pilot

当前精确运行定位符：

`content-quality-refresh-language-boundary-pilot-20260811-165341`

- Campaign：`data/owner/desktop-worker-campaigns/content-quality-refresh-language-boundary-pilot-20260811-165341.json`
- Supervisor：`data/owner/insight-refresh-supervisors/content-quality-refresh-language-boundary-pilot-20260811-165341.json`
- 进度：`docs/operations/项目 Insight 内容刷新进度.md`
- 结果：40/40 promoted，0 active，0 attention/review/failed；Supervisor `complete`；
- 语义审计：`pending`。

该 Pilot 是活动候选，不是 current。完成数据存储重构时必须保留其 Campaign、Supervisor、40 个 Job、
prior、新 Bundle、Evidence、Brief 和自检，且不得让候选进入 Compile / Serving。不要重跑这 40 项。

## 4. 已确认的存储冗余

本次盘点得到以下准确量级；“版本”是历史 Compile 或 Run 产生的物理副本，不代表不同项目：

- `data/serving/` 有 215 个 `data-*` 完整目录，约 9.68 GB；`current.json` 只选择其中一个作为当前
  Serving Bundle。指针的作用是原子选择 current，不能单独证明其他目录可删除；删除前必须确认当前
  Source、Insight、配置与报告足以重建。
- `data/analytical/` 有 212 个与 Serving 对齐的完整 DuckDB / Parquet 快照和 1 个临时目录，约
  3.83 GB；它们是确定性派生物，只需保留 current。
- `data/runs/` 约 12.85 GB、95,917 个文件。2,950 个旧 backfill Run 各自复制整份规范化项目目录到
  `parsed/source-snapshot.json`，合计约 10.96 GB。它不是单项目原始 Evidence，而是当时约 2,762 条
  Source Record 的完整目录；目标项目的 Source Record 已嵌入 Job，项目 Evidence 与来源证明在 Bundle
  中。未来 Job 不应为每个项目复制全目录。
- 当前线上上游 revision 的原始 manifest 与 4 个原始文件约 0.7 MB，当前规范化
  `data/current/source-snapshot.json` 约 4 MB、2,825 条记录。这些是唯一当前来源，必须先迁移到稳定
  current 位置，不能因清理旧 Run 而丢失。
- `data/analysis-artifacts/` 有 2,788 个项目目录；大量项目含多份 Analysis，40 个重复 Pilot 样本尤其
  多。当前逻辑依赖“选择最新合格目录”，尚未收敛成每项目一份 current。
- `data/macro-insights/` 与 `data/macro-runs/` 同时保留旧报告和多次工作区；应按报告语义范围保留当前
  validated 结果，而不是按 Run 或 report ID 累积。

此前只清除了约 76.5 MB 可再生缓存和构建输出：`.tmp`、`dist`、测试结果、pytest/ruff cache、Web
构建目录与 Python `__pycache__`。未删除任何 Serving、Analytical、Run、正式 Analysis、Macro 或
Pilot 数据。

## 5. 新 Session 第一项任务：存储生命周期重构

在 40 项语义审计前，先把 current-only 设计完整实现并验证，避免清理后旧程序再次制造冗余：

1. **Source**：建立稳定的 current 原始 Source 目录，保存当前 manifest、真实原始文件和规范化
   Source Record；`SubmitCurrent` 不再从历史 Run 搜索当前 manifest。
2. **Project Job / Bundle**：Job 只冻结目标 Source Record、必要 Evidence、prior 与契约，不复制全量
   parsed catalog；每项目候选校验后原子替换唯一 current Bundle。未审计 Pilot 继续隔离。通过审计的
   current 刷新结果可以作为未来 prior，失败/被取代候选不能作为基线。
3. **Run**：活动阶段保存最小工作集；完成晋级后把新鲜度、哈希、状态和错误摘要写入轻量账本，删除
   重复 parsed snapshot、Job/output/validated 副本。Review、失败现场与待审计 Pilot 在处置前保留。
4. **Analytics**：新 DuckDB / Parquet 快照在临时目录生成、对账，原子切换 current 后删除所有旧
   完整快照和孤立临时目录。
5. **Macro / Trend**：程序统计与 LLM Narrative 构成一个完整当前报告；按报告类型 + 专题/有效窗口
   识别语义对象，候选验证后替换同对象旧报告，删除完成的 `macro-runs` 工作区。
6. **Serving / Web / RDS**：内容哈希可以用于原子缓存和幂等，但本地与生产只保留 current 正文；移除
   面向用户的历史版本累积语义。上传必须提交每个对象的 current，而不是扫描并上传全部合格旧版。
7. **控制面**：新增一个支持 dry-run 的确定性瘦身步骤，先列出保留/删除及原因，验证 current 闭包后
   才执行；不得用临时 shell 规则作为长期生命周期实现。
8. **测试与文档**：覆盖失败不影响 current、成功后只剩一份、Pilot 隔离、当前 Source 自包含、重复
   执行幂等和旧格式一次性迁移；同步 Schema、API/RDS 语义、运维文档和交接资料。

目前只把上述不变量写入 `AGENTS.md`、`docs/engineering/architecture.md` 和
`docs/data/data-model.md`；没有留下局部程序改造。必须先检查工作树，再从程序与测试开始实施。

## 6. 迁移与清理清单

程序和测试通过后，按 dry-run 清单迁移；不要边探索边直接删除：

**保留或迁移为 current**

- 当前原始上游 manifest、4 个真实源文件与当前规范化 Source Snapshot；
- 每个当前项目的一个完整合格 Analysis Bundle；
- 当前待审计 Pilot 的全部审计闭包，直到审计终态；
- 当前质量基线、Taxonomy、配置、Prompt、Schema 和必要轻量运行证明；
- 当前 Analytical、各有效 Macro/Trend 报告、Serving、Web Release；
- `.local/` 凭据和提交账本、依赖环境与公开 Submodule。

**迁移确认后删除**

- 旧 Serving `data-*` 目录和历史 `version-history` 正文；
- 旧 Analytical DuckDB / Parquet 目录、孤立 `.tmp` 和弃用 `data/analytical-snapshots/`；
- 每项目非 current 的旧 Analysis Bundle（Pilot 候选在审计前例外）；
- 已完成 Run 中重复的整库 parsed snapshot、Job/output/validated 副本，以及不再承担唯一来源的旧 Run；
- 被 current 报告替换的旧 Macro/Trend 结果及已完成 `macro-runs`；
- 旧 frontend public data 目录、旧 Release 正文和数据库中被替换的完整旧对象；
- 明确未被代码、控制面或权威文档引用的废弃方案文档、临时恢复文件、缓存、构建和测试输出。

删除前后都要记录文件数、字节数、current 指纹和契约校验；物理删除完成后再运行完整 `Verify`。

## 7. 随后的 40 项语义审计

存储重构和 Verify 通过后，Main Agent 亲自从 Campaign assignments 阅读每项上游简介、prior、新
Analysis、Evidence、Claims、全部自由文本、Brief 和自检，检查身份、事实、信息密度、Evidence
边界、prior 信息保留、中文自然度、内部枚举泄漏，以及 40 项 `one_sentence` 是否形成新的统一骨架。
程序扫描不能替代语义判断。

审计失败时记录 `InsightRefreshAudit -Outcome failed` 后停止；审计通过时：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step InsightRefreshAudit
.\scripts\cid-insights.ps1 -Phase InsightRefreshAudit `
  -RunId content-quality-refresh-language-boundary-pilot-20260811-165341 `
  -Outcome success -ProgressNote <逐项与跨项目语义审计结论>
```

随后运行语义回归与完整 `Verify`。只有全部通过才启动不带方案轮次的全量 Campaign。全量完成后只
Compile 一次，再刷新必要 Macro/Trend；默认不上传、发布、部署或写生产 RDS。

## 8. 当前工作树与权限

未提交改动包括：

- `AGENTS.md`
- `docs/data/analytical-snapshot.md`
- `docs/data/data-model.md`
- `docs/data/rds-storage.md`
- `docs/data/research-analytics.md`
- `docs/engineering/architecture.md`
- `docs/operations/日常操作.md`
- `docs/operations/项目 Insight 内容刷新进度.md`
- `docs/planning/project-insight-content-refresh.md`
- 本交接文档与下一 Session Prompt

保留这些改动。未经 Owner 新的明确授权，不 commit/push，不部署 ECS，不写生产 RDS，不上传或
发布。权威入口仍包括 `AGENTS.md`、架构与数据模型、日常操作、刷新进度、刷新规划和两个刷新 Prompt。
