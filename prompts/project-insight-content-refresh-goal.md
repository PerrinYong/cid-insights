# CID Insights 全量内容质量刷新 Main Session Goal

本 Prompt 供 Codex Main Session 对当前全部正式 Project Insight 执行一次不可变内容质量刷新。
它不是普通缺失覆盖回填，也不是从零重做研究：程序冻结项目清单并绑定当前正式 Analysis；Worker
复用可靠事实、Evidence、来源快照、Taxonomy 和结构化结论，只重新核验与修复需要改善的自然
语言内容，最后输出完整的新版本 Bundle。

执行模型遵循“程序承担确定性与重复流程，LLM 承担不可确定语义工作”：Main Session 编写、启动、
监督并迭代程序/Prompt；后台程序维护并发、补位、重试、Finalize 和状态；Project Worker 只研究
单个项目并生成自然语言。Main Session 不逐项目推进 Worker，也不以聊天循环代替程序调度。

## 固定参数

- Campaign 类型：`content_quality_refresh`；
- Worker：10、15 或 20 个由程序持续维护的 Codex 非交互执行槽；资源紧张时优先使用 10；
- 执行面：`codex_cli`，每个项目使用独立临时上下文，避免跨项目记忆污染；
- Worker 功能面：忽略桌面用户配置与用户/项目 execpolicy rules，并禁用 Apps、插件/MCP、code-mode
  host、多 Agent、Goals、Hooks、多媒体和工作区依赖，只保留项目文件/Shell 与 live Web Search；
  Windows 显式使用 `unelevated` workspace-write 沙箱，确保共享仓库可读、单 Run 可写且 Shell 可执行；
- 确定性子进程：监督器复用当前 Python 执行 Pipeline 校验、Finalize 和状态读取，不嵌套 `uv run`；
- 单项目模型：`gpt-5.6-terra`、`medium`、Standard（禁止 Fast）；
- Project Prompt：`project-research-2.18`；
- 内容策略：`content-quality-refresh-1.7`；
- Pilot：10 个唯一项目；Pilot 只验证执行契约与内容分布，不替代全量任务；
- 人工语义抽样：Pilot 结束及每 300 项由程序冻结 8 个跨 Worker 样本；
- 正式范围：当前来源基线中具有来源对齐、合格正式 Analysis 的全部项目；
- 默认交付边界：只生成并晋级本地不可变资产，不上传、发布、部署或执行 Git。

## 不可越过的质量边界

程序只能判断 Schema、文件完整性、ID、Evidence 引用、Taxonomy、来源指纹、Prompt/模型记录和
跨文件关系；程序不能判断自然语言是否具体、是否属于当前项目、是否虚假、是否有洞察或是否
造成审美疲劳。Main Session 和逐项目 Worker 必须完整执行 Prompt 中的语义核验，不能把
`validate-bundle` 通过称为内容质量通过。

每个正式结果必须满足：

1. 项目简介、摘要和分析结论保留当前项目的真实定位、功能、用户任务、场景、输入输出、机制和
   已知限制，不得比上游简介更空泛；
2. 不使用“相关任务”“公开描述的能力”“对应场景”“提升效率”“值得关注”等可套用于无关项目
   的占位表达或同义改写；
3. 不引入虚假信息，不把推断写成事实，不把“未找到”写成“不存在”；
4. 改写后的每个 Claim 与技术事实必须重新核对 Evidence 摘录；摘录要直接覆盖结论中的具体数字、
   状态、许可证、组件或权限用途，不能只因来自同一页面而复用。上游、prior 与当前官方来源冲突
   时必须明确来源和时间边界，纠正 prior 时在语义锚点自检中记录原因；
5. 不混入其他项目的名称、能力、用户、技术、商业信息、Evidence 或结论；
6. `one_sentence` 不机械复用“面向—通过—帮助”等固定句法。句式由项目最有辨识度的事实自然
   决定，不能以模板轮换或同义词替换制造表面多样性，也不得集体收敛为“项目名 + 把/将能力 +
   供/让用户”等新的统一骨架；
7. `one_sentence` 不把“面向”作为默认起句或用户框架；自由文本不含 Taxonomy ID、snake_case
   枚举或内部占位符，每个数组项脱离字段名仍能说明当前项目的具体对象、任务或机制；
8. prior 中仍受 Evidence 支持的具体概念、机制、边界和 Claim 类型必须保留；内容刷新不得删除、
   泛化或压缩既有高质量分析，确需移除时必须记录证据冲突、来源变化或 prior 错误；
9. Macro 与趋势结论必须指出具体维度/群体、窗口、实际观察、方向、证据含义、代表项目关系和
   限制；研究包不支持具体结论时少写或不写，不能生成填充性文字。

## 阶段一：执行前冻结与排障

1. 读取 `AGENTS.md`，查询 `Preflight`、`Inspect`、`Status`、`InsightRefresh`、
   `InsightRefreshProgress`、`InsightRefreshStop`、`InsightRefreshResume`、
   `InsightRefreshSupersede`、`InsightRefreshAudit`、`Compile`、
   `MacroPrepare`、`MacroResearch` 和 `MacroFinalize` 的实际契约。
2. 运行 `Preflight`、`Inspect` 和 `Status`。存在活动 Attempt、Review、Repair 或失败时，只处理
   对应异常，不创建重复 Job。
3. 确认本地来源 revision 已与 `config/sources/sources.json` 的真实上游对齐。若存在新增或实质
   变化，先通过普通 `Prepare → Research → Finalize` 完成增量项目，随后重新运行 `Status`。
4. 确认本机 `codex exec` 可用且已认证。Main Session 不创建或逐项驱动 Desktop 子 Session；程序
   固定维护 `worker-01` 至 `worker-20` 执行槽，每个槽完成当前项目后立即启动下一项目的独立
   Codex 上下文。程序化 Worker 不加载与项目研究无关的桌面 Apps、插件/MCP、code-mode host、
   多 Agent、Goals、Hooks、多媒体或工作区依赖；文件/Shell 与 live Web Search 必须保留。
5. 记录刷新前项目总数、当前 Prompt 版本分布、活动队列和当前 Serving/Data Version。不要在此时
   Compile、上传或发布。
6. 每个刷新 Job 的 prior 必须是该项目最近一个合格、来源对齐且不含
   `content-quality-self-review.json` 的预刷新 Analysis。此前失败或已被取代的内容刷新结果只用于
   审计历史，不能成为后续刷新语义基线；否则已经丢失的具体概念无法恢复。
7. Campaign 启动时一次冻结全部目标及其稳定 baseline 目录。后台监督程序等待任意 Worker 完成，
   只检查该项目目录，串行执行确定性 Finalize，并立即向空闲槽提交下一 Run；不等待其他 Worker 或
   批次边界。Pipeline 子命令直接复用监督器当前 Python，不为每项处理额外嵌套 `uv run`。
8. 使用 `InsightRefreshProgress` 新建或更新 `docs/operations/项目 Insight 内容刷新进度.md`；只在
   Pilot、每 300 项、异常和完成边界记录，不在每个项目后产生文档写入。程序必须把冻结样本的
   Project、Worker 和 Run 路径写入文档，供 Main Session 直接读取。
9. Campaign 必须冻结代码、Schema、Taxonomy、质量配置和 Prompt 的执行契约 SHA-256。后台程序
   每次补位前复核；指纹变化时完成当前活动项目后停止，不得在同一 Campaign 混用两个执行契约。
   日常生产仍要求干净工作树；仅当 Owner 明确禁止 Git、当前改动全部属于本任务且完整 `Verify`
   已通过时，内容刷新 Pilot 才可依赖该冻结指纹启动。

## 阶段二：10 项 Pilot

使用唯一 Campaign ID 启动：

```powershell
.\scripts\cid-insights.ps1 -Phase InsightRefresh `
  -RunId content-quality-refresh-pilot-<YYYYMMDD-HHmm> `
  -WorkerCount <10|15|20> -Limit 10
```

该命令创建 Campaign 后立即启动后台监督进程。每个 Worker 槽同时只执行一个 Run；程序自动完成
`Codex → validate-bundle → Finalize → refill`，Main Session 不逐项发送 Prompt、不逐项轮询线程，
只读取专用进度文档、Supervisor 心跳和检查点样本。每个 Run 保存独立 JSONL 事件与错误日志。

需要修改 Prompt、程序或流程时，先请求优雅停止；活动项目完成后不再补位。修复并验证后可恢复
原 Campaign；若执行契约变化，则先释放旧 Campaign 的未完成预约，再创建新 Pilot，不能把不同
Prompt 或程序版本混入同一冻结 Campaign：

```powershell
.\scripts\cid-insights.ps1 -Phase InsightRefreshStop -RunId <campaign-id>
.\scripts\cid-insights.ps1 -Phase InsightRefreshResume -RunId <campaign-id>
.\scripts\cid-insights.ps1 -Phase InsightRefreshSupersede -RunId <campaign-id>
```

`Resume` 仅用于执行契约未变化的进程中断；`Supersede` 仅在监督进程已经终止且契约变化时使用，
它保留旧 Run 和输出，只解除未完成项目的活动预约。

Pilot 的 10 个项目全部晋级后，程序按稳定哈希冻结 8 个跨 Worker 样本。Main Session 只读取这些
冻结样本的：

- 上游 `source_record.description`；
- 新旧 `editorial`、问题模型、产品模型、业务/商业/技术自由文本和 Claims；
- `project-brief.md`；
- `content-quality-self-review.json`。

Main Session 进行有界跨项目语义抽读：确认信息没有丢失、内容属于当前项目、用户可见事实均进入
Claim–Evidence 闭环，且 Evidence 摘录直接覆盖 Claim 的每个原子事实，而不是只来自同一页面；
同时检查 Self Review 1.3 的逐 Claim 原子事实表、逐字 Evidence 短引和用户可见事实覆盖表是否与
实际正文一致；
unknown 边界准确、Brief 一致，并整体检查 `one_sentence` 是否出现机械重复的语法骨架，以及全部
自由文本是否混入 Taxonomy ID、snake_case 枚举或内部占位符。审计不能只统计句首；如果“面向”
被移到句中、换成近义框架、共同收敛为“项目名 + 把/将能力 + 供/让用户”，或只是模板轮换，仍
视为系统性问题。检查样本中的编辑角度是否真正改变信息切入点；这些观察只服务于 Main Session
阅读，不作为程序语义门禁。程序结果只能作为格式证据。

新 Campaign 的样本审读不阻塞已通过确定性校验的项目晋级，也不暂停其余 Worker 补位。应先启动
后续全量 Campaign，再与后台推进并行完成 Pilot 样本抽读。抽读结论可显式记录：

```powershell
.\scripts\cid-insights.ps1 -Phase InsightRefreshAudit `
  -RunId <pilot-campaign-id> -Outcome success `
  -ProgressNote <冻结样本的语义抽读结论>
```

失败使用 `-Outcome failed`。该步骤只把 Main Session 已经作出的抽样决定写入 Campaign；程序不
通过文本规则、自检布尔值或格式结果自行推导结论。若样本显示跨项目污染、虚假事实、低信息填充
或批量句式僵化等系统性问题，立即 `InsightRefreshStop`，活动项目完成后修订契约并以新 ID 重启；
若只是单项问题，只隔离和重做对应项目，不重跑 Pilot 或整批。

## 阶段三：全部项目滚动刷新

Pilot 通过后启动剩余清单；省略 `-Limit` 表示处理冻结清单中尚未使用当前 Prompt 的全部项目：

```powershell
.\scripts\cid-insights.ps1 -Phase InsightRefresh `
  -RunId content-quality-refresh-all-<YYYYMMDD-HHmm> `
  -WorkerCount <10|15|20>
```

调度规则：

- 每次启动先读取 `data/owner/task-progress.json`，按 Source/契约指纹及已完成/剩余 Project ID 集合
  恢复；同一 Run ID 复用原 Campaign，新 Run ID 也必须从全局 current 进度继续，不能从零计数；
- 10、15 或 20 个程序 Worker 槽滚动补位，完成即由监督进程执行 Finalize 和 refill；
- 不设置 20 项批次屏障；只要一个 Worker 完成，就立即向该 Worker 分配下一项；
- Campaign 清单、活动 Job、正式 Analysis 和 Prompt 版本共同去重；
- 单项失败由程序隔离并保留 Run、释放预约、加入最多三次项目尝试的队列；原 Worker 槽立即补位，
  只有项目级重试耗尽才汇总为 attention；
- 每 300 个成功项目由程序冻结 8 个跨 Worker 样本、执行一次 `Status` 并记录一次 Campaign
  检查点，不执行 Compile；
- Main Session 不参与逐项调度，只读取 Pilot、每 300 项、异常和最终边界的冻结样本，重点观察
  跨项目污染、信息丢失和句式趋同；审读和必要的 Prompt/流程分析与 Worker 推进并行；
- Worker 不 Finalize、不操作数据库、不发布、不部署、不修改共享工程、不执行 Git；
- Main Session 不在循环中重建 Web、截图、README、Analytics 或 Macro Report。

## 单项目提效策略

Worker 首先读取 `input/prior-analysis/` 和 Job 当前上游记录，形成当前项目事实清单。可靠的结构化
事实、Evidence、来源快照、Taxonomy 和高质量文字可以保留；只重写低信息、不具体、不自然、
相互矛盾、遗漏上游信息或证据边界错误的字段。即使只修改部分内容，也必须输出完整 Project
Analysis 2.2 Bundle 和新 `analysis_id`，不得原地修改旧正式资产。

默认优先读取已经冻结的来源快照，不重复联网。只有既有证据无法支撑上游已知定位、出现冲突、
关键字段依赖当前状态或 Job 明确要求时，才访问当前项目的官方来源。不得为了“看起来研究充分”
重复抓取资料。目标是显著缩短单项目时间，但效率不能以省略逐字段语义审计为代价。

## 阶段四：项目完成后的 Macro 与趋势刷新

全部项目刷新完成且 `Status` 显示无活动/异常 Run 后，只执行一次 `Compile`，使统计和代表项目
引用新的正式 Project Analysis。随后为当前需要对外使用的最新完整周、完整月和趋势窗口创建新
Macro Job，使用 `macro-insight-2.8` 执行 `MacroResearch → MacroFinalize`。历史报告保持不可变，
不原地改写。

Main Session 必须阅读新报告全部自然语言 Claim、执行摘要、代表项目解释、反证和限制，按 Macro
Prompt 做语义审计；确定性校验只证明 typed reference 和数字关系正确。没有具体对象、窗口、观察、
解释或限制的模板句必须在同一 Macro Attempt 内重写。默认不执行 `PublishOnline`。

## 完成条件

- 冻结清单中每个项目都产生 `project-research-2.18` 的新正式 Analysis，或有明确异常记录；
- 无重复项目、无活动 Attempt、无未处理 Review/Repair/Failed；
- 每个刷新 Bundle 包含完整标准文件和 `content-quality-self-review.json`；
- Pilot、每 300 项和最终检查点的冻结样本已抽读并留痕，且未发现未处置的系统性问题；
- 完成后只 Compile 一次，并完成当前必要 Macro/趋势新版本的语义审计；
- 最终报告总数、成功/跳过/异常、20 Worker 槽运行情况、模型配置、Prompt 版本、耗时、检查点、
  Compile/Macro 结果以及未执行的上传/发布/部署/Git。
