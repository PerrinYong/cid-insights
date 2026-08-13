# Project Insight 全量内容质量刷新方案

## 1. 背景与结论

当前线上低信息简介不是 Web 临时生成：已确认有 62 个正式 Analysis 来自同一次增量运行并携带
模板性 `editorial.one_sentence`，Serving、RDS Web Release 和前端只是原样呈现。历史回填抽样
多数质量较好，但 Owner 决定对当前全部项目执行一次统一 Prompt 标准刷新，以同时处理未命中已知
模板句的潜在低信息字段，并建立后续 Project、Macro 和趋势内容质量基线。

本次不从零重做全部研究。每个 Job 绑定当前正式 Analysis 作为只读 prior input，复用可靠
Evidence、来源快照、Taxonomy、事实和高质量文字；Worker 逐字段审计自然语言，只重写需要修复的
内容，再输出完整的候选 Analysis；通过全部门禁后原子替换该项目 current，不保留旧正文。

## 2. 语义与程序边界

自然语言是否具体、真实、属于当前项目、有洞察或表达自然，只能由版本化 Prompt、逐项目 Worker
第二遍审阅和 Main Session 跨项目审计约束。程序只负责：

- 冻结项目清单、绑定 prior Analysis 和来源指纹；
- Job、Attempt、Worker、去重、恢复和原子晋级；
- JSON Schema、必需文件、ID、Evidence 引用、Taxonomy 和跨文件关系；
- 记录 Agent 自己提交的 `content-quality-self-review.json`，但不把自我声明当作程序已理解语义。

禁止新增关键词黑名单、相似度阈值或句式评分器并将其称为语义校验。Main Session 必须实际阅读
Pilot 和检查点样本。

这不是本次刷新专用的临时优化，而是后续分析任务的默认执行方式：LLM 是语义与程序的粘合剂，
只做无法确定性实现的项目理解、证据判断和自然语言生成；程序持续承担任务编排和全部重复工作。
Main Session 编写、迭代并监督程序，在 Pilot、检查点、异常和最终边界验收结果，不逐项目唤醒
Agent。宏观/趋势任务同样先由程序计算并冻结统计，再由 Agent 解释。

## 3. 生产契约

- Analysis Job：1.8；由 Job 固定 `required_analysis_id`、内容质量策略和 prior 叙述锚点，确保输入输出关系唯一且
  每项 prior 语义都有明确保留位置或有证据的移除原因；程序同时生成完整 resolution 模板，Worker
  只调整语义去向，不手抄锚点 ID；
- `reason` / `analysis_mode` / `trigger_mode`：`content_quality_refresh`；
- Project Analysis：2.2；
- Project Prompt：`project-research-2.18`；
- 内容策略：`content-quality-refresh-1.7`；
- 模型：`gpt-5.6-terra`、`medium`、Standard；
- 并发：10、15 或 20 个程序维护的 Codex Worker 槽；资源紧张时使用 10；
- Worker 执行面：单项目 CLI 忽略桌面用户配置与用户/项目 execpolicy rules，禁用 Apps、插件/MCP、
  code-mode host、多 Agent、Goals、Hooks、多媒体和工作区依赖，只保留文件/Shell 与 live Web Search；
  Windows 显式使用 `unelevated` workspace-write 沙箱，确保共享仓库可读、单 Run 可写且 Shell 可执行；
- 确定性子进程：监督器复用当前 Python 运行校验、Finalize 和状态读取，不嵌套 `uv run`；
- 全局进度：`data/owner/task-progress.json` 保存 Source/契约指纹、已完成与剩余 Project ID 集合、
  当前 Campaign、待语义审计候选和异常状态；任何启动先读取并与 current 权威资产对账；
- 执行面：`codex_cli`，每项目独立临时上下文；
- 输出：标准 Project Bundle，加 `content-quality-self-review.json`；
- Macro/趋势 Prompt：`macro-insight-2.8`，模型为 `gpt-5.6-sol`、`medium`、Standard。

刷新 Job 只有在当前项目具有来源对齐、合格正式 prior Analysis 时创建。Job 始终绑定当前合格、
来源对齐的 Analysis；失败、被取代或尚未通过 Pilot 语义审计的候选不能成为下一次 prior，已通过
门禁并成为 current 的刷新结果可以成为下一次基线。缺失或 stale 项目先走普通增量研究。
相同来源指纹与相同当前 Prompt 已经完成的项目不重复刷新；Campaign 启动时冻结目标 Project ID
清单和每个项目的稳定 pre-refresh baseline 路径，活动 Job 与历史分配共同防止并发 Worker 重复
领取。冻结后每次补位只检查当前项目目录，不再为每个项目重复扫描全部正式 Analysis。后台监督
程序等待任意一个 Codex 进程完成，自动执行确定性 Finalize 并立即补位；Main Session 不参与逐项
调度。Campaign 同时冻结代码、Schema、Taxonomy、质量配置和 Prompt 的执行契约 SHA-256；任一
文件变化都会完成当前活动项目后停止补位，防止同一 Campaign 混用不同契约。

方案文档、程序类型和字段名称始终表达当前领域含义，不使用试跑轮次作为设计概念。Pilot 和
Campaign 使用“用途 + 时间”命名；已经产生的精确 Run ID 仅作为恢复与审计定位符，
不代表产品或架构版本。Project Prompt、JSON Schema、Taxonomy、模型和内容策略仍记录版本，因为
它们直接决定结果能否复现、校验和追溯。

## 4. 执行阶段

### 4.1 准备

执行 `Preflight`、`Inspect`、`Status`，先处理活动 Attempt、Review/Repair 和来源增量。确认本机
`codex exec` 可用且已认证；程序固定维护 `worker-01` 至 `worker-20` 执行槽。

### 4.2 Pilot

以 10 Worker 处理 10 个唯一项目。Main Session 逐份阅读程序冻结的 8 项新旧 Analysis、上游简介、Brief、Claims
和自检文件，同时跨项目检查事实归属、信息保留、虚假内容、unknown 边界和句式趋同。任何系统性
问题都通过更新当前 Prompt、程序或流程后重跑完整 Pilot 解决，不对个别正式资产做无审计手改。

当前 Pilot 契约固定使用启动时冻结的 current Analysis 作为 prior，由 Job 提供唯一
`required_analysis_id`，并由 10、15 或 20 个程序 Worker 槽执行 `Codex → 校验 → Finalize → 立即补位`。
Worker 不写程序权威的 `analysis-execution.json`；如果产生同名文件，程序只保留审计副本并从正式
Bundle 排除。启动、恢复和补位均使用同一原子领取路径，Main Session 不参与逐项目调度。

自然语言必须保留当前项目已有且受 Evidence 支持的具体概念、机制、边界和 Claim，不能泄漏
Taxonomy ID，不能使用“面向—通过—帮助”或“项目名 + 把/将能力 + 供/让用户”等批量骨架。
程序提供编辑角度以促进表达差异，但角度不是句式模板；Main Session 只读取程序冻结的有界样本并
进行跨项目结构分布审计，不能用字符串匹配或自检布尔值替代语义判断。

Pilot 的格式 Finalize 不等于自然语言质量已经由程序判断。新 Campaign 在 10 项完成后按稳定哈希
冻结 8 个跨 Worker 样本；项目通过逐项确定性校验后正常晋级，Main Session 抽读与后续 Worker
推进并行。Pilot 样本通过后立即启动不带项目上限的真实全量 Campaign；此后抽读不阻断正常补位。
`InsightRefreshAudit` 记录样本结论。只有抽样确认的系统性缺陷才停止 Campaign；
孤立缺陷只隔离并重做对应项目。

### 4.3 全量滚动刷新

Pilot 自动流程完成后，`InsightRefresh` 冻结剩余清单与 baseline 映射，并启动 10、15 或 20 槽后台监督程序，完成即
Finalize 和补位，不设置批次屏障，也不等待其他 Worker。每 300 个成功项目冻结 8 个跨 Worker
样本并更新专用进度文档；Main Session 直接读取样本，审读期间程序继续推进。不在循环中 Compile、
构建 Web、截图、上传或发布。单项异常由程序隔离失败 Run、释放预约并加入有界项目重试队列；原
Worker 槽立即领取下一项目，只有同一项目重试耗尽才汇总为 attention。
即使 Main Session、Supervisor 或主机重启，重新执行同一 Run ID 也只恢复原 Campaign；使用新 Run ID
时程序从持久全局游标和 current Analysis 继续，已完成 Project ID 不得重新进入剩余队列。

### 4.4 编译与宏观内容

全部 Project Insight 晋级后只 Compile 一次。为当前需要使用的最新完整周、完整月和趋势窗口创建
候选 Macro Report，通过后替换同一报告范围的 current，不保留旧报告正文。Macro Agent 使用冻结研究包和 typed references，
Main Session 在 `MacroFinalize` 前后阅读自然语言内容；程序通过只证明数字和引用关系合法。

## 5. 单项目提效方式

1. 先从 prior bundle 和当前上游简介建立当前项目事实清单；
2. 默认读取已经冻结的来源快照，不重复联网；只有证据缺口、冲突或当前状态依赖时才访问官方源；
3. 可靠结构化字段、Evidence、Taxonomy 和高质量文字可以保留；
4. 审计 `editorial`、问题/产品/差异、业务/商业/技术自由文本、Claims 和全部 Brief；
5. 每次改写 Claim 或技术事实都拆分并核对其主体、动作、对象、数字、状态、许可证、组件、权限、
   开发者、URL 与时间，确保 Evidence 摘录直接覆盖全部非空原子事实；Editorial、分析字段、质量
   边界与 Brief 中的可核验事实也必须进入 Claim–Evidence 闭环。上游、prior 与当前官方来源冲突时
   明确时间边界，并在锚点自检中记录 prior 的纠正或移除原因；
   Self Review 1.3 必须以结构化清单逐条覆盖全部 Claim，为每个原子事实登记来自对应 Evidence
   摘录的逐字短引，并登记 Claims 之外用户可见字段中的具体可核验事实及其 Claim 映射；程序校验
   清单完整性、引用关系和短引确实存在，语义真值仍由 Worker 与抽样审读判断；
6. 即使只改少数字段，也创建候选 `analysis_id` 并输出完整 Bundle；校验前不覆盖 current，晋级成功
   后删除旧 Bundle。

`one_sentence` 必须保留具体用户任务/场景、能力/工作流和问题/结果，但这些是语义要素，不是固定
句法。句子从项目最有辨识度的事实自然展开，禁止批量复用“面向—通过—帮助”或通过模板轮换制造
表面多样性；“面向”不得成为默认起句或用户框架，也不能集体改用“项目名 + 把/将能力 + 供/让
用户”。独立 Worker 按稳定项目标识取得编辑角度，但仍须根据项目事实自由组织语法。所有自由文本
数组都必须是自然语言，不能复制
Taxonomy ID、snake_case 枚举、字段名或内部状态，也不能只把它们直译成宽泛上位类别。

## 6. 完成条件

- 冻结清单全部使用当前 Project Prompt 生成并晋级为 current，或有明确异常记录；
- 无重复、活动 Attempt、未处理 Review/Repair/Failed；
- 每个刷新 Bundle 都有完整标准文件和 Agent 语义自检文件；
- Pilot、每 300 项和最终边界的程序冻结样本完成 Main Session 有界语义抽读；
- 抽读不阻塞正常晋级与补位；系统性缺陷停止 Campaign，孤立缺陷只重做对应项目；
- `docs/operations/项目 Insight 内容刷新进度.md` 在 Pilot、每 300 项和异常边界由控制面更新；
- 全量后只 Compile 一次，并生成需要的当前 Macro/趋势结果；
- 数据库提交、Web Release、部署和 Git 均保持独立授权边界。

Main Session 的完整执行契约见
[`prompts/project-insight-content-refresh-goal.md`](../../prompts/project-insight-content-refresh-goal.md)，
逐项目契约见
[`prompts/project-insight-content-refresh-worker.md`](../../prompts/project-insight-content-refresh-worker.md)。
