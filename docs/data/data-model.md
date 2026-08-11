# 数据模型

> 状态：当前权威数据模型；旧格式只承担迁移输入，不承担历史留存

## 1. 建模原则

- 原始资料不可被推断结果覆盖；
- 稳定实体标识不依赖批次内行号；
- 每个字段可以说明来源、方法和生成契约；
- 每个语义对象只保留一份当前权威状态，不为回滚、审计或展示复制完整旧结果；
- 统计从规范化实体生成，不成为新的事实来源；
- 发布模型与内部处理模型可以不同，但语义必须一致；
- Schema、Prompt、Taxonomy、模型和生成器版本是新鲜度元数据：用于判断当前结果是否需要重建，
  不意味着需要保存旧版本结果；
- 新结果必须在隔离工作区完整生成并校验，通过后原子替换当前对象，再回收旧结果与重复中间数据；
- 不以“避免重复”为由删除唯一来源、唯一 Evidence、当前结论或复算当前结论所需的输入。

### 1.1 当前对象、新鲜度与工作区

数据生命周期只包含三类存储：

1. **当前权威对象**：当前上游真实 Source、每项目当前 Insight、当前确定性 Analytics、每个当前
   报告范围的 Macro/Trend Insight，以及当前 Serving / Web 投影；
2. **活动工作区**：一次尚未通过校验、审计或原子晋级的输入与候选输出；失败、取消或晋级完成后
   回收，Pilot 在语义审计完成前属于活动工作区；
3. **轻量运行证明**：内容哈希、生成契约、时间、状态和错误摘要；只保留判断新鲜度、幂等和定位
   当前结果所需的元数据，不复制 Source、Evidence、Insight 或分析表正文。

`schema_version`、`prompt_version`、`taxonomy_version`、模型标识、质量策略和生成器版本共同组成
生成契约。程序比较当前对象记录的输入指纹与生成契约：一致则复用，不一致则重建。`analysis_id`、
`data_version`、`report_id`、Run ID 和 SHA-256 仍可作为完整性、关系、幂等与活动执行定位符，但不是
本地保存多代结果的授权。原子替换所需的短暂新旧并存只存在于提交窗口，成功后立即收敛为一份。

不同项目、不同报告类型、不同专题或不同有效观察窗口是不同语义对象，不是同一对象的历史版本；
因此可以各自保留一份当前结果。要研究真实时间变化，应由当前真实来源中的时间字段和当前统计
计算，不从旧 Serving、旧编译快照或旧 LLM 输出反推。

## 2. 核心实体

```text
SourceSnapshot
    └── SourceRecord
            ├── Developer
            └── Project
                    ├── ProjectObservation
                    ├── AnalysisJob
                    ├── AnalysisArtifact
                    ├── Evidence
                    ├── ResearchSourceSnapshot
                    ├── AgentRun
                    ├── ReviewDecision
                    └── QualityIssue

ProcessingBatch
    ├── ChangeSet
    ├── AnalyticsRun
    │   ├── MetricSnapshot
    │   ├── TrendSnapshot
    │   └── ChartDataset
    ├── MacroInsightJob
    ├── InsightReport
    └── WebRelease
```

## 3. SourceSnapshot

一次上游资料快照。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `source_snapshot_id` | string | 稳定的快照标识 |
| `source_name` | string | 数据源名称 |
| `repository` | string | 上游仓库 |
| `revision` | string | commit SHA 或等价版本 |
| `fetched_at` | datetime | 抓取时间 |
| `files` | array | 文件路径、文件 SHA、大小 |
| `fetch_status` | enum | `success` / `partial` / `failed` |

## 4. SourceRecord

与原始 Markdown 位置对应的记录。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `source_record_id` | string | 来源记录标识 |
| `source_snapshot_id` | string | 所属快照 |
| `source_file` | string | 文件路径 |
| `source_line_start` | integer | 起始行 |
| `source_line_end` | integer | 结束行 |
| `raw_text` | string | 原始文本 |
| `raw_hash` | string | 原文哈希 |
| `collection` | enum | `general` / `programmer` / `game` / `archive` |

## 5. Developer

开发者公开信息。

| 字段 | 类型 | 证据类型 |
| --- | --- | --- |
| `developer_id` | string | 结构化 |
| `display_name` | string | 原始事实 |
| `location` | string/null | 原始事实 |
| `github_url` | string/null | 原始事实 |
| `blog_url` | string/null | 原始事实 |
| `other_links` | array | 原始事实 |

`developer_id` 的生成规则必须稳定且版本化。名称相同不自动代表同一开发者，GitHub 入口相同是更强的合并证据。

## 6. Project

项目的稳定身份，不承载每次抓取都会变化的观察值。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `project_id` | string | 稳定项目标识 |
| `canonical_url` | string | 规范化主入口 |
| `developer_id` | string | 主要开发者 |
| `first_seen_at` | datetime | 首次进入本系统 |
| `last_seen_at` | datetime | 最近一次被观察 |
| `identity_version` | string | 标识规则版本 |

优先使用规范化项目 URL 建立身份。URL 变化、项目迁移和同一项目多入口需要显式别名关系，不应静默生成新项目。

### 6.1 ProjectIdentityDecision

`config/identity/project-decisions.json` 保存人工或 Agent 辅助复核后的身份判断：

| 字段 | 说明 |
| --- | --- |
| `disposition` | `merge` 或 `keep_separate` |
| `status` | 当前写入只使用 `active`；`reverted` 仅用于一次性读取旧配置 |
| `project_ids` | 参与判断的 URL 规则原始身份 |
| `canonical_project_id` | 合并时保留的稳定身份 |
| `reason` | 可读的判断依据 |
| `evidence_urls` | 支撑判断的公开入口 |
| `decided_at` / `decided_by` | 复核时间与执行者 |

程序先保留原始 `SourceRecord`，再把 active merge 映射到 canonical 身份。共享仓库只
生成候选，不自动合并；`keep_separate` 用于关闭已经复核的误报。裁决变化时原子替换当前裁决，
不在生产配置内累积已撤销正文；Git 自身可以承担工程配置的修改审查。

### 6.2 SourceIdentityDecision

URL 是项目身份的默认锚点，但不是不可推翻的事实。同一个域名可能易主、被改造成另一
产品；同一开发者也可能为多个项目误填同一个个人主页。此时，URL 规则会在生成原始
`project_id` 时把不同产品压成一组。

`source_record_decisions` 以具体 Source Record 为裁决边界：

| 字段 | 说明 |
| --- | --- |
| `canonical_project_url` | 触发冲突的规范 URL |
| `assignments` | 每条 `source_record_id` 应归属的正式 `project_id` |
| `disposition` | 合并为一个身份，或明确保持多个身份 |
| `status` | 当前写入只使用 `active`；`reverted` 仅用于旧配置迁移 |
| `reason` / `evidence_urls` | 可读依据与固定 revision 的公开证据 |
| `decided_at` / `decided_by` | 复核时间与执行者 |

该裁决在 URL 级 alias 之前执行，不改写原始记录。一个 Source Record 同一时间只能受一条
active 裁决控制；`keep_separate` 必须实际产生至少两个项目身份。来源记录变化导致原裁决
不再覆盖完整冲突组时，该组重新进入待复核，而不是静默继承旧结论。

### 6.3 IdentityReviewReport

每次日常准备在 `quality/identity/review.json` 生成审计结果，包含原始与正式项目数、
候选信号、复核处置、同 URL 来源冲突的完整记录、已裁决数量、待裁决数量和已不再完整
匹配当前来源的裁决数量。该报告进入 Serving 内容指纹，确保身份质量变化会使 current 投影过期并
重建。报告还保存由正式项目 ID
与项目全部规范 URL 计算的 `resolved_identity_fingerprint`，供当前项目补齐、链接健康
快照和 Serving 发布进行精确身份集合兼容性校验。

冲突记录同时保留来源文件、起止行、收录日期、项目描述和 Source Record ID。Owner 可以
直接从报告定位固定 revision 中的原始条目，不需要依赖易漂移的当前行号或只看汇总数字。
身份决策集合发生变化时必须提升 `policy_version`；已准备运行继续使用其冻结的身份报告，
新的策略从下一次重新准备或新日常运行开始生效。

## 7. ProjectObservation

某个来源快照中看到的项目事实。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `observation_id` | string | 观察标识 |
| `project_id` | string | 项目 |
| `source_record_id` | string | 原始记录 |
| `name` | string | 项目名称 |
| `url` | string | 当期入口 |
| `description` | string | 原始介绍 |
| `more_info_url` | string/null | 更多介绍 |
| `status` | enum | `developing` / `active` / `closed` / `unknown` |
| `added_on` | date/null | 上游记录的添加日期 |
| `observed_at` | datetime | 本系统观察时间 |

## 8. AnalysisJob

程序生成的单项目研究任务，至少包含：

- `job_id`、`run_id`、`project_id`；
- 触发原因；
- 上游 Source Record；
- 允许研究的来源类型；
- 输出目录；
- Analysis Schema 与 taxonomy 版本。
- Prompt 版本与来源快照要求。

Agent 不负责扫描全库或判断什么项目发生变化。

Analysis Job 1.2 默认要求 Evidence 1.1 和来源快照，并记录触发模式、触发入口和请求
时间。1.0 / 1.1 只用于读取历史资产的显式
兼容路径，新任务不得降级生成缺少快照的 Evidence。

Analysis Job 1.5 增加 `content_quality_refresh` 模式；1.6 进一步由程序写入 Run 唯一的
`required_analysis_id`，确保一次活动执行内的输入输出关系唯一。该模式必须引用
当前 Project Analysis 2.2 prior bundle，使用当前 Project Prompt 输出完整候选结果，并额外保存 Agent 编写的
`content-quality-self-review.json`。程序只校验该自检文件的 Schema、ID 与 Evidence 引用关系，
不从布尔声明推导自然语言已经通过语义质量判断。候选通过格式和语义门禁后原子替换该项目的
当前 Bundle；旧 Bundle 不继续保留。Pilot 审计未完成时，候选只属于活动工作区。

## 9. AnalysisArtifact

从项目资料生成的结构化理解。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `analysis_id` | string | 结果标识 |
| `project_id` | string | 项目 |
| `identity` | object | 项目和开发者身份 |
| `editorial` | object | 一句话、摘要、意义和启发 |
| `problem_model` | object | 用户、情境、任务和痛点 |
| `product_model` | object | 形态、平台、能力、工作流和 AI 角色 |
| `differentiation` | object | 差异、权衡、限制和比较对象 |
| `business_and_technology` | object | 业务/产品、现实问题与需求来源、商业模式、技术问题与实现、开源、价格与技术栈事实/推断 |
| `taxonomy` | object | 领域、用户、任务、能力、人类需要、技术范畴、技术层级、技术栈等受控分类与建议 |
| `claims` | array | 类型化断言与 evidence 引用 |
| `quality` | object | 置信、覆盖、未知和复核 |
| `taxonomy_version` | string | 标签版本 |
| `created_at` | datetime | 生成时间 |
| `review_status` | enum | `pending` / `approved` / `rejected` / `needs_review` |

新任务使用 Project Analysis 2.2。业务视角必须给出项目在现实世界中所属领域、解决的具体
问题、使用场景、需求来源和人类需要；技术视角必须给出技术栈事实/推断、解决的技术问题、
技术范畴和技术层级。`human_need_tags`、`technical_domain_tags` 与
`technical_layer_tags` 使用受控 Taxonomy，以便 Python / DuckDB 确定性统计；叙述性结论仍
通过 Claim / Evidence 约束。Project Analysis 2.0 / 2.1 保持历史只读兼容，但不计入当前正式
覆盖。技术事实和技术推断不得合并到同一无类型数组。

`editorial` 不是填充性文案字段。`one_sentence` 必须明确具体用户任务或场景、具体产品能力或
工作流、具体问题或结果；`short_summary` 必须保留上游简介中已知的项目定位、主要功能和必要
边界。任何可在替换项目名后用于多个无关项目的通用句都不满足语义契约。公开信息不足时以精确
`unknown` 和限制描述缺口，不得生成看似完整但没有对象特有信息的摘要。

`one_sentence` 的信息要素是语义要求，不是固定语法模板。不同项目不得机械复用“面向—通过—
帮助”等同一骨架；Agent 应按对象最突出的能力、场景、任务、输入输出、痛点或产品形态自然选择
切入点和语序。程序只验证字段存在、长度及跨文件一致性，句式自然度和内容质量由 Prompt 约束。

### 9.1 AnalysisExecutionRecord

正式 Analysis Artifact 同时保存 `analysis-job.json` 和 `analysis-execution.json`。
后者不是另一份分析正文，而是一次成功执行的审计索引，记录：

- `analysis_id`、`project_id`、`job_id`、`run_id` 与来源输入指纹；
- `trigger_mode`、`triggered_via`、请求时间和触发原因；
- 实际 Agent、精确 LLM model、推理强度与 Prompt 版本；
- 开始、完成时间；
- 正式结果目录和结果文件清单。

该记录随当前 Bundle 保存，用于证明当前结论由什么输入和契约生成。运行级历史不复制正式 Bundle；
旧资产缺少执行记录时可以作为一次性迁移输入读取，但未知触发信息必须标为 `legacy_unknown`，不得
猜测。迁移成功后不为兼容继续保留旧正文。

实现契约见 `pipeline/src/cid_insights/contracts/analysis.py`。

## 10. Evidence

解释字段或结论为何成立。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `evidence_id` | string | 证据标识 |
| `source_type` | enum | 上游、官网、README、文档、代码等 |
| `subject_id` | string | 被支持对象 |
| `source_url` | string | 公开来源 |
| `accessed_at` | datetime | 访问时间 |
| `source_snapshot_id` | string/null | 复现摘录的研究来源快照 |
| `supports` | array | 支持的字段或断言 |
| `excerpt` | string | 有界证据摘录 |
| `strength` | enum | `explicit` / `strong` / `supporting` |

## 11. ResearchSourceSnapshot

Agent 实际研究文本的有界、不可变副本。它与上游 `SourceSnapshot` 不同：前者复现
某条 Evidence，后者固定每日数据同步输入。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `source_snapshot_id` | string | Bundle 内稳定快照标识 |
| `source_url` | string | 与 Evidence 对应的公开来源 |
| `captured_at` | datetime | 捕获时间，必须落在 Agent Run 内 |
| `content_path` | string | Bundle 内 `source-snapshots/` 下的安全相对路径 |
| `content_format` | enum | `text` / `markdown` / `json` |
| `sha256` | string | UTF-8 文件内容校验和 |
| `byte_count` | integer | 文件字节数，单文件不超过 256 KiB |
| `truncated` | boolean | 是否因边界限制截断 |

一个 Bundle 最多保存 12 个来源快照，总量不超过 1.5 MiB。程序验证路径边界、文件
存在、字节数、哈希、UTF-8、Evidence 引用、URL 一致性和摘录可复现性。

## 12. AgentRun

记录 Agent、模型、执行界面、推理强度、Prompt、Schema、taxonomy、时间、访问来源、状态
和校验摘要。Agent Run 1.2 要求 `reasoning_effort` 和 `service_tier`；Analysis Job 1.3
的新结果还必须记录期望模型策略，
`execution_surface`：`codex_cli`、`chatgpt_desktop_session` 或
`chatgpt_desktop_scheduled_task`，并以工程内相对路径记录 `orchestration_prompt`。旧资产
缺少字段时保持未记录，不做猜测性回填。运行记录描述“如何产生”，不等于内容本身已审核。

## 13. ProcessingBatch

一次活动处理或其轻量终态证明，不保存已经进入 current 的 Source、Insight 或派生正文副本。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `batch_id` | string | 批次标识 |
| `started_at` | datetime | 开始时间 |
| `completed_at` | datetime/null | 完成时间 |
| `status` | enum | `running` / `completed` / `partial` / `failed` |
| `source_snapshot_id` | string | 输入快照 |
| `current_input_fingerprint` | string/null | 启动时 current 对比基线的内容指纹 |
| `pipeline_version` | string | 流水线版本 |
| `schema_version` | string | 数据契约版本 |
| `taxonomy_version` | string | 标签版本 |
| `model_versions` | object | 使用的模型 |
| `steps` | array | 步骤、时间和结果 |
| `known_issues` | array | 已知问题 |

## 14. ChangeSet

批次之间的项目变化。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `change_set_id` | string | 变化集 |
| `batch_id` | string | 当前批次 |
| `baseline_batch_id` | string | 基线批次 |
| `project_id` | string | 项目 |
| `change_type` | enum | `added` / `modified` / `removed` / `moved` / `status_changed` / `link_changed` |
| `changed_fields` | array | 变化字段 |
| `before` | object/null | 变更前摘要 |
| `after` | object/null | 变更后摘要 |

“removed”表示在当前来源快照中不可见，不自动等价于项目关闭。

## 15. QualityIssue

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `quality_issue_id` | string | 问题标识 |
| `batch_id` | string | 批次 |
| `project_id` | string/null | 项目 |
| `source_record_id` | string/null | 来源 |
| `rule_id` | string | 质量规则 |
| `severity` | enum | `info` / `warning` / `error` / `blocking` |
| `status` | enum | `open` / `accepted` / `resolved` / `false_positive` |
| `message` | string | 说明 |

## 16. Research Analytics

统计结果按 `analytics_run_id` 冻结，不使用一个无类型 `MetricSnapshot` 承载全部语义。
当前实体为：

| 实体 | 职责 |
| --- | --- |
| `PeriodPopulation` | 完整/部分周期、项目分母、coverage 和 unknown |
| `ResearchMetricDefinition` | 维度、人群、分母、时间轴和方法定义 |
| `ResearchMetricObservation` | 某周期/快照的数量、占比和置信区间 |
| `ResearchComparison` | 两期效应量、Newcombe 区间、p/q 值和 Evidence Grade |
| `ResearchTrendResult` | GEE 趋势与 Theil–Sen、未调整、开发者归一化敏感性 |
| `ResearchMatrix` | 交叉单元格的 count、分母、support 和 lift |
| `ChartDataset` / `ChartSpec` | 前端可直接呈现的数据和图表意图 |

所有实体必须能回到：

- `metric_id` 和可读名称；
- 计算时间；
- 数据批次；
- 时间范围；
- 样本量和分母；
- 过滤条件；
- 标签版本；
- 数值、单位、区间和 Evidence Grade；
- 计算方法版本；
- 已知限制。

多标签统计中，标签数量之和可能大于项目数量，必须显式说明。

当前实现将 Canonical、Enriched 和 Metrics 对象写入 24 张
Parquet 关系表和同结构 DuckDB catalog。关系、行数、文件校验和与跨层对账由
Analytical Snapshot 1.0 manifest 约束；详见
[DuckDB / Parquet 分析快照](analytical-snapshot.md)。该快照可重建，不替代原始
Source Record 与正式 Analysis Artifact。`data_version` 是当前输入与生成契约的内容指纹；新快照
校验并切换成功后删除旧 DuckDB、Parquet 与旧指针目录，只保留当前快照。

## 17. MacroInsightJob 与 MacroInsightReport

聚合级 Agent 不直接读取未冻结的全库数据。程序先生成 `MacroInsightJob`：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `macro_job_id` | string | 宏观分析任务标识 |
| `data_version` | string | 冻结的数据版本 |
| `report_type` | enum | `weekly` / `monthly` / `trend` / `quarterly` / `topic` |
| `period_start` / `period_end` | date | 观察窗口 |
| `input_documents` | array | 冻结输入的路径、SHA-256 与字节数 |
| `allowed_metric_ids` | array | 允许引用的指标 |
| `allowed_matrix_ids` | array | 允许引用的交叉矩阵 |
| `allowed_insight_candidate_ids` | array | 允许解释的候选洞察 |
| `allowed_project_ids` | array | 允许引用的代表项目 |
| `prompt_version` / `report_schema_version` | string | Agent 契约版本 |

`MacroInsightReport` 保存聚合级结论：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `report_id` | string | 报告标识 |
| `macro_job_id` | string | 对应冻结任务 |
| `business_findings` / `technology_findings` | array | 两条必需主线的类型化结论 |
| `social_findings` / `cross_perspective_findings` | array | 社会与跨视角结论 |
| `metric-evidence-map.json` | object | 每项结论使用的 ID、字段路径与精确值 |
| `limitations` | array | 样本、方法和解释限制 |
| `watch_signals` | array | 后续应继续观察的信号 |
| `agent_run` | object | Agent、精确模型、Prompt、时间和状态 |
| `validation_status` | enum | Agent 输出为 `pending_validation`，程序晋级后为 `validated` |

Macro Claim 的 `headline` 与 `statement_template` 必须表达具体维度或群体、实际观察或变化、时间/
比较窗口和解释含义。Typed Reference 负责提供冻结数字，但引用本身不能替代结论；没有说明“什么
发生了什么变化以及为何有意义”的通用句不属于有效 Claim。

程序必须验证报告中的 Typed Reference、时间窗口和方向均存在于同一
`analytics_run_id`；Agent 不得重算或修改冻结统计。每周报告、每月报告和趋势报告
都由“程序统计部分 + LLM 解释部分”组成，保存 Agent、精确 Model、Reasoning、
Service Tier、Prompt、Claim、Typed Reference、Evidence Map 和验证状态。最终数字与
Markdown 由程序解析冻结输入生成。

Agent 报告固定写为 `pending_validation`。程序通过 `MacroFinalize` 校验 Typed Reference、时间、
方向、Evidence Grade 和受限措辞，并将通过门禁的候选报告写为 `validated`；只有
`validated` 报告可以进入 MySQL Report 和 Web Release。周/月/趋势周期化存储、上传和读取接口
按“报告类型 + 专题/有效窗口”识别语义对象，每个对象只保存当前报告。已经完成真实 RDS 基础联调；
Migration 0007 将旧 `review_status` / `owner_review`
存储迁移为 `validation_status`：历史 `approved` 映射为 `validated`，其余旧状态标记为
`legacy_unvalidated`。备份恢复、告警和长期运行继续按生产运维要求验收。

## 18. InsightReport 与 WebRelease

`InsightReport` 是周报、月报、趋势报告、专题或编辑洞察：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `content_id` | string | 内容标识 |
| `content_type` | enum | `weekly` / `monthly` / `trend` / `topic` / `case_study` |
| `title` | string | 标题 |
| `summary` | string | 摘要 |
| `period_start` | date | 观察开始 |
| `period_end` | date | 观察结束 |
| `batch_id` | string | 数据批次 |
| `finding_ids` | array | 发现 |
| `project_ids` | array | 代表项目 |
| `status` | enum | `draft` / `review` / `published` / `archived` |

每份 Report 必须引用一个冻结的 `analytics_run_id`。Metric、Matrix、Trend 和 Chart Dataset
由程序计算，Narrative 由 LLM 基于这些冻结输入生成。统计事实和自然语言解释在协议中分开，
但作为同一报告供前端呈现。

`WebRelease` 不是全部 Web JSON 的永久副本，只是当前上线引用。生产只保留 current Release；
`candidate` 只存在于原子提交事务内，成功后替换 current，不保留 `superseded` 正文：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `release_id` | string | 发布标识 |
| `released_at` | datetime | 上线时间 |
| `source_revision` | string | 来源版本 |
| `project_dataset_fingerprint` | string | 当前项目集合指纹 |
| `current_analytics_run_id` | string | 当前总体统计 |
| `latest_weekly_report_id` | string/null | 最新周报 |
| `latest_monthly_report_id` | string/null | 最新月报 |
| `active_trend_report_ids` | array | 当前趋势报告 |
| `schema_version` | string | Web 读取契约版本 |
| `status` | enum | `candidate` / `current`；`superseded` 仅用于迁移旧行 |

## 19. 发布数据契约

前端不应直接依赖内部处理目录或中文 CSV 文件名。目标读取层至少提供：

```text
manifest
projects
project details
taxonomy
overview metrics
tag distributions
time trends
reports
updates
methodology
```

FastAPI 根据当前 `WebRelease` 引用读取领域实体和预计算结果，并在单一事务内切换 current
Release，避免前端读取到一半新、一半旧的数据。Serving Bundle 用于本地预览和静态部署；新 Bundle
通过完整校验并切换 current 后，立即删除旧 Bundle。回滚通过当前真实 Source 与指定生成契约重新
生成，不依赖长期保存旧 Serving 副本。

## 20. RDS 生产映射

领域契约仍由 Pydantic、JSON Schema 和版本化文件定义；RDS MySQL 是这些已校验资产的
生产持久化投影，不反向成为 Agent 输出协议。

| 数据层 | MySQL 逻辑前缀 | 主要内容 |
| --- | --- | --- |
| 原始 | `raw_*` | Source Revision、原始文件、内容寻址 Blob |
| 规范 | `core_*` | Developer、Project、Source Record、Parse Issue |
| Insight | `insight_*` | Analysis Artifact、Agent / Model、Evidence、来源快照 |
| 分析 | `analytics_*` | Analytics Run、Metric、Matrix、Trend、Chart Dataset |
| 报告 | `report_*` | Weekly / Monthly / Trend / Topic Report 与 LLM 运行证明 |
| 发布 | `web_*` | 轻量 Web Release 和 current 指针 |
| 运维 | `ops_*` | Migration、同步运行和 API Submission 回执 |

同一 `project_id`、`analysis_id`、`analytics_run_id` 和 `report_id` 在文件、DuckDB /
Parquet、RDS 和 Web 层保持一致。数据库表只接受程序校验后的结果；Agent 不直接写表。
详细结构和迁移状态见 [RDS 数据存储](rds-storage.md)。

当前代码已经采用上述 MySQL 映射；真实 RDS Migration、ECS 私网连接、首次项目数据装载、
幂等提交和公开读取已经完成基础验证。TLS CA 强制校验、自动备份、恢复、告警和长期容量仍需
持续生产验收，不能以基础连通代替灾难恢复能力。

`ApiSubmission` 记录 `submission_id`、`submission_kind`、`idempotency_key`、
`payload_sha256`、`resource_id` 和提交时间。它只负责传输与幂等审计，不替代对应领域实体。

## 21. 版本与兼容

- 破坏字段语义或结构：提升主版本；
- 新增可选字段：提升次版本；
- 修正文档或不改变语义：补丁版本；
- 旧前端和旧数据之间的兼容期由实施方案明确；
- 任何全量重算必须记录原因、规则版本和影响范围。
