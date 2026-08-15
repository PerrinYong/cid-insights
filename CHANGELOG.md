# Changelog

本项目使用清晰、可审计的变更记录。尚未发布的改动放在 `Unreleased`。

## Unreleased

### Framework

- 将 Macro Report 发布门禁从日常 Owner 批准改为确定性验证：Macro Prompt 2.6 / Report 2.1
  固定 `pending_validation → MacroFinalize → validated`，API、MySQL、Web Release 和控制面只接受
  已验证报告；Migration 0007 将旧审批列迁移为验证状态并移除 `owner_review`。同时统一当前与
  周期 Analytics Submission ID 的生成规则，确保 Analytics、Report 和 Web Release 依赖串联
  使用同一逻辑作用域标识；项目级 Review / Repair 机制保持不变。
- 对齐《CID Insights 程序统计分析与 Macro Insight 系统设计》Phase 1–4：Metric Registry
  显式保存分子、分母与精度门槛；周/月周期保存原始总体、分析覆盖、开发者与来源构成并覆盖
  零项目周期；新增 4/8/12/52 周、3/6/12 月滚动窗口，比较门禁保存覆盖与精度状态，趋势绑定
  Comparison。Chart Dataset / Spec 新增方法、时间、分母、版本溯源、程序计算区间和项目下钻，
  Macro Prompt 2.5 支持滚动窗口 Typed Reference。RDS Migration 0006、DuckDB 第 24 张关系表、
  API Store、Web 契约与测试同步完成；2,725 个真实项目编译通过 15 项对账，全量 Verify 通过。
- 完成 2026-08-01 第一阶段真实交付验收：使用 `gpt-5.6-sol` / `medium` 对 10 个真实 CID
  项目执行两批增量研究、证据校验、人工复核恢复、正式晋级与确定性编译，正式覆盖由
  111 增至 121。验收覆盖研究进程中断恢复、活动 Attempt 幂等等待、已分析项目重复触发、
  身份冲突、官网 404、官网文本回退与 Web 版本幂等；另生成并校验一份冻结统计周报，
  保持 `needs_review` 等待 Owner 决策。
- 修复 `Status` 的参数路由错误；Codex CLI 使用仓库内 UV 缓存，避免工作区沙箱访问用户级
  缓存失败；项目研究 Prompt 增加官方 URL 的有界安全 HTTP 回退。重复项目形成的零 Job
  维护运行现在自动收口为无发布终态，运行巡检不再要求不存在的发布摘要；正式分析回归
  优先使用随资产保存的真实 Job 契约。完整验证通过 252 个 Python 测试、15 个 Web 单元
  测试和 46 个桌面 / 移动浏览器 E2E。
- Web 开发与 Playwright 预览端口改为可通过 `CID_WEB_DEV_PORT`、`CID_WEB_PREVIEW_PORT`
  配置，并使用避开 Windows 常见保留区间的默认值；解决 WSL / Hyper-V 动态保留 4173 后
  本地 E2E 无法启动的问题。

- 将 `docs/operations` 从六份、约 2,000 行的重复说明收敛为三份分工明确的文档：
  `日常操作.md` 按场景连接数据解析、项目 / 宏观 LLM、程序统计、上传和异常处理；
  `构建与部署.md` 连接本地构建、RDS、API、Web、ECS cron、首次上线与回滚；
  `运行质量与恢复参考.md` 保留首次基线、自动化、Attempt、复核、质量与发布不变量。
- 将数据处理、确定性分析、项目 LLM Insight、宏观 / 趋势 Insight、线上提交和工程验证
  收敛为可发现的统一任务控制面。新增 `scripts/control-steps.json` 与 `Steps` 查询阶段；
  人类和 Agent 共享 PowerShell、BAT、POSIX Shell 入口，Agent 只需按步骤查询并执行，
  LLM 阶段仍统一选择 Codex CLI 或复用同一 Prompt 的 Session handoff。
- 新增仓库根级 `AGENTS.md`，以最小篇幅固定工程边界、控制面入口、增量去重与模型来源
  约束、迭代和验证规则，并给出项目级、多批回填及宏观 Insight 的 ChatGPT Desktop
  Session 入口 Prompt；详细实现仍以现有架构文档和 Runbook 为准。
- 固化 Linux / Windows 运行边界：MySQL、FastAPI 与 Vue Web 部署在 Linux；项目级和宏观
  LLM Insight 在 Windows 本地执行并经认证 API 上传。新增 `AnalyzeLoop` Codex CLI 有界
  批处理、`DesktopAnalyze` 入口以及可生成绝对工程根的 ChatGPT Desktop Session Prompt；
  两种界面继续复用相同 Job、分析 Prompt、Schema、去重、模型来源和逐批 Finalize 门禁。
- 完成 ADR 0011 的工程实现：使用 PyMySQL 与 MySQL 8 Migration 建立内容寻址 Raw、
  Core current + version、不可变 Project Insight、周期 Analytics、Report 和轻量
  Web Release；数据库只保留一份可替换的 current Web projection，不按发布版本复制
  全部项目详情。新增 Analytics / Report / Web Release API 和上传 CLI；由于旧版本未上线，
  删除整包 Publication、旧 Macro Insight 路由和直连 `DatabaseSync`，新增
  `SubmitCurrent` 与 `PublishOnline` 跨平台控制入口。Macro 报告新增 `MacroApprove` 与不可变
  `owner-review.json`，Report 上传和 Web Release 均拒绝未批准报告。
- 接受 ADR 0011：生产持久化目标从 PostgreSQL 调整为阿里云 RDS MySQL 8.4，并将完整
  Publication 收敛为增量 Raw / Core / Project Insight、按周/月冻结的 Analytics 与
  Report，以及只保存当前引用的轻量 Web Release。程序继续负责全部统计和图表数据；
  LLM 只解释冻结指标。该条记录的是决策过程，具体实现见上条。
- 将 FastAPI 内部按路由装配、认证依赖、提交契约、本地产物加载、HTTP/CLI 和数据库 Store
  划分，以 OpenAPI 回归固定路径、方法和 `Idempotency-Key` 协议。当前仅实现
  `MySqlApiStore`，数据库无关 `ApiStore` 为未来 PostgreSQL Adapter 保留迁移边界；不维护
  未上线协议和旧 Store 类别名。日常生产统一经认证 API 写入 RDS，本地 Scheduled task
  当前暂停，Owner 先手动跑通完整流程。
- 接受 ADR 0009：将 LLM Insight 拆分为项目级结构化研究与聚合级宏观研判，两者之间
  由 Python 确定性统计隔离。项目级结果覆盖分类、现状、业务、商业模式和技术实现；
  聚合级 Agent 只解释冻结的 Metric Snapshot、Insight Candidate 和代表项目，不重新
  计算数字。定位、总体设计、架构、数据模型、RDS 归属、内容运营、路线图和当前状态
  已同步；Macro Insight Job、报告 Schema、引用校验和运行入口明确列为下一阶段实现。
- 接受 ADR 0008：生产持久化采用阿里云 RDS for PostgreSQL 17，并以 `cid_raw`、
  `cid_core`、`cid_insight`、`cid_analytics`、`cid_ops` 五个 Schema 分离原始数据、
  规范实体、LLM Insight、最终编译结果和运行审计。新增 Psycopg 3 存储模块、版本化 SQL
  Migration、不可变哈希校验、幂等事务同步和状态检查。该方案已被 ADR 0011 取代，相关
  PostgreSQL 实现、环境变量和 `DatabaseSync` 已删除。Agent 不直写数据库；DuckDB /
  Parquet 继续承担确定性计算与 SQL 对账。
- 接受 ADR 0007：`PerrinYong/cid-insights` 作为私有生产仓库保存完整工程与分析资产；
  公开仓库 `PerrinYong/chinese-independent-developer-insights` 只发布成果摘要、产品截图
  和网站入口，并以 `public/chinese-independent-developer-insights` submodule 接入；
  正式 Web 发布到 Project Owner 个人博客子域名，周报、公众号和其他自媒体作为持续传播
  与业务化渠道。仓库许可证同步改为私有、保留所有权利。
- 统一所有项目 Insight 入口的程序化去重与审计：Analysis Job 1.2 记录触发模式、入口和
  请求时间；每日变化、指定项目和增量 N 队列均跳过当前合格正式分析与活动队列，
  `begin-research-attempt` 在 Agent 开始前再次按项目、来源指纹和质量策略拦截重复研究。
  新增跨平台 `Analyze` 控制面、`prepare-projects` 指定项目入口、正式
  `analysis-execution.json`，以及可重建的 Owner JSON / CSV 分析历史索引，逐项目连接
  分析时间、触发方式、Agent、精确模型版本、结果目录和文件清单。
- CLI 与 ChatGPT Desktop Session 统一复用 `prompts/project-insight-run.md`：生成后的 Prompt
  只注入一次绝对工程根，工程内输入输出使用相对路径；Codex CLI 额外通过
  `CID_INSIGHTS_*` 环境变量获得工作区、运行、pending Job、Prompt、结果摘要、额度和模型
  上下文。Agent Run 与正式执行记录新增 `execution_surface`，区分 `codex_cli`、
  `chatgpt_desktop_session` 和 `chatgpt_desktop_scheduled_task`；项目研究 Prompt 升级为
  2.3。
- 收敛第一阶段 Owner 控制面：PowerShell、BAT 和 POSIX Shell 三个薄入口共享
  `scripts/cid_insights.py`，统一提供 `Status`、`Prepare`、`Research`、`Finalize`、
  `Compile`、`Verify` 和 `Preview`，其中
  `Research -ExecuteAgent` 通过官方 `codex exec` 固定使用 `gpt-5.6-sol` /
  `medium`、工作区写入沙箱和实时检索；不能调用 CLI 的宿主仍可执行同一脚本生成的
  有界 ChatGPT Desktop 交接文件。新增第一阶段交付文档和 88 / 100 成熟度审计，明确
  历史覆盖率是内容进度而非系统交付门槛。
- Agent Run 升级至 1.1，新产物必须记录实际推理强度；Serving 分析健康契约升级至
  1.3，在项目详情和方法页公开模型、推理强度及其分布。Agent Run 1.0 保持兼容，其
  缺失推理强度明确显示为“历史运行未记录”，不事后猜测。当前标准配置已统一为
  `gpt-5.6-sol` / `medium`。
- 完成 Z3r0、ChatCrystal、ChartMini、Pokecut、LeafResume、Octopus、
  xinsight智创汇和表极客手表应用商店的有界研究与确定性发布；正式 Insight 达到
  111 / 2,725（4.1%），521 / 521 条声明具有 Evidence，正式浏览器数据更新为
  `data-084e5f521de0c3be1a0b`。
- 完成首个 `trend_balanced` 正式维护批次 `backfill-2026-07-30-01`：使用 Codex /
  `gpt-5.6-sol`、Prompt 2.2 和 Evidence 1.1，在六个 30 天趋势分段中选择 8 个不同
  开发者项目并全部通过自动校验；正式覆盖增至 87 / 2,725（3.2%），数据版本更新为
  `data-bf1515e95eaa73ffec5b`。双期时间分布仍未达标，因此程序继续抑制变化候选。
- 历史 Insight 回填由全局 `stable_sample` 收敛为 `trend_balanced`：程序在近期与对照期
  的 30 天分段之间轮转补齐欠覆盖样本，同时保留稳定项目顺序和开发者多样性，分段达到
  门槛后再自动回到全局稳定抽样。Analytics 契约公开各分段覆盖诊断，趋势页公开时间
  分布门槛状态；只有双期项目数、整体覆盖率和时间分布全部达标时才允许生成变化候选，
  避免 7 月样本集中掩盖 5—6 月及对照期空白。
- 完成 8 项目容量试验与维护批次 `backfill-2026-07-29-07`：使用 Codex /
  `gpt-5.6-sol`、Prompt 2.1 和 Evidence 1.1 发布 Chinese Name Generator、
  极简翻页时钟、拼豆图纸生成器、JetBrains Maple Mono、Gmeek、记忆碎片、简具 QQ
  空间相册导出工具和 iMessage AI 助手。8 次研究尝试全部成功，新增 38 / 38 条有
  Evidence 的声明与 15 / 15 条可复核来源快照，正式 Insight 提升至 79 / 2,725，
  当前发布为 `data-f4756e608f4507b94fbd`。真实试验的观测中位分析时长约 5.6 分钟，
  因此统一日程研究额度由 5 提升至 8，使当前历史覆盖的理论完整循环下限由 530 降至
  331；新增与变化项目仍优先使用同一额度。
- 真实批次发现 Agent 为 7 / 8 个项目提交了单项目功能或实现名词，导致不必要的
  Taxonomy 人工复核。产物修订撤回这些未被接受的新词，保留正文和事实细节，并通过
  `resume-review`、Bundle 哈希和二次确定性校验留痕；项目研究 Prompt 升级到 2.2，
  将 `taxonomy_suggestions` 明确收敛为“现有词表无法表达、且可跨项目复用的核心概念”
  才允许使用的例外机制。未被任何入口引用的旧 `daily-project-research.md` 已删除，
  日常自动任务继续以统一的 `prompts/daily-production.md` 为唯一编排 Prompt。
- 完成维护研究批次 `backfill-2026-07-29-05`：使用 Codex / `gpt-5.6-sol`、Prompt 2.1
  与 Evidence 1.1 发布短剧大王、GI Damage Calculator、Slay the Spire Calculator、
  IP.IM 和 GPT Image 2。5 次研究尝试全部成功，27 / 27 条声明均有 Evidence，11 / 11
  条 Evidence 均保存经过 SHA-256 校验的来源快照；短剧大王明确保留版权来源和当前服务
  状态未知边界，GPT Image 2 明确区分 OpenAI 官方模型事实与第三方平台的接入声明。正式
  Insight 提升至 66 / 2,725，当前发布为 `data-51749452be0d0294ba67`。
- 运行检查现在会根据运行类型推荐正确的发布命令：日常运行继续使用 `publish-run` 推进
  成功来源基线，历史回填和人工复核改为使用 `publish-approved` 保持来源基线不变；新增
  双向回归，避免维护者复制错误命令后才被发布安全护栏拒绝。
- 完成维护研究批次 `backfill-2026-07-29-04`：使用 Codex / `gpt-5.6-sol`、Prompt 2.1
  与 Evidence 1.1 发布 Self-hosted Server、Nexty.dev、smartimagix、PHP中文站和
  新百词斩助手。5 次研究尝试全部成功，24 / 24 条声明均有 Evidence，15 / 15 条
  Evidence 均保存经过 SHA-256 校验的来源快照；对已关闭、产品定位变化和只能取得有限
  官网正文的项目保留明确未知边界。正式 Insight 提升至 61 / 2,725，当前发布为
  `data-645fe2523d15ae139477`，README 与产品预览同步展示确定性结果，详情预览样本更新为
  Nexty.dev。
- 方法页的数据版本历史在窄视口发生横向滚动时，现在以具名 Region 提供键盘焦点入口；
  浏览器回归明确检查该容器可聚焦，避免版本数量增长后 Safari 键盘用户无法访问完整表格。
- 日常准备现在会在任何抓取、链接探测或文件写入前拒绝复用已经完成的 Run ID，并明确要求
  使用新的运行标识；真实复测确认旧运行的文件哈希保持不变。运行检查同时按运行类型识别
  发布凭据：日常运行要求 `publication-summary.json`，历史回填和人工复核接受维护发布
  摘要，不再把已正确发布的维护批次误报为待修复。
- 完成真实零任务增量运行 `2026-07-29-link-health-17`：上游 revision 保持
  `a1960bb68f3db20d8111bfee4ad7ac44d4434eef`，未创建重复 Agent Job；按链接健康策略
  复查 100 个入口后，站点存在或限制自动检查的项目由 2,158 增至 2,162，待复查由 567
  降至 563，没有确认新的失效链接。结果发布为 `data-797accfb5bb2491945d0`。
- 完成维护研究批次 `backfill-2026-07-29-03`：使用 Codex / `gpt-5.6-sol`、Prompt 2.1
  与 Evidence 1.1 发布 lencx/ChatGPT、AIInLink、诗雨、AIColoringPages 和 SVG to
  PNG。对历史项目保留关闭与未知边界；其中 SVG to PNG 明确识别为原域名已被其他业务
  重新利用，避免把 HTTP 可访问误判为原产品仍可用。正式 Insight 提升至 56 / 2,725，
  本批 24 / 24 条声明均有 Evidence，12 / 12 条 Evidence 均保存可复核来源快照；当前
  发布为 `data-3ae1ebc8516aaf1ee18a`。
- 关闭项目的详情页不再把原始 URL 表述为“访问产品”，统一改为“查看历史入口”；链接与
  数据协议保持不变，并以真实关闭项目补充浏览器回归，避免域名转手后形成仍在推荐产品的
  错觉。
- 完成维护研究批次 `backfill-2026-07-29-02`：使用 Codex / `gpt-5.6-sol`、Prompt 2.1
  与 Evidence 1.1 发布芦苇、SiYuan、MoreiTunesConnect_iOS、共鸣 Chat 和幸运硬币。
  对下架或失联项目只保留可验证的历史定位与未知项，不把旧产品介绍写成当前能力。正式
  Insight 提升至 51 / 2,725，240 / 240 条声明有 Evidence，69 / 159 条 Evidence 保存
  可复核来源快照；当前发布为 `data-f321b0d9e795bdbb030b`。
- 新增 8 类代表项目的可执行语义回归集和 `check-semantic-regression`：除 Schema、
  Evidence 和 Taxonomy 校验外，继续约束主领域、主任务、AI 角色、声明类型、最低证据
  覆盖和关键编辑概念。验证结果分别报告 Agent 筛选与 Owner 人工批准数量；初始样本均
  明确为待 Owner 批准，不把 Agent 自检冒充人工审核。本地 `Verify` 已纳入该门禁。
- 完成维护研究批次 `quality-repair-2026-07-29`：使用 Codex / `gpt-5.6-sol`、Prompt
  2.1 与 Evidence 1.1 研究并复核 Invoice-Downloader、Fin-Agent 和 moyu-fish。三项
  Insight 均保存实际 Agent / Model、来源内容快照和 Review Resolution；Invoice-
  Downloader 不再把上游“自动开票”误写成官方已证明能力，Fin-Agent 不把营销能力解释
  为投资结果保证，moyu-fish 明确区分“Claude Code 风格”与 AI 能力。当前公开数据为
  2,725 个项目、46 份正式 Insight、217 / 217 条声明有证据、53 / 143 条 Evidence
  具备内容快照，发布为 `data-a9d3cc5697c4e8318130`。
- 修复维护批次全部完成时误走日常发布、从而可能用旧维护快照回退来源基线的问题。发布模块
  现在拒绝把人工复核或历史回填运行交给 `publish-run`；Owner 脚本按 `run_kind` 分流，
  `publish-approved` 同时负责维护批次的检查点发布和最终收口，两个阶段都只基于当前成功
  来源基线重建结果且不会推进它。新增回归覆盖部分发布、完整维护发布、重复发布、基线保持
  和日常发布硬拒绝。
- 完成真实日常增量运行 `2026-07-29-link-policy-11`：固定上游 revision
  `a1960bb68f3db20d8111bfee4ad7ac44d4434eef` 后，使用 Codex / `gpt-5.6-sol`、
  Prompt 2.1 与 Evidence 1.1 研究并发布 FLUX 3 AI Image Generator、FLUX 3 Video
  Generator 和小游戏大集合。3 次研究尝试全部成功，每条 Evidence 均保存本次实际读取的
  来源内容；小游戏项目提出的非必要新标签由 Owner 复核后收敛到现有受控 Taxonomy，并通过
  `resume-review` 留痕。该次公开数据为 2,725 个项目、43 份正式 Insight、201 / 201 条
  声明有证据、28 / 118 条 Evidence 具备内容快照；新增来源任务已清零，结果发布为
  `data-b5ed299ec71e26c8d115`。
- 分析健康现在把“声明有 Evidence 支持”与“Evidence 已保存当时来源内容”拆成两个
  可复算指标：功能上线的数据版本 `data-8257b5427128a041f18f` 中，188 / 188 条声明
  均有证据，但 104 条 Evidence 中只有 14 条（13.5%）绑定了经过 SHA-256 校验的来源
  快照。方法页同时逐项显示最近 Agent Run 的
  快照证据数，并从当前版本起把覆盖率写入版本历史；旧 Evidence 1.0 不再因为保留 URL
  就被误解为具有内容级复核能力。Serving 数据版本指纹也纳入来源快照清单；快照捕获时间、
  内容哈希或截断状态改变时会生成新版本，不会静默复用原数据版本。
- 本地 Owner `Verify` 现在把全部 JSON Schema 导出到经过路径约束的临时目录，并逐文件
  对比 `packages/contracts/schema` 的文件集与 SHA-256；契约代码更新而公开 Schema
  未同步时会在测试和构建前失败。临时目录无论成功或失败都会清理，本地门禁与 CI 的
  Schema 漂移检查不再存在覆盖差异。
- 链接探测不再把 `HEAD` 的 400、404、405 或 501 直接当作项目入口失败，而是按
  Link Health Policy 1.1 使用带 `Range: bytes=0-0` 的有界 `GET` 复核；只有 GET
  仍失败才累计连续失败。当前快照中抽查 16 个 HEAD 404 入口时，有 2 个通过 GET
  恢复为 200，验证该边界能够减少服务器不支持 HEAD 导致的假阴性。每条检查记录同时
  保存实际探测策略版本；旧策略下的待复查异常会优先迁移，但新策略的连续失败从 1
  重新计数，不会把方法变化误当成独立的第二次失败。检查额度始终先覆盖从未检查的新项目，
  再处理旧策略异常和到期复查，避免历史维护挤占新增入口。真实增量运行
  `2026-07-29-link-policy-11` 捕获上游新增的 3 个项目并优先确认其入口均返回 200，
  同批 97 个旧策略异常中 4 个恢复为站点存在；新分母 2,725 下仍保持完整检查覆盖，
  没有确认失效。新增项目 Insight 保持 pending，正式发布等待下一次 GPT-5.6+ 研究额度。
- 数据健康不再只给出“未结构化项目项”的聚合数字：Serving 1.1 有界公开导致项目未入库的
  来源问题、文件、行号、原因和原文，并校验明细数量与解析汇总一致；方法页可直接回到固定
  上游 revision 的对应行。当前唯一缺口是历史记录 `Key Master` 的项目 URL 为空，系统
  保留证据但不编造入口或项目身份。
- 十次连续、上游 revision 不变且没有 Agent Job 的真实增量维护批次共检查 922 个此前
  未覆盖的主链接；首次检查覆盖由 1,800 / 2,722 提升至 2,722 / 2,722，其中 2,151 个
  站点存在或限制自动检查，571 个异常仍待连续复查，未确认新的失效链接。最新结果发布为
  `data-ac72449f82f7d063a8f8`，全部批次均未消耗项目研究额度。
- Overview、分析健康和数据健康中的公开比例指标现在必须携带可对账的分子与分母；非空
  分母下的 `value` 必须能确定性复算，分子不能超过分母。零分母只接受明确的 0（无样本）
  或 1（空集合完成）约定，所有公开指标值及计数分量均不得为负；损坏数字会在生成 README
  或网页前被拒绝。
- 链接健康快照现在在契约入口重新对账项目 ID、状态分类、确认 / 待复查数量、检查覆盖率和
  站点存在率；重复项目或被外部写坏的汇总值会在进入聚合与发布前被拒绝。当前正式快照及
  9 份历史运行快照均通过严格回放，既有 `1.0` 数据形态和生成结果保持不变。
- 两次真实、无来源变化的增量维护批次只检查 200 个此前未覆盖的主链接，没有创建 Agent
  Job；链接检查覆盖由 1,600 / 2,722 提升至 1,800 / 2,722。数据健康指标和 README /
  Owner 摘要同时把 `restricted` 准确说明为“站点存在或限制自动检查”，不再无条件称为
  “可达”；两批均未确认失效链接。
- 项目详情在同一 SPA 组件内切换相似项目时，会在新请求开始前清空旧项目上下文，并以请求
  序号拒绝迟到响应写入当前页面；慢请求、失败或快速往返期间，不会把其他项目的名称、分析
  和证据归属给当前 URL。桌面与移动端回归使用真实相似项目和乱序详情响应验证该边界。
- 产品预览捕获不再绑定固定的 Vite `4173` 端口，而是由操作系统为本次隔离运行分配可用
  端口；本地已有预览、测试或其他服务时，Finalize 不会在完成数据发布后因端口冲突失败。
- 在来源 revision 不变且没有新增 Agent Job 的真实增量运行中，又按策略检查 100 个此前
  未覆盖主链接；覆盖推进至 1,600 / 2,722，包含 1,262 个可达和 338 个待复查链接，仍无
  确认失效。结果已发布为 `data-2186c4f7a29f8b69dd0b`，没有消耗项目研究额度。
- 版本历史和 Owner 状态摘要现在延续来源快照 / 结果生成双时间语义；历史比较账本分别展示
  两个时间，旧版本缺少来源快照时明确显示“未记录”，而不是用构建时间代替同步时间。
- Serving 元数据、README 摘要、全局数据范围提示和方法页现在分别展示“来源快照时间”与
  “结果生成时间”；旧来源快照上的重新构建不再仅凭新生成时间表现为数据刚刚同步。旧版
  Serving 元数据保持可读兼容；产品暂不使用未经配置的任意天数阈值宣称数据过期。
- 项目详情现在呈现主链接的确定性健康状态：未检查、已检查可达、自动访问受限、异常待复查、
  已确认失效和安全禁止打开保持不同语义；一次超时不会被包装为失效，只有达到连续失败门槛
  才显示“已确认失效”，本地 / 私有 / 保留网络目标不会生成可点击外链。链接状态通过按需
  `data-health` 索引提供，不复制到 2,722 条项目目录记录；真实项目索引保持 2.1 MB 性能
  门禁内，桌面 / 移动端回归覆盖可达与不安全两条路径。
- 统一首页、发现、项目库、趋势、图谱、报告和方法页的数据范围提示：明确区分全量项目目录
  与已审核语义样本，使用真实分子 / 分母显示当前分析覆盖率，并允许在原页面展开 Serving
  限制和进入完整方法页；不再用同一组“样本”文案混合表达确定性目录统计与部分语义洞察。
  桌面 / 移动端回归覆盖全部主要入口、限制展开和方法导航。
- 统一全部主要数据页面的可访问首次加载状态，并用桌面 / 移动端延迟请求回归证明
  Discover、Trends、Landscape 与 Reports 不会再把“数据尚未加载”短暂表达为无分析、
  样本不足或未达到发布门槛；加载组件统一使用 `role=status`、`aria-live` 与
  `aria-busy`，Project、Overview 和 Projects 也复用同一语义。
- 为全部主要数据页面增加统一、可键盘操作的错误重试状态；版本指针或 Payload 请求失败
  后会释放被拒绝的 Promise，用户可在同一路由重新加载而无需刷新整页。桌面 / 移动端
  回归覆盖首次 `current.json` 返回 503、错误呈现、重试与真实数据恢复。
- 新增本地只读 Owner 复核工作台与 `Review` 入口：从真实 review / rejected 队列集中呈现
  项目、实际 Agent / Model、质量信号、校验原因、文件路径和 `resume-review` 命令；
  pending 研究任务不混入复核，页面不写回任务、不暴露 Evidence 摘录，并由 Git 忽略，
  不进入 README、Serving 或公开网站。
- 为单项目 Agent 研究建立有界尝试账本：默认最多 3 次、单次 120 分钟，active 尝试幂等
  返回并阻止并发，超时尝试记为 interrupted，失败输出在重试前归档；`inspect-runs`
  公开尝试、失败、active、超时和耗尽计数，并在达到上限后强制 Owner 审阅和留痕授权，
  避免无人值守任务无限重试或覆盖失败现场。
- Owner `Finalize` 现在先巡检目标运行，再执行任何确定性写入；`wait`、`review` 或
  `repair` 会在 `process-run` 前停止，避免维护者与仍在写 Analysis Bundle 的本地 Agent
  并发读取、移动或发布同一任务目录。
- `inspect-runs` 的研究生产指标不再局限于 pending：completed、review queue 和 rejected
  中的尝试账本也计入总尝试、明确失败、中断、发生重试的 Job 和 Owner 授权次数；恢复动作
  仍只受 pending 状态影响，兼顾运行安全与历史可观测性。
- 通过校验的研究尝试账本现在随正式 Analysis Artifact 持久化并参与 Bundle 指纹；
  `analysis-health.json` 和方法页公开尝试历史覆盖率、未成功尝试率、重试占比与 Owner
  授权聚合，历史无账本资产保持“未记录”，不把未知错误表示为零。
- 方法页对所有零分母比例统一显示“无可用样本”，并为接近但未真正达到 0% / 100% 的
  比例保留边界精度，避免把尚未持久化尝试账本、可比较复核或 2,759 / 2,760 的解析覆盖
  误读为零失败或完整覆盖；浏览器回归同时验证数值和样本语义。
- 在上游 revision 不变且未创建 Agent Job 的有界日常运行中检查 100 个到期主链接，
  链接覆盖由 1,300 推进到 1,400 / 2,722，并发布 `data-29a8fc0d6f848eb6bbf0`；本次没有
  消耗新增项目研究额度，也没有新增确认失效链接。
- 链接健康现在把“待复查异常”作为正式、可对账的中间状态：快照校验
  `可达 + 待复查 + 已确认失效 + 安全跳过 = 已检查`，旧版快照可确定性补算；方法页、
  README 与 Owner 状态不再让首次超时或临时错误消失在分母中。真实无 Agent Job 运行又
  检查 100 个链接，当前为 1,500 / 2,722 已检查、1,187 可达、313 待复查、0 确认失效，
  发布版本为 `data-6d154a8a15a4cd9fb696`。
- 将 Codex Desktop 实际 `automation.toml` 纳入生产 Preflight：确定性核对任务 ID、
  ACTIVE 状态、每日时间、模型及 GPT-5.6 最低门槛、推理强度、通知策略、本地执行环境、
  具体 Codex 项目、唯一仓库目录和版本化 Prompt 引用；仓库日程与真正触发器漂移时不再
  依赖人工发现。
- 新增只读 `inspect-production-readiness` 门禁和 Owner `Preflight` 入口：Scheduled task
  在任何同步、研究或发布前确定性验证仓库根、当前 commit、完整 Git 工作区、来源基线、关键
  配置，以及链接健康 / 身份审计状态与来源的兼容性；失败时输出机器可读问题并非零退出，
  不再只依赖 Agent 阅读 Prompt 后自行完成安全检查。
- `inspect-coverage` 新增基于正式、输入新鲜 Agent Run 的容量规划：公开耗时样本数、
  中位研究耗时、当前循环预计占用时间和剩余总研究时间，并按版本化日程配置输出
  30 / 90 / 180 / 365 天覆盖情景；没有宿主 token / 费用遥测时保持未知，不从墙钟耗时
  伪造成本或完成日期。
- 浏览器数据发布在新版本完整校验并切换 `current.json` 后，自动删除名称严格匹配
  `data-<20位十六进制>` 的旧公开数据包；非版本目录和符号链接保持不动，Windows 本地预览
  锁定旧目录时延后到下一次幂等发布重试，避免仓库与部署包随每日发布线性增长。
- Owner 当前状态文档新增由已校验 Serving 确定性生成的受控区块，并由 Finalize、
  Scheduled task、Verify 与 CI 共同维护；移除活动运行、剩余队列和理论循环数等只能从
  本地实时状态获得的重复数字，避免下一次无人值守发布因手工文档漂移而失败。
- 维护批次新增安全检查点发布：人工复核或历史回填运行仍有 pending、但已产生 approved
  资产时，`publish-approved` 会立即晋级已验证 Insight 并重建分析、Serving、网页数据和
  README 摘要，同时保留运行 `partial` 状态、待研究任务和全部来源基线；重复执行保持
  同一数据版本，避免单项目成果被同批次剩余任务阻塞。首个真实检查点已发布
  agent-xiaohongshu-workbench 与 shex，正式覆盖达到 40 / 2,722，188 / 188 条声明具有
  104 条 Evidence，公开版本更新为 `data-e1d4403d6cc66cb2bb4e`。
- 核验上游 2018 年原始提交后，确认 `Key Master` 的项目链接从首次提交起即为空；解析器
  现将其归类为 `missing_project_url` 来源质量警告，保留未结构化计数但不虚构项目入口、
  项目身份或 Agent 任务。相同来源 revision 的确定性重跑将解析错误从 1 降为 0，
  链接检查覆盖推进到 1,200 / 2,722，并发布 `data-eeaa868a484fe401092c`。
- 完成模型门槛迁移后的首个真实日常增量：使用 `codex / gpt-5.6-sol` 研究并发布
  WebVideoHarbor、youtube-sumup.com 与月可，所有正式分析均保留实际 Agent、模型、
  Prompt、来源快照和证据；正式样本达到 38 个项目、176 条有证据声明和 99 条 Evidence。
- 修复真实 Serving 数据下首页与趋势页大号百分比数字因负字距产生的字符重叠，并收敛
  移动端首页主标题的断行：保留桌面编辑式两段结构，避免在中文词语中间断行；新增桌面
  与移动端浏览器回归，验证响应式标题和百分比排版契约。
- 日常准备摘要新增相对最近成功发布来源快照的解析错误差异：分别记录基线、当前、新增和
  已解决数量，并用不依赖行号的语义身份避免普通行位移产生假回归；`inspect-runs` 会以
  `new_source_parse_errors` 提醒 Owner 检查新增格式问题，同时继续隔离处理其余有效任务。
- 来源解析新增受限裸域名恢复：`youtube-sumup.com` 和 `月可(onereco.com)` 这类具有明确
  公开域名但缺少 Markdown 链接的历史记录会补全 `https://`、保留归一化 warning 并
  进入正式数据；`.example` 等保留后缀和空链接继续拒绝，避免以项目名猜测入口。
- 修正来源解析质量语义：缺少开发者标题但已由明确 `Unknown developer` 身份完整保留的
  项目改记为 warning，不再污染真正表示记录丢失或上下文无效的 `error_count`；无有效
  URL 等未结构化条目仍保持 error，并新增保留行为和严重级别回归。
- 修复测试策略与路线图仍引用模型门槛调整前 81 份分析、双期覆盖和 16 条信号的陈旧
  进度陈述；长期策略文档改为引用当前状态与已校验 Serving，并新增回归测试，阻止在
  路线图和测试规范中再次复制易漂移的正式样本、窗口覆盖或数据版本数字。
- 校准现有本地自动任务 `cid-insights`，不创建重复任务：触发时间从午夜收敛为每天
  01:00（Asia/Shanghai），固定使用 `gpt-5.6-sol` 与 `high` 推理强度，并将 Prompt
  对齐为每日新增优先、统一 5 个研究额度和剩余容量自动回填；版本化日程配置新增外部
  任务契约与模型策略漂移测试。
- 统一变化检测、Analysis Job、历史回填、链接健康与 Serving 对“项目代表记录”的选择
  规则，避免多板面项目使用不同输入研究后立即被发布层判为过期；最新正式分析选择抽成
  单一目录模块，模型门槛与版本优先级不再由多个调用方重复实现。
- `inspect-coverage` 升级为与正式 Serving 相同的资格口径：除 Agent / 模型门槛外同时
  校验最新分析的输入指纹，单独报告来源合格数、过期正式分析数和模型不合格数；过期分析
  会重新进入有界回填，不再被误算为已经覆盖。
- 收敛日常生产为“每日新增优先、同一循环最多研究 5 个、剩余额度持续回填历史”的单一
  节奏；`inspect-runs` 现在分别选择日常来源运行与人工复核 / 回填维护运行，维护积压不
  阻塞上游同步，人工复核优先于普通回填。
- 新增模型策略感知的 `inspect-coverage`：只把符合当前 Agent / LLM 最低门槛的正式资产
  计入覆盖，已完成运行中的旧 Job 不再永久占用队列，失效模型资产会重新进入待研究集合。
- 将仓库主页收敛为产品定位、用户价值、当前确定性数据摘要、真实网页预览和阅读入口；
  工程实现与 Owner 操作细节保留在 `docs`。
- 将项目 Insight 的模型来源升级为正式发布门槛：质量策略 1.2 只接受 Codex /
  ChatGPT 使用 GPT-5.6 或后续模型生成的结果；DeepSeek、GPT-5、未知模型或缺失
  Agent Run 证明的结论全部作废。42 份 GPT-5 资产和 5 份 UTC 元数据不可信资产已
  移入只读隔离区，后续通过每批最多 5 个项目的增量回填重新研究。
- 项目索引、发现卡片和详情页公开执行 Agent、LLM 模型、Prompt、Schema、Taxonomy
  与完成时间；Agent Run 新增非空模型版本契约和最低模型回归测试，用户可直接判断
  每项 Insight 的模型来源。
- 增加 Owner 指定项目的 `prepare-review` 定向增量复核入口；增加 Agent 完成时间不得
  位于未来的质量门槛，并为 Windows 开发服务器占用发布目录时提供校验后复制回退，
  `current.json` 继续作为原子公开边界。
- 重构 Trends 的 16 条语义变化候选：按交付方式、产品形态、AI 角色和主领域分组，
  使用可访问的两期占比点线比较代替重复长卡片，同时显示分子、分母、百分点变化和
  近期代表项目下钻；共同解释边界只呈现一次，代表项目索引失败时仍保留核心趋势数字。
  Playwright 新增从趋势信号进入真实项目详情的回归，并在桌面、移动端和 axe 检查中通过。
- 完成第十三批有名、Photo Animate AI、fluxchat、Wan AI、thesis_paper、Qwen Image、
  表极客手表应用商店、yizhan.club 与 Seedance 2.0 的 Evidence 1.1 有界研究、三项
  人工边界复核和确定性发布；正式样本达到 81 个项目、385 条有证据声明和 279 条
  Evidence，40 个资产具备可复现来源快照。对照窗口达到 24/235（10.2%），与近期
  57/489（11.7%）共同通过最低覆盖门槛，首次生成 16 条变化候选；每条候选现在直接
  披露两期实际覆盖率和样本选择限制，公开版本更新为 `data-2564b11d9301f3386274`。
- 清理前端公开目录中 5 份已不再被 `current.json` 引用的旧生成数据包；历史版本仍可
  通过 Git 恢复，仓库只保留当前可部署浏览器数据，避免每轮发布线性膨胀。
- 完成第十二批 LeafResume、Parseword、Octopus、SVGView 与 xinsight智创汇的
  Evidence 1.1 有界研究和确定性发布；正式样本达到 72 个项目、340 条有证据声明和
  239 条 Evidence，31 个资产具备可复现来源快照。对照窗口达到 15/235（6.4%），
  仍未达到 10% 趋势门槛，公开版本更新为 `data-5e516b2bd77fa1441ddf`。
- 修复历史回填按代表记录日期而趋势按项目首次收录日期统计的口径错位，并以第十一批
  trans、Gliss、热点智读、Create a Caricature of Me 与 nano banana2 验证；对照窗口
  从 5/235 提升到 10/235，且低覆盖时继续保持 0 条趋势候选。
- 增加历史回填收录日期窗口与 `stable_sample` 选择策略，稳定排序并优先覆盖不同
  开发者；相同 run ID 若复用不同窗口或策略会被拒绝。
- 趋势候选新增双期分析覆盖率门槛，并将每期已分析数、总项目数、覆盖率和可比较状态
  写入 serving、DuckDB / Parquet 与前端趋势页；门槛建立时近期为 57/489（11.7%），
  对照期为 5/235（2.1%），因此不发布伪趋势。
- 完成第十批回声笔AI、Stock Scope、Movart.ai、banana-PPT 与 seedance2 的
  Evidence 1.1 有界研究、四项人工边界复核和幂等发布；正式样本达到 62 个项目、
  296 条声明和 204 条 Evidence，公开版本更新为 `data-ea32f8792f3830eefcf6`。
- 完成第九批 EloLin Domains、PlotCraft、Pulse、Onrix AI 与 FocusLens 的 Evidence
  1.1 有界研究、确定性审核和幂等发布；正式样本达到 57 个项目、273 条声明和
  189 条 Evidence，公开版本更新为 `data-0de183ce8a4020003cad`，开发者 × 构建软件
  首次达到 n=5 的图谱发布门槛。
- 建立 Analytical Snapshot 1.0：每个 serving 数据版本生成 15 张 Canonical /
  Enriched / Metrics Parquet、可直接查询的 DuckDB catalog、逐文件 SHA-256 和原子
  current 指针；10 项 SQL 对账失败会阻断浏览器发布与来源基线推进。真实
  `data-21816ab36c4cc96da187` 快照共 12,128 行并通过重复构建验证。
- 完成诗经阅读、Voor AI、TomlJump、diffMaster 与 CodeScope 的 Evidence 1.1
  有界研究和 taxonomy 人工治理复核，使正式分析达到 52 个、248 条有证据声明和
  169 条 Evidence；当前 11 个 Evidence 1.1 资产均保存可复现的来源快照，公开版本
  更新为 `data-21816ab36c4cc96da187`。
- 完成 supergeo.info、8码快传、Semaphore、AI杂志生成器与 Palworld Breeding
  Calculator 的 Evidence 1.1 有界研究回填，使正式分析达到 47 个、219 条有证据声明
  和 137 条 Evidence；当前 6 个 Evidence 1.1 资产均保存可复现的来源快照。
- 将 Playwright 中随发布数据增长而变化的矩阵、分析健康与链接健康断言改为从当前
  不可变发布数据读取预期值，保留契约验证并避免合法日常更新造成快照式误报。
- 第九次有界链接检查累计覆盖 900 / 2,714 个项目，其中 709 个可达、191 个单次失败、
  0 个确认失效。
- 将 Analysis Job 升级为 1.1：新任务强制 Evidence 1.1 和有界研究来源快照，保留
  Job/Evidence 1.0 历史兼容读取。
- 增加研究来源快照清单、路径边界、单文件/总大小、SHA-256、UTF-8、URL、引用、
  Evidence 摘录复现和 Agent Run 时间范围校验，并把快照纳入 Bundle 指纹与晋级复制。
- 使用 AI故事书生成器完成首个来源快照真实闭环，使正式分析达到 42 个、192 条有证据
  声明和 114 条 Evidence；更新确定性指标、图谱和浏览器回归。
- 区分 review/rejected 后的人工复核与已批准资产元数据校正，避免后者污染人工复核率；
  Serving 生成器升级至 2.4。
- 将 V1.1 数据聚合、Agent 分析与结果呈现设计设为实施基线。
- 建立 `apps/pipeline`，包含 Analysis Job、Project Analysis 2.0、Evidence、Agent Run 和 Bundle 校验。
- 建立每日运行状态机、幂等运行目录、版本化来源、taxonomy、质量、Prompt 与日程配置。
- 增加确定性 `inspect-runs` 运行巡检，对账真实任务目录、识别恢复动作、区分日常运行与
  历史回填，并阻止多条未完成日常运行被自动掩盖。
- 在真实固定来源 revision 上验证零变化运行的巡检、处理、发布和幂等重试；公开 serving
  版本与 47 个文件的 SHA-256、字节数保持一致。
- 建立 Codex / ChatGPT Scheduled task 持久提示词和每日运行手册。
- 建立 `packages/contracts/schema` 作为生成的公共 JSON Schema。
- 建立合成分析夹具、Pytest 和 GitHub Actions 质量门槛。
- 实现固定 Git revision 的四板面来源快照、文件 SHA-256 校验和和路径边界检查。
- 实现上游 Markdown 记录解析、URL 规范化、稳定身份与显式解析质量问题。
- 实现新增、描述、状态、链接、移动、移除和纯格式变化检测。
- 实现增量 Analysis Job 生成；相同来源 revision 再运行不产生重复研究任务。
- 使用真实上游 revision `19d37429` 验证 2,758 条项目项中的 2,755 条结构化保留。
- 建立 Agent 输出的证据来源、taxonomy、置信度和版本一致性自动审查。
- 建立 approved、review required、rejected 与 pending 四路任务分流和失败隔离。
- 以 OpenTypeless 完成首个真实、固定来源与仓库 commit 的项目分析闭环。
- 实现基础 canonical 聚合、确定性盘点指标、不可变 serving bundle 与文件校验和。
- 实现受样本门槛约束的交叉矩阵、关联规则、可解释相似项目和时间窗口洞察候选。
- 以 Analysis Job 输入指纹识别过期分析，并将过期结果从聚合指标中排除。
- 扩展受控 Job To Be Done、能力与技术词表并加入自动质量审查。
- 实现已审核分析晋级、最小浏览器数据发布、原子 current 指针和来源基线推进。
- 增加发布中断后的幂等恢复验证。
- 增加安全的增量基线初始化，避免首次定时运行误建数千个历史任务。
- 增加最近优先、有界且幂等的历史分析回填队列。
- 增加人工复核留痕与 review queue 恢复命令，并验证部分运行的累计计数。
- 创建每天 01:00 运行的本地 Codex 生产自动任务。
- 研究并发布 Waggle、PilotDeck、CrewBee、intro3d 与氛寸 5 个真实项目分析，
  完成 review queue、人工 taxonomy 决策、重新校验和原子发布闭环。
- 增加受质量策略约束的近期审核项目观察契约，确定性计算报告样本、声明证据覆盖率、
  领域和 AI 角色构成，并纳入不可变 serving 发布。
- 完成第二批 5 个真实项目的有界回填与发布，使正式样本达到 11 个项目、45 条
  有证据声明。
- 增加 Agent Run 时间顺序和分析时间区间契约；修正一项误把本地时间标为 UTC 的
  历史元数据，并在研究 Prompt 中明确 UTC 规则。
- 增加确定性 Agent 分析生产健康契约与 serving 数据，公开模型、Prompt、记录耗时、
  来源数、证据量和声明证据覆盖率，并明确生产健康数据的统计边界。
- 增加兼容的 Agent Run token / 费用遥测契约与覆盖率；仅接受宿主报告值或有依据的
  估算，宿主未提供时保持 unavailable，不按模型名称猜测价格。
- 允许 `resume-review` 对人工修正后的 rejected job 留痕并重新进入确定性校验。
- 完成第三批 5 个真实项目的研究、证据返修、人工冲突复核和发布，使正式样本达到
  16 个项目、68 条有证据声明和 52 条证据记录。
- 增加有界、缓存和并发受限的链接健康检查，包含 URL/DNS SSRF 防护、国际化 URL
  编码、重试、重定向限制、连续失败确认、单次确认限流和恢复事件。
- 将链接健康快照接入每日变化、Analysis Job、发布基线、serving 数据版本和
  Methodology 数据健康视图；历史回填发布会复用与来源 revision 匹配的健康基线。
- 完成第四批 5 个真实项目的研究与发布，使正式样本达到 21 个项目、88 条有证据
  声明和 61 条证据记录。
- 完成第五批 5 个真实项目的研究、确定性校验和发布，使正式样本达到 26 个项目、
  112 条有证据声明和 74 条证据记录。
- 完成第六批 Adeve、ky3 Launcher、PDF2MD、mcpp 与 Paste It 的真实项目研究、
  Taxonomy 人工决策、契约返修和原子发布，使正式样本达到 31 个项目、138 条有证据
  声明和 87 条证据记录。
- 完成第七批 AI菜谱生成器、whisper-input、听歌Next、AI-Novel-Writer 与 Doc2Md
  的真实项目研究；人工确认上游简介与当前官网冲突后重新校验并原子发布，使正式
  样本达到 36 个项目、166 条有证据声明和 97 条证据记录。
- 完成第八批 agent-xiaohongshu-workbench、shex、Invoice-Downloader、Fin-Agent 与
  moyu-fish 的真实项目研究；Fin-Agent 连续经过金融内容边界和 taxonomy 治理复核后
  发布，使正式样本达到 41 个项目、186 条有证据声明和 109 条证据记录。
- 将人工复核结果升级为正式分析资产：持久化首次分流原因、复核前后 Bundle 指纹和
  修正状态；多轮复核保留最初审计起点，并在 Methodology 公开可追溯人工复核率与
  可比较复核修正率，不猜测契约上线前未留痕的历史复核。
- 增加独立于 Agent 自报结果的项目内容一致性门槛：程序校验 Markdown 固定章节、
  项目标题、Markdown/JSON 一句话一致性，并从声明与 Evidence 重新计算证据覆盖率；
  同一门槛同时用于 Agent 的 `validate-bundle` 自检和正式 review 分流。
- 将 41 个已研究并通过质量审查的正式分析资产纳入长期内容质量回归集，防止 Prompt、Schema
  或质量规则变更静默破坏既有内容。
- 完成第二次独立真实日常运行：同一上游 revision 产生 0 个内容变化和 0 个重复
  Agent 任务，链接健康增量覆盖由 100 个扩展到 200 个项目，并完成原子发布。
- 区分链接健康累计确认失效数与本次新增确认数，修正数据健康页“已确认失效链接”
  语义，并加入跨三次运行的连续失败/累计确认回归。
- 将 serving 生成器版本明确纳入数据版本指纹并升级至 1.9；新增回归证明相同数据在
  生成语义升级后产生新版本，避免错误复用旧发布。
- 增加版本化项目身份决策与审计契约；`merge`、`keep_separate` 和 `reverted`
  分别支持显式别名、误报关闭和可撤销历史，不改写原始来源记录。
- 在 2,755 条真实记录上复核 5 组身份候选：合并 3 组官网、商店或迁移域名入口，
  保留 2 组共享仓库但语义独立的项目，正式项目身份由 2,717 修正为 2,714。
- 将身份审计接入每日准备、变更检测、运行摘要、Serving 版本指纹和数据健康指标；
  同一来源 revision 迁移后仍保持 0 个内容变化和 0 个重复 Agent 任务。
- 将当前身份审计作为可复用发布基线；历史回填仅复用与来源和正式身份集合兼容的
  报告，避免回填发布使身份质量指标暂时消失。
- 强化链接健康快照兼容性：除来源 revision 外校验正式项目集合、主 URL 和统计
  分母；第三次真实运行把覆盖扩展至 300 / 2,714，未产生误报变化。
- 为身份审计和链接健康快照增加正式项目身份指纹，完整覆盖项目 ID 与全部规范 URL；
  同数量但身份集合不同的快照也会拒绝复用。第四次真实运行完成旧快照迁移，将链接
  检查覆盖扩展至 400 / 2,714，仍保持 0 个内容变化和 0 个重复 Agent 任务。
- 完成第五次真实日常运行：同一来源 revision 继续保持 0 个内容变化与 0 个重复 Agent
  任务，链接检查累计覆盖扩展到 500 / 2,714，其中 386 个可达、114 个等待后续确认。
- 完成第六次真实日常运行：同一来源 revision 继续保持 0 个内容变化与 0 个重复 Agent
  任务，链接检查累计覆盖扩展到 600 / 2,714，其中 463 个可达、137 个等待后续确认。
- 完成第七次真实日常运行：同一来源 revision 继续保持 0 个内容变化与 0 个重复 Agent
  任务，链接检查累计覆盖扩展到 700 / 2,714，其中 540 个可达、160 个等待后续确认。
- 完成第八次真实日常运行：同一来源 revision 继续保持 0 个内容变化与 0 个重复 Agent
  任务，链接检查累计覆盖扩展到 800 / 2,714，其中 628 个可达、172 个等待后续确认；
  发布后重新构建前端，验证 serving 快照与部署产物一致。

### Web

- 建立 Vue 3 + TypeScript + Vite + Apache ECharts 新应用。
- 实现 Overview、Discover、Projects、Project、Trends、Landscape、Reports 与 Methodology 视觉框架。
- 建立现代编辑型数据产品令牌、SVG 图表、ARIA 基础、响应式与状态语义。
- 接入身份复核后的 2,714 个真实上游项目、确定性概览指标和 41 个审核分析。
- 实现项目搜索、多维组合筛选、分析新鲜度状态、分页和可复制 URL 查询状态。
- 接入趋势候选、用户 × 任务矩阵和项目详情的相似项目下钻；低样本结果明确抑制。
- 增加 Playwright 桌面与移动端关键路径、完整 axe、静态载荷预算和页面溢出回归。
- 加深次级文字颜色以满足浅色与弱化表面的 WCAG AA 对比度。
- 将 Reports 占位页替换为真实审核样本观察，提供证据账本、构成条形图、项目分析
  下钻和明确阅读边界。
- 在 Methodology 页面增加 Agent 分析生产健康视图，并将该页面纳入桌面、移动端、
  axe 可访问性和无溢出回归。
- 在 Methodology 页面增加逐运行用量状态与遥测覆盖率，并为六项健康指标调整桌面布局。
- 在 Methodology 页面增加来源解析与链接健康指标、边界说明和近期确认事件。
- 将链接健康覆盖更新为 200/2,717，并把累计确认指标准确标为“已确认失效链接”。
- 将 Methodology 数据健康扩展为来源、身份与链接三类口径，公开 100% 身份候选
  复核覆盖、0 个待复核候选、24 个来源身份冲突和 400 / 2,714 链接覆盖。
- 将 Methodology 更新为 36 个正式分析、97 条证据记录和 600 / 2,714 链接覆盖，并
  保持所有页面数字来自同一不可变 serving 版本。
- 将 Methodology 更新为 41 个正式分析、109 条证据记录、700 / 2,714 链接覆盖，
  并展示人工复核状态、人工复核率和复核修正率。
- 用户 × 任务图谱首次发布 2 个达到 n≥5 的可解释单元格，其余 44 个低样本单元格
  继续按确定性门槛抑制。
- 修正首页仍宣称聚合洞察未发布的过时状态，直接呈现首批用户任务聚集与近期项目
  观察，并连接图谱、报告和对应项目筛选。
- 为所有现有图表增加不依赖 Hover 的数据表和 CSV 下载，为项目浏览增加完整筛选
  结果导出；CSV 序列化同时防止公开来源文本触发电子表格公式。
- 修正来源板面构成的样本单位：明确 2,714 个项目可形成 2,718 个项目—板面归属，
  不再把多值构成的分母误写成互斥去重项目数。
- 将 Projects 扩展为可复制的分析型浏览入口：增加按收录日期和中文名称的四种稳定
  排序，以及项目状态、来源板面、交付方式、核心能力和明确技术五类高级筛选；CSV
  严格沿用当前排序结果。
- 将项目筛选与排序规则提取为领域模块并覆盖空日期、多条件和稳定 tie-breaker；修复
  缺失的 `sr-only` 样式，避免无障碍标签泄露为可见文字，并压缩移动端筛选滚动距离。
- 将 Agent 产出的描述性使用场景纳入项目 Serving 索引、全文搜索、命中上下文与
  CSV 导出；当前 134 条场景中有 133 个唯一值，因此在建立受控场景 taxonomy 前
  明确不提供伪精确的下拉筛选或聚合。

### Architecture

- 将离线 Python 生产系统从 `apps/pipeline` 移至一级 `pipeline`，把应用层收敛为
  `apps/web`；将可执行 Prompt 统一迁移到一级 `prompts`，将 Owner 操作入口统一迁移到
  一级 `scripts`，并把每日运行手册归入 `docs/operations`。删除职责混杂的
  `automation` 和 `config/prompts` 结构，明确文档、执行指令、控制面、流水线、数据和
  Web 产品六个边界。
- 正式以“Agent 负责理解，程序负责计算”替代 DeepSeek 逐项目批量标签。
- 从当前工作树移除旧 Python / DeepSeek / CSV / Chart.js / Express 原型，历史仍可通过 Git 追溯。
- 用 Vue 3、Vite 与 ECharts 替代文档阶段暂定的 Next.js 与 Observable Plot。
- 保持静态优先、DuckDB + Parquet、Pydantic 与版本化 serving bundle 方向。
- 将契约模型与契约文件操作收敛到 `cid_insights.contracts`，移除含糊且无独立实现的 `services` 层。
- 明确前端图表注册、serving 适配、分析状态和展示类型的模块名称与归属。

### Maintenance

- 修正过宽的 `lib/` 忽略规则，确保前端必要源码进入版本控制。
- 删除重复字体、占位编辑器规则以及旧原型操作说明。
- 删除已被最终发布替代的旧前端 serving 版本；运行目录、构建输出、依赖目录、测试
  报告和 Python 工具缓存保持为可再生的非版本化产物。
- 清理可重建的依赖目录、构建输出和 Python/测试缓存。
- 删除已被当前指针替代的旧浏览器 serving 数据版本，只保留当前可发布版本。

### Documentation

- 新增 V1.1 数据聚合、分析与结果呈现设计。
- 新增前端视觉框架、ADR-0005 和 ADR-0006。
- 对齐系统架构、技术栈、数据模型、内容运营、路线图、当前状态与文档导航。

### Not included

- 尚未实现大规模历史项目研究或生产托管。
- 尚未形成稳定的周报、月报与专题生产节奏，也未实现图形化人工复核界面。
