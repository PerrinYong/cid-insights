# CID Insights Agent 指南

> 适用于整个仓库。子目录如有更具体的 `AGENTS.md`，以更具体的约定为准。

## 1. 工程目标与边界

CID Insights 是私有生产仓库。数据链路为：

```text
上游原始记录 → Python 清洗与规范化 → 单项目 LLM Insight
→ Python / DuckDB 确定性统计与图表数据 → 宏观 LLM Insight
→ 确定性报告校验 → FastAPI 提交 → MySQL → Vue Web
```

- `pipeline/`：解析、校验、去重、统计、编译与运行状态；LLM 不在这里计算指标。
- `prompts/`：Agent 可执行、需要版本化的系统实现资产，不属于文档。
- `scripts/`：Owner、Agent 和运维使用的唯一控制面；业务规则仍在 `pipeline/`。
- `apps/api/`：FastAPI 提交和查询边界；只有 API 与 Migration 持有 MySQL 权限。
- `apps/web/`：Vue 3 前端；消费 API，开发和灾难降级时可消费本地 Serving 数据。
- `data/`：当前原始数据、活动运行、当前正式 Insight、当前分析快照与当前 Serving 资产；不要手工
  伪造状态，也不要把版本标识理解为保留旧正文的要求。
- `packages/contracts/schema/`：跨程序数据契约。
- `config/`：质量、分类、来源和调度策略。
- `.local/`：仅存在于 Owner 工作站的私密部署清单、访问凭据和环境变量；整个目录禁止提交。
- `docs/`：面向人类和 Agent 的定位、架构、开发与运维说明，不作为运行时输入。
- `public/chinese-independent-developer-insights/`：公开成果子模块，不得包含私有实现或完整数据。

部署边界：仅中国大陆阿里云 ECS 以 Docker Compose 隔离运行 FastAPI 与 Nginx/Vue Web，
一次性 Migration 容器访问阿里云 MySQL。所有访客使用同一源站，域名由 CID_DEPLOY_PUBLIC_DOMAIN 指定。
Windows 本机执行项目级、宏观 LLM Insight 及数据编译。Agent 不直连数据库，线上数据只通过
认证 API 提交。

### 两层框架

项目只设置两个顶层业务域：

1. **数据生产与分析（analysis）**：`pipeline/`、分析类 `prompts/`、`config/` 和 `data/`，负责
   来源获取与规范化、多 Agent 滚动并行研究、质量校验、Python / DuckDB 统计、Macro/Trend LLM
   分析和可发布投影编译；完成边界是已验证的 Insight、Analytics、Report 与 Browser Projection。
2. **Web 产品（product）**：`apps/api/`、`apps/web/`、`deploy/` 和 `.local/`，负责认证接收、RDS
   MySQL、FastAPI、Vue Web、current Web Release、应用构建、部署、健康检查、回滚与线上运维。

`packages/contracts/schema/` 与 `scripts/` 只作为两层之间的契约和统一控制入口，不构成第三个
业务层。分析层不得直连生产 MySQL 或承担在线服务；产品层不得扫描 Analysis Run、执行 LLM 或
重新计算指标。数据库实现和 Migration 归属 `apps/api/src/cid_insights_api/database/`；
`cid_insights.storage` 仅保留旧入口兼容，不新增能力。完整决定见 ADR 0013。

### 默认执行模型

LLM Agent 是不确定性与确定性、自然语言与程序之间的粘合剂。凡是可确定、重复、可恢复和可验证
的步骤——包括项目选择、队列、并发、完成即补位、重试、去重、状态、统计计算、引用校验、编译、
上传与部署——默认由程序执行。只有项目研究、证据边界判断、自然语言生成，以及对程序冻结的
宏观/趋势结果进行解释等不可确定语义工作交给 LLM。

所有数据层遵循“一个语义对象，一份当前权威数据”：当前真实上游 Source、每项目当前 Insight、
当前确定性 Analytics、每个报告范围的当前 Macro/Trend Insight，以及当前 Serving / Web 投影。
Schema、Prompt、Taxonomy、模型、策略和生成器版本只用于新鲜度判断；当前对象不是由最新契约生成
时重建并原子替换，成功后回收旧正文、重复快照和完成工作区。活动 Run、待处置 Review 与待语义
审计 Pilot 在终态前保留。任何清理不得丢失唯一 Source、Evidence、当前结论或复算当前结论所需
信息；Run ID、内容哈希和结果 ID 用于执行定位、关系与幂等，不构成长期保存多代正文的理由。

所有控制面任务还必须使用 `data/owner/task-progress.json` 的程序化持久进度注册表。任何 Phase 启动
前先读取同一任务类型与范围的进度标记，成功、失败、中断、停止和恢复时原子更新；长任务的游标
必须绑定来源/范围指纹及已完成对象集合，不能只保存会话内计数。新 Session、新 Run ID 或进程重启
不得让已完成对象重新入队；进度文档只投影该注册表与当前权威资产，不由 Agent 手工推算。
程序管理的外部 Worker 必须登记 PID、所属任务、Run 和可核验命令行；Windows Worker 使用随监督
进程句柄关闭而终止整棵子进程树的 Job Object。任何控制面启动都先清理“Owner PID 已消失且命令行
仍匹配原 Run”的孤儿进程；PID 已被复用或身份无法核验时不得终止，只记录 attention。
程序化单项目 Worker 仅启用项目研究必需的文件/Shell 与 live Web Search 能力；不得为每个槽重复
加载桌面 Apps、插件/MCP、多 Agent、Goals、Hooks、多媒体或工作区依赖宿主。GPT-6.3 Astra 的
工具模式为 `code_mode_only`，必须保留 code-mode host 才能使用文件/Shell；这属于必要执行依赖。
控制面可通过 `CID_INSIGHTS_CODEX_EXECUTABLE` 指定与桌面模型目录兼容的 CLI，避免 PATH 指向旧版。受控
Worker 忽略用户/项目 execpolicy rules，并在 Windows 显式启用 workspace-write 沙箱，默认使用
`unelevated`。若旧实现阻塞，可在验证共享读取、工作区写入和相邻目录拒写后，仅为该任务指定
`CID_INSIGHTS_WINDOWS_SANDBOX=mxc`。始终保持单 Job/Run 隔离，不扩大到其他任务或共享工程写入。
监督器的确定性 Pipeline 子命令复用当前 Python 解释器，不为每次校验和 Finalize 再嵌套 `uv run`。

Main Agent 默认负责写和迭代程序/Prompt、启动程序化 Campaign、监督心跳与检查点、处理异常并
抽读语义结果，不逐项目调度 Worker。大型分析任务应使用程序维护 Worker 池并在任一项目完成后
立即补位；聊天式 `DesktopWorkers` 仅用于小范围任务、恢复或执行面明确要求 Desktop Session 的
情况。程序不得用关键词、相似度或格式门禁冒充自然语言内容质量判断。

### Web 产品 Agent 决策上下文

Web 的目标不是罗列内部字段，而是让读者按“认识产品 → 把握全貌 → 探索项目 → 理解变化 → 阅读
结论 → 回到项目与证据”的顺序使用已经验证的数据成果。公开一级信息架构固定为“总览、项目库、
数据与趋势、分析报告”；总体统计、月度观察、趋势分析、关系图谱和完整研究数据属于“数据与趋势”
的下钻页面。内部质量、版本、完整 Coverage 与方法管理属于 `/admin/`，不得重新混入公开主导航。

生产 Web 只读取 FastAPI 暴露的 current Web Release；本地静态 Serving 只用于开发、测试和灾难
降级。Browser Projection 是公开数据边界：完整 Canonical、Evidence、observations、association
rules、运行记录和私密质量资产不得直接进入浏览器。图表消费程序预计算的 Dataset / Spec，前端
只负责交互与解释，不在浏览器重新定义指标、筛选分母或推导趋势。页面必须同时呈现窗口、分母、
样本量、未知值、证据等级和代表项目等理解结论所需的边界。

Web Agent 在做实现或部署决策前，必须依次读取 `docs/product/positioning.md`、
`docs/engineering/architecture.md`、`docs/planning/current-state.md`、
`docs/operations/执行进度.md` 和 `docs/operations/构建与部署.md`，再通过 `Status`、
`DatabaseStatus`、`EcsStatus` 核对实时事实；`.local/infrastructure.yaml` 只是资源清单，不是实时
运行状态。应用 Release 与数据 Release 独立：仅数据变化走 `Compile → Verify → PublishOnline`；
仅应用变化走 `Verify → EcsDeploy -Target cn → EcsStatus/EcsSmoke -Target cn`；两者共同变化时
先向国内源站发布向后兼容的 Web
数据，再部署应用；仅证书/vhost 变化使用 `EcsTlsConfigure`。不得用重新部署应用代替数据发布，
也不得让旧前端读取已知不兼容的新投影。

多个 Agent/Session 可能共享当前工作树。开始修改前必须执行 `git status --short` 和目标文件 diff，
把已有变更视为用户资产；不要根据目标 Session 的旧消息覆盖当前文件或 current 指针。易变的项目数、
数据版本、Report ID、ECS Release 和验证结果只写入当前状态/进度文档，不固化为本文件的长期规则。

## 2. 操作入口

优先使用控制面，不直接拼接底层 Python 命令。先查询全部步骤或单步契约：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps
.\scripts\cid-insights.ps1 -Phase Steps -Layer analysis
.\scripts\cid-insights.ps1 -Phase Steps -Layer product
.\scripts\cid-insights.ps1 -Phase Steps -Step Analyze
.\scripts\cid-insights.ps1 -Phase Steps -Json
```

可执行步骤由 `scripts/control-steps.json` 定义。Owner 只说“执行 `<步骤>`”时，Agent 必须先
运行 `Steps -Step <步骤>`，确认实际命令、参数和 Prompt，再调用控制面；不要凭记忆拼命令。

跨平台入口：

```powershell
.\scripts\cid-insights.ps1 -Phase <Phase>       # Windows PowerShell
```

```bat
scripts\cid-insights.bat <phase>                 REM Windows CMD
```

```sh
./scripts/cid-insights.sh <phase>                 # macOS / Linux
```

完整阶段：

| Layer | 工作 | 步骤 |
| --- | --- | --- |
| analysis | 检查、复核与存储收敛 | `Preflight`、`Inspect`、`Status`、`Progress`、`Review`、`ResumeReview`、`DataCompact` |
| analysis | 增量来源 | `Prepare` → `Research` → `Finalize` → `Status` |
| analysis | 指定、回填与全量刷新 | `Backfill`、`Analyze*`、`Desktop*`、`InsightRefresh*` |
| analysis | 统计与宏观报告 | `Compile`；`MacroPrepare` → `MacroResearch` → `MacroFinalize` |
| product | 数据库与产品数据发布 | `DatabaseMigrate`、`DatabaseStatus`、`SubmitCurrent`、`PublishOnline` |
| product | 阿里云应用与运维 | `EcsPreflight` → `EcsBuild` → `EcsStage` → `EcsDeploy`；均支持 `-Target cn`，TLS/vhost 用 `EcsTlsConfigure`，检查用 `EcsStatus`、`EcsSmoke` |
| 分层/全链路 | 工程验证与预览 | `AnalysisVerify`、`ProductVerify`、`Verify`、`Preview` |

`Research`、`Analyze` 和 `MacroResearch` 带 `-ExecuteAgent` 时由脚本调用 Codex CLI；省略时
生成供当前 Agent 或 ChatGPT Desktop 执行的 Prompt。详细参数见
`docs/operations/日常操作.md`。

Owner 用自然语言要求“执行某步骤”时，Agent 的入口流程固定为：读取本文件 → 运行
`Steps -Step <步骤>` → 调用控制面 → 如有运行级 `agent-request.md` 则完整执行它 → 报告结果。
入口 Prompt 只负责说明任务和参数；分析规则以 `prompts/`、Job 和 Schema 为准。

Owner 询问“当前需要做什么维护”“最近有哪些任务”或同义问题时，不视为执行授权。Agent 必须
完整执行 `prompts/maintenance-assessment.md`：检查本地覆盖、活动与异常、上游 revision、周期
报告和必要的线上状态，按优先级给出任务与可直接确认的执行 Prompt，然后停止等待 Owner。
不得在评估阶段运行 `Prepare`、创建 Job、执行 LLM、Compile、上传、发布或部署。

Owner 明确要求“执行统一维护”或在评估后确认“按刚才建议执行”时，完整执行
`prompts/maintenance-cycle.md`。Owner 无需提供周期、截止日期、Run ID 或线上模式：Agent 以
`Asia/Shanghai` 当前时间为截止点，根据当前进度自动确定任务并生成 ID。必须先同步
`config/sources/sources.json` 指定的真实项目资料源，再判断队列、统计和报告是否完成；公共成果
Submodule 不是资料源。统一维护默认授权通过已配置的认证 API 增量更新 RDS 和必要的 Web Release，
但不授权部署 ECS、修改服务实现或基础设施。

进度文档只在一轮项目处理完成、数据库持久化检查点、异常暂停或 Owner 明确要求时更新；不要在
每个项目、每次 `Finalize` 或只读检查后重复更新。到达上述边界时执行：

```powershell
.\scripts\cid-insights.ps1 -Phase Progress -CompletedStep <步骤> -RunId <run-id> `
  -Outcome <success|partial|blocked|failed> -ProgressNote <简短结果>
```

`Progress` 会直接更新 `docs/operations/执行进度.md`，无需 Agent 再读取快照或改写文档。它使用
固定模板和最多 10 条事件，Token 与文档大小不会随历史增长。即使原步骤失败，也应在不破坏
现场的前提下记录失败；`Progress` 不自动执行后续步骤。

### 生产链路的噪音预算

核心回填链路只执行 `DesktopWorkers/Analyze → Research → Finalize → Status`，以及达到持久化
检查点时执行 `SubmitCurrent → DatabaseStatus`。`Finalize` 只校验和晋级；`Status` 直接读取来源、
正式资产和运行账本。不得在每个项目或每一轮后自动执行 `Compile`、重建 Web、渲染 README、
重拍产品截图或切换 Web Release。

`Compile` 只在周/月统计、宏观 Insight、显式预览或发布需要新数据版本时执行；`PublishOnline`
只在已编译数据需要上线时执行。Web 构建、E2E 和截图仅在 Web/Server 实现变化、发布验收或明确
视觉回归任务中执行。排障、Prompt/Schema/校验器迭代和相关测试必须保留，因为它们直接影响
Insight 的质量、完整性或吞吐量。

执行中发现流程、方案、框架、程序、文档或 Prompt 妨碍 Insight 的质量、速度或成本效率时，
Agent 应在现有权限内完成最小可验证迭代并同步相关契约与测试，不把可自主解决的问题留给
Owner。删除或跳过重复步骤前必须确认它对研究质量、证据完整性、去重、恢复、审计和持久化
均无正向收益；不得用“提效”绕过质量门禁。

`SubmitCurrent` 使用被 Git 忽略的 `.local/submission-ledger.json` 记录指定 API 已确认的内容
指纹，只上传新增或变化资产；账本缺失、损坏或 API 目标变化时安全重传，服务端幂等键仍是最终
一致性门禁。不要为了“刷新”而删除账本。

自动日常循环当前暂停。除非 Owner 明确恢复，不创建或启用定时任务。

部署操作只从被忽略的区域 `.local/production.<target>.env` 读取地址、SSH Key 和环境变量，CN
兼容 `.local/production.env`；部署包不得包含
`.local/`、`data/`、构建产物或公开子模块。RDS 连接信息不完整时，`EcsDeploy` 必须失败，
不得以空 DSN 启动服务。生产仅允许 `-Target cn`，含数据上传、迁移、应用构建和运维。以固定源站 IP 与真实 Host/SNI 验收。

## 3. LLM Insight 的硬约束

1. 正式入口必须先由程序创建 Job；不得绕过队列直接写 `data/analysis-artifacts/`。
   Job 提供 `required_analysis_id` 时，Worker 的完整 Bundle 必须逐字使用该 ID；不得按日期自行
   生成或复用 prior ID，以免并行/同日重跑破坏不可变版本关系。
2. 程序按项目、来源指纹、正式资产和活动 Job 判断当前待分析队列；执行前仍须调用 Attempt
   检查。已有合格正式结果且来源未实质变化的项目不得通过普通入口重复分析。Owner 明确授权的
   全量内容质量升级只通过 `InsightRefresh` 创建 `content_quality_refresh` Job，并按当前 Prompt
   版本去重。Job 如提供 prior analysis，Agent 只把它作为只读研究上下文，并产出符合当前完整
   契约的新结果。
3. Agent 只写 Job 指定的 `output/`；`Finalize` 负责校验和晋级。
   Worker 必须执行带 `--job` 的 `validate-bundle`；该前置门禁同时校验受控 Taxonomy，失败时在
   同一 Attempt 内修正，不能把确定性错误推迟给协调器。
4. 单项目 Insight 使用 `gpt-6.3-astra`、`medium`、Standard（非 Fast）；周报、月报、
   趋势及其他宏观 Insight 使用 `gpt-6.3-astra`、`medium`、Standard。实际 Agent、精确模型、
   推理强度、服务档位、执行界面、Prompt 版本、时间与结果路径必须写入运行记录。
5. DeepSeek 和不满足当前模型门槛的旧结论不计为正式覆盖。新 Job 的执行模型与既有结果的
   合格门槛分开管理；切换至 GPT-6.3 Astra 不会使来源未变化且仍合格的 GPT-5.6 结果重新入队。
6. 事实、代码事实、推断和编辑判断必须分离；关键 Claim 必须绑定公开 Evidence。
7. 单项目 Agent 必须形成业务与技术双视角：业务侧研究现实领域与问题、场景、需求来源、人类需要、
   产品机制和商业模式；技术侧研究技术栈事实/推断、技术问题、技术范畴、技术层级和实现方式。
   宏观 Agent 只读取 `MacroPrepare` 生成的有界 `research-pack.json`，解释 Research Analytics
   2.0 的冻结统计，不重新计算或修改数字；Claim 使用类型化引用，最终数字与 Markdown 由程序解析、
   校验和编译。
8. Agent 不修改 Taxonomy、不上传线上、不操作数据库、不部署，也不自行 commit / push。
9. 遇到 `review`、`repair`、活动任务、模型不符或校验失败时停止并报告，不绕过门禁。
10. Worker 应在 Prompt、Schema、Evidence 与既有授权范围内自主判断；公开信息缺失时保留
    `unknown`，不要把可处理的不确定性升级为人类阻塞。
11. Worker 确实无法决定时只向主协调 Agent 提交证据、选项和风险。主 Agent 负责作出低风险、
    可逆且不越权的决定，并通过既有 Review Resolution 或运行记录留痕；只有不可逆操作、权限
    扩张、敏感风险或产品方向变更才请求 Owner。
12. 执行中发现程序、脚本、文档或 Prompt 缺陷时，由主 Agent 做最小修复并运行相关验证；
    获得 Owner 提交授权时及时 commit / push。Worker 不修改共享工程或执行 Git 操作。
13. 项目简介、摘要、项目结论、宏观结论和趋势结论必须保留可识别的真实信息。项目级文本至少
    说明具体用户任务或场景、具体产品能力或工作流、具体问题或结果；不得使用“需要完成相关任务的
    用户”“公开描述的产品能力”“降低对应场景中的操作阻碍”等可套用于无关项目的占位表达。
    宏观与趋势结论必须指出具体维度或群体、实际观察或变化、适用窗口及证据含义，不能只写“呈现
    变化”“值得关注”或“反映某种趋势”。若一句话在删除项目名、指标 ID 和数字后仍可原样用于多个
    无关对象，则视为低信息量失败。公开资料不足时保留精确的 `unknown` 边界，不得用通用话术填充；
    已知的上游简介信息不得在提炼中丢失。
14. `editorial.one_sentence` 不得在项目间机械复用“面向—通过—帮助”等固定句法。句子应由当前
    项目最具辨识度的能力、场景、任务、输入输出、痛点或产品形态自然展开；不能靠模板轮换、
    同义词替换或随机改写制造表面多样性，也不能为了变化牺牲准确性和证据边界。信息密度、句式
    自然度与语言审美由版本化 Prompt 和 Agent 语义自检约束；程序只校验输出格式、引用和关系，
    不得声称已经判断自然语言内容质量。
15. `one_sentence` 不把“面向”当作默认起句或用户框架；仅移动该词或替换连接词不算句式改进。
    同样不得让语料库收敛为“项目名 + 把/将能力 + 供/让用户”等新的统一骨架。内容质量刷新 Prompt
    按稳定项目标识分配不同编辑角度，以便独立 Worker 在看不到全体语料时仍能打散结构；角度只
    约束信息切入点，不是可填槽模板，Main Session 必须在 Pilot 和检查点审阅实际语料库分布。
    所有用户可读自由文本和数组元素必须是自然、可独立理解的项目特定表达。Taxonomy ID、
    snake_case 枚举、字段名和内部状态只能出现在受控字段，不得作为用户、任务、能力、工作流、
    Claim 或 Brief 的文字内容；也不得只将其直译成同样空泛的上位类别。
16. 内容质量刷新不得删除或泛化 prior 中仍准确且受 Evidence 支持的具体概念、机制、边界和 Claim
    类型。确需移除时必须记录证据冲突、来源变化或 prior 错误；改写不是降低语义覆盖的授权。
17. 重复执行内容质量刷新时，Job 必须绑定当前合格、来源对齐的正式 Analysis。失败、被取代或尚未
    通过 Pilot 语义审计的候选不得成为下一轮语义基线；已通过门禁并成为 current 的刷新结果可以
    作为下一次刷新 prior。每次改写仍必须保留 prior 中受 Evidence 支持的具体信息。
18. 用户可见主叙述默认使用自然中文；项目名、品牌、API、框架、协议和必要来源原文可保留原语言，
    但不得输出整句英文 `one_sentence`、英文摘要或英文分析结论。程序可以将自由文本中的精确
    snake_case Taxonomy ID 作为格式违规阻断，但不得用关键词、相似度或字面包含关系冒充语义判断。

## 4. ChatGPT Desktop Session 入口

Desktop 与 Codex CLI 复用同一 Prompt、Job、Schema、去重和 Finalize 规则。先由控制面生成
请求文件，再让 Desktop 完整执行该文件；不要把它改写成临时自由提示词。

Main Session 的启动消息只说明本次任务和参数，完整协调规则由工程 Prompt 提供：

| 任务 | Main Session Prompt |
| --- | --- |
| 聊天式维护评估 | `prompts/maintenance-assessment.md` |
| 统一维护 | `prompts/maintenance-cycle.md` |
| 长期项目 Insight Goal | `prompts/project-insight-goal.md` |
| 全量项目内容质量刷新 | `prompts/project-insight-content-refresh-goal.md` |
| 总体、周/月/季和专题宏观 Insight | `prompts/macro-insight-goal.md` |
| 趋势 Insight | `prompts/trend-insight-goal.md` |
| 数据提交与 Web 数据发布 | `prompts/online-publication.md` |
| API / Web 服务部署 | `prompts/web-deployment.md` |

启动话术见 `docs/operations/日常操作.md`。生产 Prompt 只描述当前契约；历史迁移原因放在 ADR 或
版本历史中，不进入日常启动 Prompt。

批量分析默认由程序维护 Worker、完成即补位。当前全量内容刷新使用下述 `InsightRefresh`；普通
小范围任务、恢复既有 Desktop Run 或明确要求交互执行面时，才使用兼容入口：

```powershell
.\scripts\cid-insights.ps1 -Phase DesktopWorkers -RunId <campaign-id> `
  -WorkerCount <并发数> -Limit <总项目数>
```

该步骤启动固定 Worker 池的滚动 Campaign，并生成 `data/owner/desktop-workers-manifest.json` 和
`data/owner/desktop-workers-request.md`。当前协调 Session 完整执行请求文件，通过 Desktop
内置任务接口优先复用 `data/owner/desktop-worker-pool.json` 已登记的稳定 Worker；仅在登记缺失
或确认 Session 不可恢复时补建并用 `DesktopWorkerPool` 登记。不得每轮无条件新建 Session，
在这一兼容入口内不得用 CLI 进程冒充 Desktop Session。Worker 只写自己的 Job output。任一
Worker 完成后，主 Session 立即
调用 `DesktopWorkerAdvance -RunId <campaign-id> -WorkerId <worker-id>` 完成 Finalize 与原子
补位，并把新项目发回同一 Session；不等待其他 Worker。`DesktopWorkerNext` 只用于当前 Run 已
单独 Finalize 后的恢复。单个异常只暂停对应 Worker，其余继续。并发
上限为 20；尽力检索后仍无法确认的信息保持 unknown 或不写入，信息缺失本身不是复核理由。

上述规则仅适用于显式选择 `DesktopWorkers` 的交互式回填，不是大型任务默认模式。新增大型分析
类型应复用或扩展程序化监督器，让程序承担领取、进程管理、Finalize、补位与恢复，而不是把逐项
协调重新交给 Main Session。

全量自然语言质量升级使用：

```powershell
.\scripts\cid-insights.ps1 -Phase InsightRefresh -RunId <campaign-id> `
  -WorkerCount <10|15|20> [-Limit <总项目数>]
```

Main Session 必须完整执行 `prompts/project-insight-content-refresh-goal.md`；逐项目 Worker 必须额外
执行 `prompts/project-insight-content-refresh-worker.md`。该模式复用当前正式 Analysis 与 Evidence，
但输出完整的新版本；Campaign 启动时一次冻结稳定 baseline 映射，补位只检查当前项目目录。专用
后台监督程序维护 10、15 或 20 个 Codex Worker 槽；Owner 可在工作站资源紧张时降低并发。每个项目
使用独立临时上下文和相同生产 Prompt，并把 `workspace-write` 可写根限制在该项目 Run 目录；Worker
可读共享仓库和运行校验，但不能修改共享代码、Prompt、Schema、Taxonomy 或其他项目输出。任一项目
完成后程序自动 Finalize 并立即补位，不设置批次屏障。孤立失败 Run 由程序保留并释放预约，在同一
Campaign 中有界重试；原槽立即领取下一项，不因单项异常降低持续并发。Main Session 不参与逐项调度，只监督心跳、
异常以及程序在 Pilot、每 300 项和最终边界冻结的跨 Worker 语义样本。Schema、ID、Evidence、
Taxonomy、prior 叙述锚点和跨文件关系由程序逐项并行校验；自然语言质量由 Worker 第二遍审阅和
Main Session 有界抽读负责。抽读与 Worker 补位并行，不得因为等待人工审读暂停正常 Campaign。
Pilot、每 300 项、异常和完成边界使用 `InsightRefreshProgress` 更新
`docs/operations/项目 Insight 内容刷新进度.md`。Campaign 冻结代码、Schema、Taxonomy、质量配置
和 Prompt 的逐文件 SHA-256 清单及聚合指纹；每次补位前复核，变化时记录具体漂移文件、完成活动
项目后停止，禁止热切换版本。
若执行契约已经变化，监督进程终止后使用 `InsightRefreshSupersede` 以审计标记释放旧 Campaign
未完成的项目预约，再创建新 Pilot；该步骤不删除旧 Run 或产物。执行契约未变化时才使用
`InsightRefreshResume` 恢复原 Campaign。

新 Campaign 使用非阻塞抽样审读：Pilot 完成后及每 300 项由程序按稳定哈希冻结 8 个跨 Worker
样本并写入进度文档，Main Session 可直接读取 Run。`InsightRefreshAudit` 只记录样本审读结论，
不把格式校验冒充语义判断，也不阻塞其余项目晋级和补位。只有样本暴露系统性缺陷时才执行
`InsightRefreshStop`；孤立缺陷只隔离和重做对应项目，不重跑整批。

单批指定项目或接下来 N 个：

```powershell
.\scripts\cid-insights.ps1 -Phase Analyze -RunId <run-id> -ProjectId <project-id>
.\scripts\cid-insights.ps1 -Phase Analyze -RunId <run-id> -Limit <N>
```

控制面会生成运行独占入口 `data/runs/<实际运行 ID>/agent-request.md`，并保留
`data/owner/analysis-run-request.md` 作为最近一次请求的便捷别名。在 ChatGPT Desktop 输入：

```text
请完整执行 data\runs\<实际运行 ID>\agent-request.md。先读取 AGENTS.md，并严格遵循该文件
引用的 Prompt、Job、Schema、Attempt、模型、证据和输出路径；完成后报告校验结果，不执行
Finalize、发布、部署或 Git 操作。
```

有界多批回填：

```powershell
.\scripts\cid-insights.ps1 -Phase DesktopAnalyze -RunId <prefix> -Limit <N> -BatchCount <K>
```

Desktop 入口 Prompt：

```text
请完整执行 data\owner\project-insight-desktop-request.md。按其中的批次检查点顺序处理；每批
完成研究后执行 Finalize 和 Status，遇到复核、修复、失败或活动任务时停止并报告。
```

`DesktopWorkers` 是交互式 Desktop 多 Agent 的兼容入口；大型自动 Campaign 以程序化监督器为
权威入口。手工逐个 `Analyze` 只用于恢复既有 Run 或指定项目。禁止多个 Agent 消费同一 Run。
子 Agent 不执行 Finalize；入口话术见
`docs/operations/日常操作.md`。

首次建立或替换 Worker Session 后登记稳定映射：

```powershell
.\scripts\cid-insights.ps1 -Phase DesktopWorkerPool `
  -WorkerSession worker-01=<thread-id>,worker-02=<thread-id>
```

不带 `-WorkerSession` 可查看当前池。每轮必须先确认旧 Worker 已终态，再向同一 Session 分配
下一个 Run；同一 Worker 不得同时处理两个 Run。

宏观周期或专题 Insight：

```powershell
.\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType weekly
.\scripts\cid-insights.ps1 -Phase MacroResearch -RunId <macro-job-id>
```

Desktop 入口 Prompt：

```text
请完整执行 data\macro-runs\<macro-job-id>\agent-request.md。先读取 AGENTS.md，只解释任务引用
的冻结统计，所有 Claim 绑定可复算指标，不重新计算或修改数字；完成后报告结果，等待程序通过
`MacroFinalize` 完成确定性校验，不自动发布。
```

## 5. 迭代约定

1. 修改前阅读相关代码、测试和权威文档，并检查 `git status`；保留用户的无关改动。
2. 采用最小、可验证修改；不引入没有现实第二实现的接口、插件层或通用 Service。
3. 公共 Schema、API、数据库或 Prompt 发生变化时，同步契约、版本、Migration、测试和文档。
4. 确定性规则写入 Python；Agent 判断写入版本化 Prompt；Owner 操作写入控制面；解释写入文档。
5. 使用 `apply_patch` 编辑文件。不删除仍被引用的兼容行为，不在未授权时执行破坏性操作。
6. 未经 Owner 明确要求，不提交、不推送、不发布、不部署，也不写入生产数据库。
7. 当前方案、Prompt 正文、程序类型和字段名称使用领域语义，不以 Pilot 轮次或内部迭代序号命名；
   只有承担兼容、复现或审计职责的 Prompt、Schema、Taxonomy、模型、策略和数据契约保留版本。
   已产生的精确 Run ID 是不可变运行定位符，不得据此派生新的架构版本概念。

完成前至少运行与改动相关的测试；跨模块或交付级变更运行：

```powershell
.\scripts\cid-insights.ps1 -Phase Verify
```

无法执行的验证和剩余风险必须明确说明，不能把本地 Fixture 通过表述为生产 RDS 已验证。

## 6. 权威说明

- 产品定位：`docs/product/positioning.md`
- 架构与边界：`docs/engineering/architecture.md`、`docs/engineering/repository-structure.md`
- 日常操作：`docs/operations/日常操作.md`
- 构建与部署：`docs/operations/构建与部署.md`
- 运行与恢复：`docs/operations/运行质量与恢复参考.md`
- 当前执行进度：`docs/operations/执行进度.md`
- 数据库存储：`docs/data/rds-storage.md`
- 研究统计与 Macro：`docs/data/research-analytics.md`
- 当前阶段：`docs/planning/current-state.md`

本文件只规定 Agent 开始工作时必须知道的入口与约束；细节以上述文档和实际代码为准。
