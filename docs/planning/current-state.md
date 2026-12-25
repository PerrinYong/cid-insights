# 当前状态

> 更新时间：2026-09-08
> 实施基线：Project Analysis 2.2 / Taxonomy 2026.2 / Research Analytics 2.0 / Macro Insight 2.8

本文记录当前已经实现并在真实数据上验证的能力、最近一次明确发布快照和仍需推进的长期工作。
实时运行数字与最近步骤以[执行进度](../operations/执行进度.md)、控制面状态和线上只读检查为准。

## 1. 当前结论

CID Insights 已经完成从公开项目资料到线上洞察产品的纵向闭环：

```text
固定上游 revision
  → 解析、身份与变化检测
  → 单项目业务 / 技术双视角研究
  → Evidence、Schema、Taxonomy 与语义质量门禁
  → Python / DuckDB 确定性统计和图表数据
  → 宏观 LLM 解释冻结统计
  → 程序验证数字、引用、方向和措辞
  → 认证 API → RDS MySQL → current Web Release
  → FastAPI 公开读取 → Vue Web
```

当前 2,905 个规范项目全部具有来源对齐、符合当前模型和质量策略的正式 Project Insight；全量
内容质量刷新、最终语义抽样、一次性 Compile、历史周报、月报、趋势报告、认证 API 提交、Web Release
切换和 ECS 验收均已完成。系统已从“初始全量回填”进入“增量维护、周期内容和产品运营”阶段。

默认执行模型已经稳定：程序负责项目选择、队列、滚动并发、完成即补位、重试、Finalize、统计、
上传和发布；LLM 负责项目研究、证据边界、自然语言生成和对冻结统计的解释；Main Agent 负责维护
程序和 Prompt、启动任务、处理异常与有界语义抽读，不逐项目调度。

工程框架已经收敛为两个顶层业务域：**数据生产与分析**负责来源、Project Insight、多 Agent
执行、确定性统计、Macro/Trend Insight 和 Browser Projection；**Web 产品**负责 MySQL、FastAPI、
Vue、Web Release、构建、部署与运维。`packages/contracts/schema/` 是跨层契约，`scripts/` 是共享
控制面，都不构成第三个业务域。现有控制面 Phase 保持兼容，并新增 `Steps -Layer`、
`AnalysisVerify` 和 `ProductVerify` 供分层发现与验收。具体决策见
[ADR 0013](../adr/0013-two-layer-project-framework.md)。

## 2. 当前数据与发布快照

<!-- cid-insights:owner-status:start -->
> 本区块由当前已校验 Serving 版本确定性生成。运行队列和剩余覆盖以 `inspect-runs`、`inspect-coverage` 的实时输出为准。

| 项目 | 当前值 | 说明 |
| --- | ---: | --- |
| 正式项目 / 开发者 | 2,905 / 1,736 | 规范化并完成项目身份去重 |
| Source Record | 2,945 / 2,946 | 1 条未结构化记录 |
| 正式分析覆盖 | 2,905 / 2,905（100.0%） | 只统计质量与输入新鲜度均合格的资产 |
| 声明证据覆盖 | 13,976 / 13,978（100.0%） | 10,949 条 Evidence |
| 证据来源快照覆盖 | 10,949 / 10,949（100.0%） | 保存并校验当时读取的来源内容 |
| 链接检查覆盖 | 2,887 / 2,905（99.4%） | 2,279 / 2,886 站点存在或限制自动检查；607 待复查 |
| 达到门槛的变化候选 | 100 | 低覆盖或小样本时由程序抑制 |

数据版本 `data-5d5e8ad8dc54b244a6bc` · 来源 revision `cdd22364c7e922493d233e5e835990a16f36cfc2` · Taxonomy `2026.2` · 质量策略 `1.4` · 来源快照 `2026-09-05T13:47:22Z` · 结果生成 `2026-09-05T16:37:36Z`
<!-- cid-insights:owner-status:end -->

当前报告：

| 范围 | 窗口 | Report ID | 状态 |
| --- | --- | --- | --- |
| 最新完整周 | 2026-08-03 至 2026-08-09 | `macro-report-ab0da77c6d105db62cf1` | validated |
| 最新完整月 | 2026-07-01 至 2026-07-31 | `macro-report-d4078c140d1cb470f689` | validated |
| 完整月度趋势 | 2018-03-01 至 2026-07-31 | `macro-report-0fb792ff6c1646dde34c` | validated |

三份报告均由 `gpt-5.6-sol`、`medium`、Standard 生成并通过 `MacroFinalize`。周度报告作为历史正式
资产继续保留，但已经退出公共 Web 和公开报告 API；当前公开产品以月度与长期趋势报告为主。生产
current Web Release 为 `web-release-data-5d5e8ad8dc54b244a6bc-72f2becef0cb`，与本地 current
Serving / Browser Projection 的 `data-5d5e8ad8dc54b244a6bc` 一致。RDS MySQL 8.0.36 的 11 个
Migration 均已应用；当前存有 2,906 个 Project 记录和 2,905 个合格 current Insight，额外 Project
记录属于存储历史/身份关系，不能当作当前统计分母。

ECS 当前仍运行应用 Release `20260816T130008Z`；API、Web 容器、共享 Nginx、HTTPS 和非 CID Host
隔离均健康，根目录可用空间约 20 GB。证书覆盖 `cidi.perrinyong.com`，有效期至 2026-10-29。此前
Chromium 的 `ERR_SSL_UNRECOGNIZED_NAME_ALERT` 已确认来自工作站 `127.0.0.1:7890` 代理链路而非
源站证书；将该域名加入精确直连旁路后，Chromium 直连 `182.92.109.59:443` 返回 200。当前完整
`EcsSmoke` 尚未全绿：运行中的旧应用 Release 缺少当前工作树新增的页面内容，且真实链路 LCP 有
一次轻微超限。因此数据发布已经完成，当前前端实现的 ECS 切换和最终 7/7 冒烟仍是独立待办。

## 3. 分析与质量基线

### 单项目 Insight

- 当前 Schema 为 Project Analysis 2.2，Taxonomy 为 2026.2；
- 普通项目研究与内容刷新使用 `gpt-5.6-terra`、`medium`、Standard；
- 当前项目 Prompt 为 `project-research-2.18`；内容刷新执行策略为
  `content-quality-refresh-1.7`，Worker Prompt 为 1.19；
- 每项分析同时解释现实问题、用户任务、需求来源、人类需要、产品机制、商业边界、技术问题、
  技术范畴、实现层级与技术栈事实/推断；
- 项目名称、简介、结论和用户可见数组必须是自然中文的项目特定表达，不允许以 Taxonomy ID、
  字段名或模板话术代替内容；
- 事实、代码事实、推断和编辑判断分离，关键 Claim 绑定公开 Evidence；公开资料不足时保留精确
  未知边界，不把“未找到”写成“不存在”。

### 全量内容质量刷新

全量刷新已按 10 槽程序化滚动 Worker 池完成。Worker 忽略桌面用户配置和 execpolicy rules，禁用
Apps、插件/MCP、code-mode host、多 Agent、Goals、Hooks、多媒体与工作区依赖宿主，但保留项目
所需的文件读写、Shell 与 live Web Search；Windows 使用 `unelevated` workspace-write 沙箱。

每个 Worker 完成后程序立即 Finalize 并补位，不等待其他槽。程序冻结执行契约和预刷新 baseline，
通过 Job Object 回收进程树，并在 Pilot、每约 300 项和最终边界冻结跨 Worker 样本。全量质量刷新
当时以 2,788 / 2,788、retry / exhausted / review / repair / failed / 活动 Attempt 全部为 0 完成，
最终两组 8 项语义样本审读通过。随后本轮增量维护又将 117 个新增项目和发生实质变化的既有项目
更新至当前正式资产，当前覆盖为 2,905 / 2,905，活动队列与异常均为 0。

### 宏观 Insight

- Research Analytics 2.0 由程序计算总体、完整周/月、滚动窗口、置信区间、两期比较、多重检验、
  来源调整趋势、开发者敏感性、交叉矩阵、候选、代表项目和图表数据；
- Macro Agent 使用 `gpt-5.6-sol`、`medium`、Standard，只读取当前 Job 的有界冻结研究包；
- 每项结论必须说明具体维度或群体、窗口、当前值与对照值、样本和覆盖、代表项目、反证与限制；
- LLM 不重算数字。程序解析 Typed Reference、检查方向、证据等级和因果措辞，只有
  `validation_status=validated` 的报告可以上传和进入 Web Release；
- 当前 Macro Prompt 为 `macro-insight-2.8`，不再使用旧的 Owner `MacroApprove` / `needs_review`
  作为发布契约。

## 4. 确定性分析与数据产品

`Compile` 针对同一输入只执行一次，同时生成同一数据版本的：

- Canonical / Enriched / Metrics 数据；
- DuckDB 与 Parquet 分析快照；
- 周/月总体、比较、趋势、矩阵、候选和 Chart Dataset / Spec；
- 本地 Serving 资产和面向浏览器的最小投影。

时间轴表示项目进入上游名录的收录时间，不是发布日期。统计描述的是上游新增收录样本的构成，
不能外推为完整市场规模、市场份额、需求总量、收入或商业成功。多标签占比可超过 100%；未知值、
分析覆盖、来源构成和开发者集中必须随结论一起解释。

## 5. RDS、API 与发布

- 生产存储为阿里云 RDS MySQL 8.0、InnoDB、`utf8mb4`；
- Raw、Normalized Project 与 Project Insight 按真实内容变化增量保存；Analytics 与 validated
  Report 按运行和报告范围保存；
- `SubmitCurrent` 只提交当前 Raw、Normalized 和 Project Insight；`PublishOnline` 提交 Analytics、
  validated Report 和 Web Release；
- `.local/submission-ledger.json` 记录目标 API 已确认的内容指纹，服务端稳定幂等键承担最终一致性；
- 上传客户端对临时网络错误和 5xx 做有界重试，不对 4xx 快速重试；项目提交由 10 路滚动池并发，
  单项完成即补位；
- MySQL Store 对死锁和锁等待超时使用新事务有界重试；
- Web Release 先分批暂存文档，再以轻量 Manifest 核验大小和 SHA-256、建立内容寻址映射并原子切换
  current 指针；浏览器从不接收完整研究资产。

## 6. Web 当前实现

- Vue 3、TypeScript、Vite、Apache ECharts 6.1；FastAPI 提供公开读取 API；
- 公开一级导航为“总览、项目库、数据与趋势、分析报告”；总体统计、月度观察、趋势分析、关系图谱、
  报告索引与详情均接入真实数据，并通过路由元数据、二级导航和面包屑保持归属；
- Reports 同时消费 Serving 的 `recent_analysis_digest` 与 validated 月度、趋势及专题 Macro Report；
  周度历史报告不进入公共投影，但不删除权威资产；
- 首页采用“定位—全貌—变化—报告—最新项目”叙事；项目库和详情以产品、用户、商业、技术、状态
  分组完整展示公开分析标签；
- 普通语言、渐进披露、统一中文标签和成果覆盖清单已经实现；完整研究底表按
  [Web 数据成果呈现实施方案](web-presentation-implementation.md)与 Browser Projection 边界保留在
  Analytics、DuckDB / Parquet 和 RDS，Web 显示公开汇总、口径与存储边界；
- 图表只消费预计算数据，不在浏览器重新定义统计口径；
- Browser Projection 禁止完整 Canonical、observations 与 association rules 进入 Web Release，
  单文档限制为 500 KB；搜索索引按约 250 项切为 12 个分片；
- 项目、搜索、图表和报告按页面与交互需要加载；区块独立显示骨架、错误和重试，不以全局阻塞等待
  代替渐进呈现；
- “数据与方法”迁移到 `/admin/data-methodology`，从公开导航、页脚和推荐入口移除；质量、版本和完整
  Coverage Manifest 由独立管理员 Bearer Token 在服务端保护，令牌与写入令牌必须不同；
- 首页主路由直接进入首屏，图表与 ECharts 异步加载；当前主入口 gzip 约 50 KB，ECharts 约
  237 KB 且不阻塞首屏；
- 桌面、移动、键盘、reduced motion、axe、功能与真实线上性能门禁均已纳入验证。

## 7. 已验证的交付行为

- 2,905 个当前项目具备来源对齐的正式 Insight；全量内容刷新、增量维护、持久恢复、滚动补位、
  隔离重试和语义样本审读均已在真实数据上执行；
- 24 张 DuckDB 关系表与 15 项对账；
- 三个真实 Macro / Trend Job 的研究、第二遍语义审读、确定性 Finalize 和 API 发布；
- RDS 增量项目提交、Analytics / Report 提交、分块 Web Release 与 current 原子切换；
- ECS API / Web 部署、MySQL Migration、健康检查和生产 Chromium 冒烟；当前源站 TLS 与浏览器直连
  已恢复，最新工作树对应的 ECS 应用 Release 仍待部署验收；
- 最近一次完整 Verify：442 个 Python 测试通过、1 个按契约跳过；17 个 Web 单元测试通过；50 个
  本地浏览器测试通过、16 个按契约跳过。最终 TLS 控制面相关回归为 112 项通过。

## 8. 当前运行方式

Web 产品控制面已经实现 `cn|global|all` 目标选择、Ubuntu/dnf 双发行版 Bootstrap、区域化不可变
Release、可选 MySQL CA、源站定向上传/Smoke 与双区失败补偿；中国大陆现有服务仍在运行。海外
`.local` 私密配置、SSH 公钥接入、数据库账号与首次数据装载尚未完成，因此当前事实仍是 CN 单区
在线、Global 待首次部署，不能把框架完成表述为双区已经上线。

自动日常循环当前暂停。Owner 明确执行维护或单步操作时，Agent 必须先读取 `AGENTS.md`，再通过
`Steps -Step <步骤>` 查询当前契约并调用控制面。日常新增项目不隐式 Compile、构建 Web、截图、
上传或部署；只有统计、Macro、预览或发布边界才执行相应步骤。

大型研究由程序化监督器滚动调度，交互式 Desktop Worker 只用于小范围任务和既有 Session 恢复。
所有长任务使用 `data/owner/task-progress.json` 保存来源/范围指纹和已完成对象，进程或 Session
重启不会让已完成对象重新入队。

## 9. 当前限制与下一阶段

当前系统已经完成生产闭环，但仍有以下长期工作：

1. 以手动控制面稳定执行新增项目、完整周、完整月和必要趋势报告，验证合适的运营频率后再决定
   是否恢复自动化；
2. 完善 ECS 日志轮转、失败告警、RDS 自动备份、恢复演练、TLS CA 和最低权限的持续验收；
3. 建立 Macro Gold Set、模拟数据校准、Taxonomy Bridge 与历史 Restatement，减少长期口径升级对
   可比性的影响；
4. 将当前四域导航、普通语言标签、渐进阅读、研究详情和成果覆盖实现部署为新的 ECS 应用 Release，
   通过 7/7 生产冒烟后，再以真实访问、下钻和理解任务验证“有效洞察行为”；
5. 对公开 Web 的 validated 月报、趋势报告及其类型化引用执行线上数据一致性验收，并确认历史周报
   只在权威存储和管理员对账中保留；
6. 建立公开摘要、月度/趋势报告、公众号和其他内容渠道的受控生产与复用流程；
7. 在真实用户价值证明后，再决定收藏、订阅、个性化和商业化能力。

不能通过降低模型、Evidence、样本、统计或语义质量门槛来制造表面覆盖率，也不能把当前上游样本
描述成中国独立开发市场的完整总体。
