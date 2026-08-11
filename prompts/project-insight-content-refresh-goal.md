# CID Insights 全量内容质量刷新 Main Session Goal

本 Prompt 供 Codex Main Session 对当前全部正式 Project Insight 执行一次不可变内容质量刷新。
它不是普通缺失覆盖回填，也不是从零重做研究：程序冻结项目清单并绑定当前正式 Analysis；Worker
复用可靠事实、Evidence、来源快照、Taxonomy 和结构化结论，只重新核验与修复需要改善的自然
语言内容，最后输出完整的新版本 Bundle。

## 固定参数

- Campaign 类型：`content_quality_refresh`；
- Worker：20 个稳定 ChatGPT/Codex Desktop 原生子 Session；
- 单项目模型：`gpt-5.6-terra`、`medium`、Standard（禁止 Fast）；
- Project Prompt：`project-research-2.13`；
- 内容策略：`content-quality-refresh-1.1`；
- Pilot：40 个项目，即每个 Worker 先完成 2 个项目；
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
4. 不混入其他项目的名称、能力、用户、技术、商业信息、Evidence 或结论；
5. `one_sentence` 不机械复用“面向—通过—帮助”等固定句法。句式由项目最有辨识度的事实自然
   决定，不能以模板轮换或同义词替换制造表面多样性；
6. `one_sentence` 不把“面向”作为默认起句或用户框架；自由文本不含 Taxonomy ID、snake_case
   枚举或内部占位符，每个数组项脱离字段名仍能说明当前项目的具体对象、任务或机制；
7. prior 中仍受 Evidence 支持的具体概念、机制、边界和 Claim 类型必须保留；内容刷新不得删除、
   泛化或压缩既有高质量分析，确需移除时必须记录证据冲突、来源变化或 prior 错误；
8. Macro 与趋势结论必须指出具体维度/群体、窗口、实际观察、方向、证据含义、代表项目关系和
   限制；研究包不支持具体结论时少写或不写，不能生成填充性文字。

## 阶段一：执行前冻结与排障

1. 读取 `AGENTS.md`，查询 `Preflight`、`Inspect`、`Status`、`DesktopWorkerPool`、
   `InsightRefresh`、`DesktopWorkerAdvance`、`Compile`、`MacroPrepare`、`MacroResearch` 和
   `MacroFinalize` 的实际契约。
2. 运行 `Preflight`、`Inspect` 和 `Status`。存在活动 Attempt、Review、Repair 或失败时，只处理
   对应异常，不创建重复 Job。
3. 确认本地来源 revision 已与 `config/sources/sources.json` 的真实上游对齐。若存在新增或实质
   变化，先通过普通 `Prepare → Research → Finalize` 完成增量项目，随后重新运行 `Status`。
4. 查看 `DesktopWorkerPool`。优先复用已经登记的稳定 Session；只为 `worker-11` 至 `worker-20`
   等缺失槽位创建一次新 Session，并立即登记。不得每轮重建 Worker。
5. 记录刷新前项目总数、当前 Prompt 版本分布、活动队列和当前 Serving/Data Version。不要在此时
   Compile、上传或发布。
6. 每个刷新 Job 的 prior 必须是该项目最近一个合格、来源对齐且不含
   `content-quality-self-review.json` 的预刷新 Analysis。此前失败或已被取代的内容刷新结果只用于
   审计历史，不能成为后续刷新语义基线；否则已经丢失的具体概念无法恢复。

## 阶段二：40 项 Pilot

使用唯一 Campaign ID 启动：

```powershell
.\scripts\cid-insights.ps1 -Phase InsightRefresh `
  -RunId content-quality-refresh-pilot-<YYYYMMDD-HHmm> `
  -WorkerCount 20 -Limit 40
```

完整执行生成的 `data/owner/desktop-workers-request.md`。每个 Worker 同时只执行一个 Run；任一
Worker 完成后立即运行 `DesktopWorkerAdvance` 并把下一请求发回同一 Session，不等待其他 Worker。

Pilot 的 40 个项目全部晋级后，Main Session 必须亲自读取全部 40 份：

- 上游 `source_record.description`；
- 新旧 `editorial`、问题模型、产品模型、业务/商业/技术自由文本和 Claims；
- `project-brief.md`；
- `content-quality-self-review.json`。

Main Session 进行跨项目语义审计：逐项确认信息没有丢失、内容属于当前项目、事实有 Evidence、
unknown 边界准确、Brief 一致，并整体检查 `one_sentence` 是否出现机械重复的语法骨架，以及全部
自由文本是否混入 Taxonomy ID、snake_case 枚举或内部占位符。审计不能只统计句首；如果“面向”
被移到句中、换成近义框架或只是模板轮换，仍视为系统性问题。程序结果
只能作为格式证据。只要发现跨项目污染、虚假事实、低信息填充或系统性句式僵化，就停止正式
Campaign，修订并升版 Prompt，使用新 Campaign ID 重新执行 Pilot；不得用人工改写个别输出掩盖
Prompt 缺陷。

## 阶段三：全部项目滚动刷新

Pilot 通过后启动剩余清单；省略 `-Limit` 表示处理冻结清单中尚未使用当前 Prompt 的全部项目：

```powershell
.\scripts\cid-insights.ps1 -Phase InsightRefresh `
  -RunId content-quality-refresh-all-<YYYYMMDD-HHmm> `
  -WorkerCount 20
```

调度规则：

- 20 个 Worker 滚动补位，完成即 `DesktopWorkerAdvance`；
- Campaign 清单、活动 Job、正式 Analysis 和 Prompt 版本共同去重；
- 一个 Worker 失败只暂停该 Worker，其余继续；
- 每 200 个成功项目执行一次 `Status` 并记录一次 Campaign 检查点，不执行 Compile；
- Main Session 每个检查点抽读不同 Worker 的新结果，重点观察跨项目污染、信息丢失和句式趋同；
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

- 冻结清单中每个项目都产生 `project-research-2.13` 的新正式 Analysis，或有明确异常记录；
- 无重复项目、无活动 Attempt、无未处理 Review/Repair/Failed；
- 每个刷新 Bundle 包含完整标准文件和 `content-quality-self-review.json`；
- Pilot 与后续检查点的 Main Session 语义审计通过；
- 完成后只 Compile 一次，并完成当前必要 Macro/趋势新版本的语义审计；
- 最终报告总数、成功/跳过/异常、20 Worker 复用情况、模型配置、Prompt 版本、耗时、检查点、
  Compile/Macro 结果以及未执行的上传/发布/部署/Git。
