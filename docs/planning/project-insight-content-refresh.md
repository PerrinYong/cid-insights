# Project Insight 全量内容质量刷新方案

## 1. 背景与结论

当前线上低信息简介不是 Web 临时生成：已确认有 62 个正式 Analysis 来自同一次增量运行并携带
模板性 `editorial.one_sentence`，Serving、RDS Web Release 和前端只是原样呈现。历史回填抽样
多数质量较好，但 Owner 决定对当前全部项目执行一次统一 Prompt 标准刷新，以同时处理未命中已知
模板句的潜在低信息字段，并建立后续 Project、Macro 和趋势内容质量基线。

本次不从零重做全部研究。每个 Job 绑定当前正式 Analysis 作为不可变 prior input，复用可靠
Evidence、来源快照、Taxonomy、事实和高质量文字；Worker 逐字段审计自然语言，只重写需要修复的
内容，再输出完整的新 Analysis 版本。

## 2. 语义与程序边界

自然语言是否具体、真实、属于当前项目、有洞察或表达自然，只能由版本化 Prompt、逐项目 Worker
第二遍审阅和 Main Session 跨项目审计约束。程序只负责：

- 冻结项目清单、绑定 prior Analysis 和来源指纹；
- Job、Attempt、Worker、去重、恢复和不可变晋级；
- JSON Schema、必需文件、ID、Evidence 引用、Taxonomy 和跨文件关系；
- 记录 Agent 自己提交的 `content-quality-self-review.json`，但不把自我声明当作程序已理解语义。

禁止新增关键词黑名单、相似度阈值或句式评分器并将其称为语义校验。Main Session 必须实际阅读
Pilot 和检查点样本。

这不是本次刷新专用的临时优化，而是后续分析任务的默认执行方式：LLM 是语义与程序的粘合剂，
只做无法确定性实现的项目理解、证据判断和自然语言生成；程序持续承担任务编排和全部重复工作。
Main Session 编写、迭代并监督程序，在 Pilot、检查点、异常和最终边界验收结果，不逐项目唤醒
Agent。宏观/趋势任务同样先由程序计算并冻结统计，再由 Agent 解释。

## 3. 生产契约

- Analysis Job：1.6；由 Job 固定 `required_analysis_id`，避免同日多轮 Pilot 的不可变版本冲突；
- `reason` / `analysis_mode` / `trigger_mode`：`content_quality_refresh`；
- Project Analysis：2.2；
- Project Prompt：`project-research-2.17`；
- 内容策略：`content-quality-refresh-1.2`；
- 模型：`gpt-5.6-terra`、`medium`、Standard；
- 并发：20 个程序维护的 Codex Worker 槽；
- 执行面：`codex_cli`，每项目独立临时上下文；
- 输出：标准 Project Bundle，加 `content-quality-self-review.json`；
- Macro/趋势 Prompt：`macro-insight-2.8`，模型为 `gpt-5.6-sol`、`medium`、Standard。

刷新 Job 只有在当前项目具有来源对齐、合格正式 prior Analysis 时创建。Job 始终绑定最近一个合格、
来源对齐且不含 `content-quality-self-review.json` 的预刷新 Analysis 作为稳定语义基线；失败或已被
取代的刷新结果保留为审计历史，但不能成为下一次刷新的 prior。缺失或 stale 项目先走普通增量研究。
相同来源指纹与相同当前 Prompt 已经完成的项目不重复刷新；Campaign 启动时冻结目标 Project ID
清单和每个项目的稳定 pre-refresh baseline 路径，活动 Job 与历史分配共同防止 20 个 Worker 重复
领取。冻结后每次补位只检查当前项目目录，不再为每个项目重复扫描全部正式 Analysis。后台监督
程序等待任意一个 Codex 进程完成，自动执行确定性 Finalize 并立即补位；Main Session 不参与逐项
调度。Campaign 同时冻结代码、Schema、Taxonomy、质量配置和 Prompt 的执行契约 SHA-256；任一
文件变化都会完成当前活动项目后停止补位，防止混用版本。

## 4. 执行阶段

### 4.1 准备

执行 `Preflight`、`Inspect`、`Status`，先处理活动 Attempt、Review/Repair 和来源增量。确认本机
`codex exec` 可用且已认证；程序固定维护 `worker-01` 至 `worker-20` 执行槽。

### 4.2 Pilot

以 20 Worker 处理 40 个项目。Main Session 逐份阅读全部新旧 Analysis、上游简介、Brief、Claims
和自检文件，同时跨项目检查事实归属、信息保留、虚假内容、unknown 边界和句式趋同。任何系统性
问题都通过升版 Prompt 和重跑 Pilot 解决，不对个别正式资产做无审计手改。

首轮 40 项 Pilot 证明具体事实与项目身份基本能够保留，但语义审计未通过：多数一句话仍以“面向”
为组织中心，且部分 `problem_model` 自由文本直接沿用了 `general_users`、`content_creators`、
`edit_content` 等 Taxonomy ID；其中 5 个语义回归锚点还丢失了 prior 中已有且受证据支持的具体
概念或 Claim 类型。该问题不能由 Schema 校验发现，也不能靠修补个别输出解决，因此
策略升至 1.1 并重跑完整 Pilot。新 Pilot 必须确认“面向”没有被简单移位或同义改写，且全部自由
文本使用自然、具体、可独立理解的项目语言；Taxonomy ID 只存在于 `taxonomy.*` 受控字段；prior
中仍准确且受 Evidence 支持的具体概念、机制、边界和 Claim 类型不得被删除或泛化。

第二轮 Pilot 的语言约束明显改善，但仍有同样 5 个语义回归锚点未恢复。调查确认第二轮 Job 读取的
prior 是首轮失败刷新结果，而不是刷新前基线；被首轮删除的概念已经不在输入中。实现因此改为稳定
预刷新基线。

第三轮 Pilot 已从稳定基线完成 40/40 晋级。Main Session 逐项阅读确认其中 38 项通过；5 个字面
短语“回归失败”实为改写后的等义表达，说明程序不能以字符串包含关系裁决语义。它们已改为供
Main Session 阅读的 `semantic_review_prompts`，不再冒充确定性质量门禁。第三轮仍发现 2 个真实
缺陷：1 项 `one_sentence` 整句英文，1 项用户自由文本直接写入 Taxonomy ID。Prompt 因此升至
2.14，并增加中文主叙述要求；确定性层只对精确 snake_case Taxonomy ID 泄漏执行格式阻断。第四轮
必须重新执行完整 40 项 Pilot 并通过人工语义审计后，才能放行全量刷新。

随后多轮 Pilot 用于验证后台自动执行器的恢复和补位行为：修复了运行级 Prompt 元数据遗漏、使用
有界活动列表定位精确 Run、以及进程成功但 Attempt 未完成时未自动重试的问题。第七轮由 20 个程序
Worker 槽自动完成 40/40，确认 `Codex → 校验 → Finalize → 立即补位` 不需要 Main Session 逐项
介入。语义审计确认 40 项均包含真实、项目特定的信息，未发现低信息填充、Taxonomy 泄漏或跨项目
污染；但多数 `one_sentence` 又收敛为“项目名 + 把/将能力 + 供/让用户”的新骨架，因此该 Pilot
仍不放行全量。Prompt 升至 2.15，并按 `project_id` 末位稳定分配产品定义、场景问题、输入输出、
用户工作流、结果差异或证据状态等编辑角度；这些角度不是模板，下一轮 Pilot 必须同时通过逐项
语义审计和语料库级结构分布审计。

第八轮启动阶段被外层命令时限中断，只准备出 14 个初始 Run；恢复后监督器没有填充其余 6 个空槽。
恢复逻辑已改为启动时通过同一原子领取路径填满所有缺失槽。该轮还发现 Worker 以“项目 + 日期”
生成 Analysis ID，同一项目在同日多轮 Pilot 会与已有不可变版本冲突；Analysis Job 因此升至 1.6，
由程序写入 Run 唯一的 `required_analysis_id`，Prompt 升至 2.16 并要求全部输出逐字引用。低置信度
样本同时表明 Worker 不应按 unknown 数量机械降低置信度；刷新 Prompt 已重申只评价实际输出 Claim
和边界的证据强度。修复通过完整 Verify 后必须另起 Pilot，不混用旧执行契约。

第十轮成功验证 20 槽启动和完成即补位，但 3 个 Worker 复制/生成了非权威
`analysis-execution.json`，其中重复 `result_files` 被 Finalize 拒绝。运行执行记录本来就应由程序在
验证后生成；实现现会把 Agent 同名文件保留为审计副本并从正式 Bundle 排除，Prompt 升至 2.17 并
明确禁止 Worker 写该文件。该修复只处理确定性运行元数据，不判断或改写自然语言语义。

同时发现一个更重要的发布隔离缺陷：Pilot 结果通过格式 Finalize 后会立刻参与“当前正式 Analysis”
选择，使尚未完成 Main Session 语义审计的内容污染 Compile 和语义回归。当前目录选择现会隔离
所有待审计或审计失败的 Pilot Bundle；40 项全部完成并经 Main Session 逐项与跨项目阅读后，必须
通过 `InsightRefreshAudit` 记录 `passed`，才允许这些版本成为当前结果。程序只执行隔离和状态
记录，不自行裁决语义质量；失败 Pilot 作为不可变历史保留但不会成为当前结果。

### 4.3 全量滚动刷新

Pilot 通过后，`InsightRefresh` 冻结剩余清单与 baseline 映射，并启动 20 槽后台监督程序，完成即
Finalize 和补位，不设置批次屏障，也不等待其他 Worker。每 200 个成功项目更新专用进度文档并由
Main Session 执行 `Status` 与抽读；不在循环中 Compile、构建 Web、截图、上传或发布。单个异常
只暂停对应 Worker 槽。

### 4.4 编译与宏观内容

全部 Project Insight 晋级后只 Compile 一次。为当前需要使用的最新完整周、完整月和趋势窗口创建
新 Macro Report 版本，历史报告保持不可变。Macro Agent 使用冻结研究包和 typed references，
Main Session 在 `MacroFinalize` 前后阅读自然语言内容；程序通过只证明数字和引用关系合法。

## 5. 单项目提效方式

1. 先从 prior bundle 和当前上游简介建立当前项目事实清单；
2. 默认读取已经冻结的来源快照，不重复联网；只有证据缺口、冲突或当前状态依赖时才访问官方源；
3. 可靠结构化字段、Evidence、Taxonomy 和高质量文字可以保留；
4. 审计 `editorial`、问题/产品/差异、业务/商业/技术自由文本、Claims 和全部 Brief；
5. 即使只改少数字段，也创建新 `analysis_id` 并输出完整 Bundle，不覆盖旧版本。

`one_sentence` 必须保留具体用户任务/场景、能力/工作流和问题/结果，但这些是语义要素，不是固定
句法。句子从项目最有辨识度的事实自然展开，禁止批量复用“面向—通过—帮助”或通过模板轮换制造
表面多样性；“面向”不得成为默认起句或用户框架，也不能集体改用“项目名 + 把/将能力 + 供/让
用户”。独立 Worker 按稳定项目标识取得编辑角度，但仍须根据项目事实自由组织语法。所有自由文本
数组都必须是自然语言，不能复制
Taxonomy ID、snake_case 枚举、字段名或内部状态，也不能只把它们直译成宽泛上位类别。

## 6. 完成条件

- 冻结清单全部使用当前 Project Prompt 生成新正式版本，或有明确异常记录；
- 无重复、活动 Attempt、未处理 Review/Repair/Failed；
- 每个刷新 Bundle 都有完整标准文件和 Agent 语义自检文件；
- 40 项 Pilot 和每 200 项检查点完成 Main Session 语义审计；
- Pilot 必须由 `InsightRefreshAudit` 记录通过后才进入当前正式目录选择；
- `docs/operations/项目 Insight 内容刷新进度.md` 在 Pilot、每 200 项和异常边界由控制面更新；
- 全量后只 Compile 一次，并生成需要的当前 Macro/趋势新版本；
- 数据库提交、Web Release、部署和 Git 均保持独立授权边界。

Main Session 的完整执行契约见
[`prompts/project-insight-content-refresh-goal.md`](../../prompts/project-insight-content-refresh-goal.md)，
逐项目契约见
[`prompts/project-insight-content-refresh-worker.md`](../../prompts/project-insight-content-refresh-worker.md)。
