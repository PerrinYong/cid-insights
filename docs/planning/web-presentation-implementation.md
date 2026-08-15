# Web 数据成果呈现实施方案

> 状态：核心实现完成，待发布验收  
> 日期：2026-08-15  
> 产品基线：[项目定位书](../product/positioning.md)  
> 信息架构：[产品信息架构](../product/information-architecture.md)  
> 呈现框架：[前端呈现与视觉框架](../design/frontend-visual-framework.md)  
> 输入：Owner 确认的《CID Insights Web 数据成果呈现迭代方案》

截至 2026-08-15，本方案的核心垂直切片已经落地：确定性 Presentation Compile、四域导航、
三层阅读、普通语言标签、项目完整详情、全部趋势/矩阵入口、关联规则结构汇总、validated Macro
报告中心、研究目录和成果覆盖清单均已实现。本地当前版本对账为 2,788 个项目、110 个研究信号、
11 个研究矩阵、2,018 条参与结构汇总的关联规则、50 张图表和 3 份 validated Macro 报告。完整
observations 与 association rules 继续保存在 Analytics、DuckDB / Parquet 和 RDS，不进入 Browser
Projection；Web 明确显示总量、公开汇总与研究存储边界。

## 1. 背景与判断

CID Insights 当前的问题不是分析成果不足，而是缺少一层稳定的、面向人的确定性呈现编译。

现有生产链已经产出完整 Project Insight、Claims、Evidence、Research Analytics、Chart Dataset /
Spec 和 validated Macro Report。当前 Web 也已经具备真实数据、搜索、筛选、项目详情、趋势、图谱、
近期项目观察、数据表和方法页。但页面主要按内部数据对象和现有投影结构展开，造成四类用户问题：

1. 用户进入网站后看不出项目、趋势、关系、报告和方法之间的整体关系；
2. 结论、数据、统计细节、证据和溯源经常处于同一视觉平面；
3. 内部分类和统计术语缺少统一中文显示、定义和例子；
4. validated Macro Report、项目商业模型等已有成果没有形成完整 Web 承载。

本轮采用“改变默认阅读深度，不删除成果”的方式解决。普通页面优先让用户理解；专业数据通过详情、
Research Details、表格和允许公开的研究入口继续可达。

## 2. 当前事实基线

当前权威数据版本为 data-e5957a6afa4c4025decb。以下数量用于规划和首轮验收，不是永久常量：

| 对象 | 当前数量 | 权威来源 |
| --- | ---: | --- |
| 规范项目 | 2,788 | Analytical Manifest / current Serving |
| 规范开发者 | 1,674 | Analytical Manifest |
| Project Insight | 2,788 | analysis-artifacts / enriched relation |
| Claims | 13,127 | enriched_claims |
| Evidence | 10,406 | enriched_evidence |
| Metric Definition | 1,895 | research_metric_definitions |
| Period Population | 543 | research_period_populations |
| Observation | 27,904 | research_metric_observations |
| Rolling Window | 1,274 | research_rolling_windows |
| Comparison | 364 | research_comparisons |
| Trend | 77 | research_trend_results |
| Matrix | 11 | Research Analytics payload |
| 当前可发布 Insight Candidate | 99 | insight_candidates |
| Chart Dataset / Spec | 50 / 50 | Research Analytics / reconciliation |
| Association Rule | 2,018 | association_rules |
| Similar Relation | 13,940 | similar_projects |
| validated Macro Report | 3 | macro-insights / Web Release report refs |
| 近期项目观察 | 1 份，12 项 | reports.json |

当前 API 已提供 current Web Release 文档、validated 报告列表和报告详情。当前 Vue Reports 页面只读取
reports.json 的 recent_analysis_digest，没有消费三份 Macro Report。Project Detail 已携带完整
Project Analysis Bundle，可直接投影商业模型和业务/技术字段，不需要重新调用 LLM。

若后续数据版本的数量变化，所有页面、验收和 coverage manifest 使用当前权威资产重新计算，不把
上述数字硬编码进组件、路由或测试断言。

## 3. 目标

### 3.1 用户结果

- 初次访问者能在两分钟内说出网站的四个主要能力；
- 用户进入任何页面后，先知道该页回答什么问题、包含哪些模块和数据边界；
- 普通用户不理解统计术语也能读懂主要结论、数字和限制；
- 专业用户能从同一结论进入统计、项目、Evidence、方法和溯源；
- 用户能直接找到项目的业务、商业和技术分析；
- 用户能从报告进入趋势、矩阵和代表项目，也能反向找到引用该信号的报告。

### 3.2 数据结果

- 每类 current 正式对象都有主展示、深入展示或允许的研究入口；
- 三份 current validated Macro Report 全部进入报告中心和稳定详情页；
- 项目详情完整展示当前 Project Analysis 的语义字段组，不因重排丢失内容；
- 当前矩阵、可发布信号、关联规则和相似关系具备明确的浏览或研究入口；
- 用户可见内容不出现未解释的内部 ID、snake_case 或大写枚举；
- 前端不重新计算正式数量、比例、区间、比较、趋势或项目集合。

### 3.3 工程结果

- 生成版本化 Presentation Label Registry；
- 生成按路由加载的 Presentation View Model 和引用闭包；
- 生成 coverage manifest，并在正式对象没有呈现去向时阻断发布；
- 保持每个路由首个 JSON 文档不超过 500KB；
- 保持 Web Release 的内容哈希、分批暂存和 current 原子切换；
- 新旧路由可迁移、可回滚，静态 Serving 回退与 API 模式一致。

## 4. 非目标

本轮不：

- 修改 Project Analysis、Research Analytics 或 Macro Report 的事实口径；
- 重新研究 2,788 个项目或调用新的 LLM 改写现有正式正文；
- 让浏览器计算统计指标或自由组合新的研究结论；
- 建立项目、开发者、商业成功或投资价值排名；
- 把上游收录趋势表述为项目创建趋势或完整市场变化；
- 公开私有 Prompt、完整 Analysis Artifact、未裁剪 Evidence 快照、运行日志或内部配置；
- 引入订阅、收藏、个性化推荐或账户系统；
- 在本轮恢复自动日常循环、上传生产数据、发布或部署 ECS；
- 为尚不存在的第二实现引入通用 Repository、插件或 Service 层。

## 5. 产品结构决策

一级产品域固定为总览、项目库、生态洞察、数据与方法。当前 Discover 迁移到项目库精选；Trends、
Landscape 和 Reports 归入生态洞察；Methodology 与数据健康、词典、版本下载组成数据与方法。

页面统一采用：

~~~text
页面回答的问题
→ 数据状态
→ 模块地图
→ 关键结论
→ 解释与数据
→ 代表项目和相关模块
→ Research Details
~~~

完整性分成三种处置：主展示、深入展示、研究入口。一个对象可以同时拥有多种处置，但不能三者皆无。

## 6. 确定性呈现架构

### 6.1 数据流

目标数据流为：

~~~text
Current Source / Project Analysis / Research Analytics / validated Macro Report
  → 现有 Canonical 与 Browser Projection
  → Presentation Compile
      中文标签与定义
      页面模块清单
      快速理解 View Model
      Research Details 引用
      页面间关联
      coverage manifest
  → Serving Manifest 校验
  → Web Release 原子切换
  → Vue 按路由加载
~~~

Presentation Compile 是 pipeline 内的确定性编译职责，不是新的在线服务，也不调用 LLM。初始实现
可以在 serving.py 的发布投影阶段增加明确函数和契约；只有职责规模已经证明独立模块更清晰时，再
提取为 presentation.py。不能先创建空抽象层。

### 6.2 输入

- CanonicalDataset 与 Project Detail 所用 current Analysis Bundle；
- ResearchAnalyticsPayload 及 Chart Dataset / Spec；
- current validated Macro Report、Metric Evidence Map 和 report refs；
- ServingMeta、Analysis Health、Data Health 和 Version History；
- Presentation Label Registry；
- 产品路由与模块定义配置。

### 6.3 输出文档

建议目标文档如下。实现可以按真实载荷调整分片，但语义职责保持：

~~~text
site-manifest.json
navigation-manifest.json
presentation-labels.zh-CN.json
coverage-manifest.json

home/overview.json
projects/index.json
projects/pages/{page}.json
projects/search/{shard}.json
projects/recent.json
projects/featured.json
projects/{project_id}.json
projects/{project_id}/research.json

insights/index.json
insights/trends/index.json
insights/trends/{signal_id}.json
insights/landscape/index.json
insights/landscape/{matrix_id}.json
insights/reports/index.json
insights/reports/{report_id}.json

data/health.json
data/dictionary/{shard}.json
data/releases.json
~~~

路径是发布契约，需要 JSON Schema、Manifest 哈希和 API/static 双模式测试。完整 Analytics、Canonical、
observations 和 association rules 不直接进入单一 Browser 文档；完整表按页面需要分页、分片或提供
经过公开边界裁剪的下载。

### 6.4 View Model

所有可见模块使用共同外壳：

~~~json
{
  "module_id": "commercial_and_operations",
  "title": "商业与运营",
  "question": "这个项目如何获得并承担经济资源？",
  "summary": "公开资料显示……",
  "facts": [],
  "inferences": [],
  "unknowns": [],
  "evidence_refs": [],
  "method_refs": [],
  "related_routes": [],
  "completeness": "complete"
}
~~~

completeness 只描述该模块当前资料状态，不是内容质量评分。前端不得从 module_id、内部枚举或空数组
猜测展示文案。

### 6.5 Presentation Label Registry

Registry 放在 config/presentation/ 下，与 Taxonomy 分离。内部稳定值保持不变，Registry 负责：

- 中文显示名；
- 简短定义和完整定义；
- 别名和搜索词；
- 不包含什么；
- 显示顺序；
- 统一图标键；
- 适用页面和 Glossary 链接。

覆盖范围包括 Taxonomy 维度和值、Analytics 维度、Evidence/Claim 类型、状态、商业化、AI 角色、
交付方式、统计术语和空状态。Registry 必须有 schema_version 和 registry_version；缺失正式值时
Compile 失败，不能回退显示内部值。

图标键只映射到前端受控 SVG 图标集合。初始阶段不增加第三方图标依赖，优先使用仓库内统一 SVG
组件；如果后续选择图标库，应单独比较包体、许可、tree-shaking 和无障碍影响。

### 6.6 Coverage Manifest

coverage-manifest 至少记录：

| 字段 | 含义 |
| --- | --- |
| object_type | 正式对象类型 |
| authoritative_count | 当前权威数量 |
| primary_routes | 主展示页面 |
| detail_routes | 深入展示页面或规则 |
| research_access | 允许的表格、下载或 API 入口 |
| projected_count | 当前已投影数量 |
| omitted_count | 未投影数量 |
| omission_reasons | 受质量或公开边界限制的原因 |
| validation_status | pass / fail |

验证按对象语义执行：

- Project：所有 current 项目都有详情路由；
- Macro Report：Web Release 引用的 validated 报告全部有详情；
- Signal/Matrix：所有当前可发布对象都有索引和详情；
- Claims/Evidence：每项目投影能返回完整公开 Claim/Evidence 引用，不公开私有快照正文；
- Association/Similarity：有默认子集、完整分页研究入口或明确公开边界；
- Metric Definition：所有被公开信号引用的定义可访问，完整 Registry 有词典/研究入口；
- Chart：每个公开 Chart Spec 有 Dataset、可访问摘要和 Table Fallback。

基线数量只用于首轮对账。验证器从当次 current Analytical Manifest、Report refs 和 Project Bundle
计算 expected，不从文档或前端常量读取。

## 7. 功能设计与数据映射

### 7.1 总览

新增 home overview 投影，包含：

- 四项能力 ModuleMap；
- 当前规模、覆盖和时间状态；
- 最新 validated Macro Report 的 3—5 条精选 Claim；
- 每条 Claim 的解析数字、Meaning Boundary、趋势/矩阵/报告引用和代表项目；
- 最多四个生态快照 Chart ID；
- 近期新增和精选项目的轻量引用。

选择规则由程序确定并版本化。前端不从全部报告中临时挑选。没有 current validated 报告时，明确显示
“当前暂无通过数字与引用校验的宏观报告”，并继续提供项目和数据状态，不使用旧 digest 冒充。

### 7.2 项目库

延续现有分页、搜索分片、URL 状态和 CSV。新增：

- recent/featured 投影；
- 卡片/表格视图状态；
- 自然语言筛选组和筛选摘要；
- 可配置表格列；
- 2—4 项比较页。

比较页只对齐现有字段，不生成评分或新结论。开发者目录先提供名称、项目数、项目列表和来源边界，
不构建开发者排名。

### 7.3 项目详情

Project Analysis 已具备 ProblemModel、ProductModel、BusinessPerspective、CommercialModel、
TechnicalImplementation、Differentiation、Claims、Evidence、Quality 和 Run。Presentation Compile
将其重组为：

- project card；
- quick understanding；
- problem and users；
- product mechanism；
- commercial and operations；
- technical implementation；
- differentiation and alternatives；
- similar projects；
- evidence and research。

商业与运营固定映射：

| 页面内容 | 正式字段 |
| --- | --- |
| 商业化状态 | commercial_model.monetization_status |
| 定价方式 | commercial_model.pricing_strategy / pricing_model |
| 收入逻辑 | commercial_model.revenue_logic |
| 主要成本 | commercial_model.cost_drivers |
| 扩张约束 | commercial_model.scalability_constraints |
| 获客与分发 | business_perspective.distribution_channels |
| 采用与留存 | adoption_drivers / retention_mechanisms |
| 业务风险 | business_perspective.business_risks |

字段为空或对象缺失时生成类型化 unknown，不删除模块。现有一句话、摘要、为什么重要和关键结论不被
重新生成；页面拆分只引用当前正式文本和结构化字段。

### 7.4 趋势

生成趋势索引、信号详情和完整候选表投影。索引包含窗口、完整性、证据强度说明、四组摘要和分析
维度目录。每个信号详情闭包包含：

- current/baseline count、denominator、share 和百分点变化；
- 两期区间和时间序列；
- 长期趋势和敏感性引用；
- evidence grade 与 material effect 状态；
- 代表项目及完整项目集合的分片入口；
- Meaning Boundary、替代解释和限制；
- 相关 Macro Claim；
- Metric Definition、Comparison、Trend 和 Run 溯源。

普通卡不显示 q、GEE 或 Theil–Sen。研究详情显示并通过 Glossary 解释。全部候选数、公开数和隐藏
原因由 coverage manifest 输出。

### 7.5 关系图谱

为每个 current Matrix 生成中文问题、自然语言解释边界、Top 组合、完整矩阵元数据和分片单元格。
Matrix 数值完全复用冻结结果。单元格点击使用预编译 project_ids，不由前端筛选重算。

关联规则和相似关系采用分页/分片研究入口。项目详情默认显示 Top 5 相似项目和共享理由；相似项目
浏览器允许按共享用户、任务、能力、形态、领域和技术解释，不显示质量排名。

### 7.6 报告中心

以 current Web Release report_ids 为集合边界，将 validated Macro Report 和 recent analysis digest
编译为共同报告索引。两类报告保持不同类型和验证说明。

Macro 报告详情包含：

- 报告类型、窗口、生成时间、数据版本和验证对象；
- 执行摘要与章节目录；
- business、technology、social、cross-perspective、watch、counterevidence Claims；
- 每个 Claim 的 statement、evidence grade、替代解释、限制和 Typed Reference 闭包；
- 代表项目、相关信号/矩阵和方法；
- validated Markdown 下载或打印入口。

正式 narrative 不在前端重写。API 的 reports 读取接口继续保留；Vue 优先消费 Web Release 内与
当前数据版本原子一致的报告投影，API 接口可承担公开报告 API 和下载。静态回退使用同一投影文档。

### 7.7 数据与方法

数据健康复用 current data-health、analysis-health、version-history 和 ServingMeta。词典由 Label
Registry 与 Metric Definition 编译。方法页采用 60 秒理解、流程概览、研究细节三层。版本与下载页
只列出经过公开边界审查的资源，并提供数据版本、生成时间和推荐引用格式。

## 8. 前端实现

### 8.1 路由和布局

router/index.ts 增加目标路由与兼容重定向；TopNav 改为四域导航；AppShell 增加全站搜索、数据状态
入口和移动菜单。页面组件按路由懒加载，Overview 保持首屏同步入口。

新增建议目录：

~~~text
apps/web/src/components/navigation/
apps/web/src/components/insights/
apps/web/src/components/research/
apps/web/src/components/presentation/
apps/web/src/views/insights/
apps/web/src/views/data/
apps/web/src/icons/
~~~

目录只在首个真实组件落地时创建，不预建空结构。

### 8.2 数据加载

serving.ts 继续负责 API/static 双模式、current pointer、缓存和错误。按领域拆分类型与 loader 的时机
是单文件已经妨碍维护时；拆分后仍保持一个公开数据入口，不让页面拼 URL。

新增 loader 覆盖 home、labels、coverage、insights index、signal detail、matrix detail、report index、
report detail、project research 和 data dictionary。每类请求使用 rejection-safe cache；详情按 ID
缓存，Release ID 变化时沿用当前 reload 语义。

### 8.3 通用交互

- ModuleMap 负责锚点导航与当前模块；
- ResearchDetails 支持抽屉和稳定 URL；
- MeaningBoundary 对所有趋势、矩阵和 Macro Claim 复用；
- ChartPanel 继续承载图、摘要、表格和 CSV；
- GlossaryPopover 从 Registry 读取，不在组件内维护术语副本；
- EmptyKnowledge 区分未知、无数据、未发布和加载失败。

## 9. 兼容、迁移与回滚

### 9.1 数据契约迁移

新 Presentation Schema 与现有 Serving Schema 并行生成一个过渡 Release。只有新旧关键数量、项目
详情语义字段和 Chart Dataset/Spec 对账通过后，Vue 才切换新文档。旧文档在目标页面与生产回滚
窗口结束后移除，不长期维护双生成器。

Schema、Serving Manifest 和 API submission artifacts 同步更新。新文档路径纳入 Web Release 的
500KB、SHA-256 和 staged document 校验。

### 9.2 路由迁移

先增加新路由，再将旧路由变为重定向。重定向保留 query、hash 和可分享语义。旧路由至少跨一个
已验证应用 Release 保留；移除前检查站内链接、公开 README、搜索引擎入口和生产访问日志。

### 9.3 回滚

- 应用回滚：部署前一个 Web 镜像，新数据 Release 不变；
- 数据投影回滚：将前一个已验证 Web Release 重新设为 current，不能部分替换文档；
- 方案回滚：保留当前 Vue 页面直到对应新垂直切片验收，新页面失败时旧路由仍可服务；
- 不通过修改 Project Analysis、Analytics 或 Report 正文回滚呈现问题。

## 10. 实施阶段

实施采用可独立验收的垂直切片，不按前端/后端大批次分割。

### 10.1 成果可见性

目标：先补齐“数据已经存在但用户看不到”的缺口。

交付：

1. Presentation Label Registry 基础契约和当前页面所需标签；
2. validated Macro Report 索引、详情投影与报告中心；
3. recent analysis digest 作为独立“近期项目观察”类型保留；
4. 项目详情商业与运营模块；
5. 当前页面内部字段泄漏扫描；
6. 首页过时报告文案修正。

完成条件：

- current Web Release 引用的 validated 报告全部可访问；
- 每个项目都有商业与运营模块，有值和 unknown 均可理解；
- 报告、趋势、图谱和项目首屏不显示未登记内部字段；
- 新旧报告数量、Claim 引用和项目详情字段对账通过。

### 10.2 导航与阅读层级

目标：让用户先理解站点和页面结构。

交付：

1. 四域一级导航和产品域二级导航；
2. 新总览及四项能力 ModuleMap；
3. 生态洞察总览；
4. ModuleMap、DataStatusBar、MeaningBoundary 通用组件；
5. Discover 到 Featured 的兼容迁移；
6. 长页 sticky/移动锚点。

完成条件：

- 首页一次滚动内可见四个核心任务；
- 任一产品域最多两次点击到核心内容；
- 项目详情、趋势、图谱和报告详情都有模块地图；
- 旧 URL、查询参数、锚点和浏览器导航回归通过。

### 10.3 深度页面

目标：将高密度页面改为“总览—详情—研究资产”。

交付：

1. 项目详情快速理解、用户故事、工作流、Research Details；
2. 项目库卡片/表格双视图、自然语言筛选和项目比较；
3. 趋势索引、维度目录、信号详情和完整信号表；
4. 图谱问题入口、Top 组合、矩阵详情和表格模式；
5. 相似项目浏览器与关联规则研究表；
6. 报告、趋势、矩阵、项目双向链接。

完成条件：

- 趋势总览默认不超过八条代表信号；
- 每条信号能进入统计、项目和相关报告；
- 每个 current Matrix 有中文标题、独立详情、项目下钻和表格；
- 项目详情正式字段覆盖不低于当前实现；
- 专业统计细节一次点击可达但不占据普通卡主视觉。

### 10.4 完整性与体验门禁

目标：用程序证明“不丢失成果”，完成可访问性、性能和发布质量。

交付：

1. 数据健康、指标与标签词典、版本与下载；
2. coverage manifest 和发布阻断；
3. 全站移动端、键盘、200% 缩放和 WCAG 2.2 AA；
4. 性能、分片、懒加载和视觉回归；
5. 打印、分享、稳定锚点和引用格式；
6. 轻量可用性测试与不含敏感数据的行为测量契约。

完成条件：

- 每类正式对象有主展示、深入展示或允许的研究入口；
- coverage manifest 无未解释遗漏；
- 所有图表有摘要和 Table Fallback；
- 路由首文档不超过 500KB，首页和项目库 LCP 目标 p75 不超过 2.5 秒；
- 关键理解任务达到第 12 节目标。

## 11. 测试计划

### 11.1 Python 与契约

- Label Registry Schema、完整覆盖和未知值阻断；
- Presentation View Model Schema；
- Macro Report Typed Reference 到投影链接完整性；
- Project Analysis 所有语义字段到项目页面模块的覆盖；
- expected/current/projected/omitted 数量对账；
- Chart Dataset/Spec、Table Fallback 和 drilldown 一致性；
- 单文档 500KB、路径安全、Manifest SHA-256；
- API submission artifact 包含全部新文档；
- 同一输入重复 Compile 产生相同内容哈希。

### 11.2 Web 单元与组件

- 标签显示和内部值不泄漏；
- 数字格式、百分点和相对变化区分；
- MeaningBoundary、EvidenceBadge、EmptyKnowledge；
- ModuleMap 锚点和当前模块；
- ResearchDetails 焦点管理、Escape、URL 和移动端；
- 新 loader 的 API/static 等价、缓存失败恢复；
- 报告 Claim、商业 unknown、矩阵单元格和趋势卡渲染。

### 11.3 端到端

- 首页四任务到目标页面；
- 项目搜索、筛选、分享 URL、卡片/表格和比较；
- 项目页快速理解、商业、技术、Evidence 下钻；
- 趋势代表信号到详情、项目和报告；
- 图谱问题到矩阵单元格和项目集合；
- 报告列表、三类 Macro 详情、Typed Reference 和打印；
- 数据健康、词典和版本入口；
- 旧路由重定向；
- 加载、部分失败、空、unknown 和过期；
- 320px、常用移动断点、桌面、键盘、reduced motion、200% zoom 和 axe。

### 11.4 全量确定性检查

- 所有 current 项目详情文档可解析且有目标模块；
- 所有 current validated Macro Report 有索引和详情；
- 所有 current Matrix 和可发布信号有稳定入口；
- 关联规则、相似关系和 Metric Definition 的研究入口对账；
- 所有公开图表有 Dataset、Spec、摘要、表格和下载；
- 用户可见文本未登记 snake_case / 大写枚举扫描为零。

全量检查验证结构和映射，不声称判断自然语言是否优美或普通用户是否真正理解；后者由可用性测试
验证。

## 12. 验收指标

### 12.1 理解

以 5—8 名不熟悉系统的测试用户验证：

1. 两分钟后至少 80% 能说出找项目、看变化、看关系、读结论；
2. 至少 80% 能区分项目分析、程序统计和 Macro 报告；
3. 至少 80% 能正确解释“收录趋势不等于项目创建趋势”；
4. 60 秒内能找到一个趋势的代表项目、数据和限制；
5. 60 秒内能找到一个项目的商业状态和技术实现。

### 12.2 完整性

- current 项目详情路由覆盖率 100%；
- current Web Release validated Macro Report 页面覆盖率 100%；
- current Matrix 入口覆盖率 100%；
- current 可发布信号入口覆盖率 100%；
- coverage manifest 未映射正式对象为零；
- Project Analysis 用户可见语义字段的处置覆盖率 100%。

### 12.3 技术

- 路由首文档不超过 500KB；
- 首页和项目库 LCP 目标 p75 不超过 2.5 秒；
- 首屏不被 ECharts、完整搜索索引或 Research Details 阻塞；
- 用户可见内部字段泄漏为零；
- 关键页面 axe 严重违规为零；
- API/static 两种数据模式核心 E2E 行为一致。

## 13. 可观测性与用户研究

实现前定义事件字典，不在组件中散落字符串。建议测量 ModuleMap 入口、搜索成功/无结果、筛选、
趋势详情、报告到数据/项目、Research Details、表格模式、下载和引用。事件不得包含查询中的敏感
自由文本、Evidence 正文、访问令牌或私有对象。

不以停留时间越长为成功。核心是用户是否找到、理解并验证信息。第三方行为分析工具不在本方案中
预设；采用前需要单独确认隐私、成本、部署和数据保留。

## 14. 风险与控制

| 风险 | 结果 | 控制 |
| --- | --- | --- |
| 为了简洁隐藏成果 | 形成新的覆盖缺口 | coverage manifest 与发布阻断 |
| 前端重新计算 | 报告、图表和数字漂移 | 冻结 Dataset/Spec/View Model |
| 中文标签改变 Taxonomy | 分类语义漂移 | 内部值不变，Registry 版本化和审查 |
| 重复维护页面正文 | current 语义对象分叉 | 只投影 current 正式文本和结构 |
| 首页营销化 | 研究可信度下降 | 每条洞察链接数据、项目和边界 |
| 报告过度放大 | 样本构成被当成市场 | 固定 MeaningBoundary 和限制 |
| 图谱仍过于专业 | 普通用户退出 | 问题、自然语言发现、Top 组合先行 |
| 页面层级过多 | 专业用户下钻成本高 | Research Details 一次点击和深链接 |
| 新导航破坏旧链接 | 外部分享失效 | 兼容重定向与 canonical 回归 |
| 投影体积失控 | 首屏和 API 性能下降 | 500KB 门禁、分页、分片和懒加载 |
| 完整呈现越过公开边界 | 私有资产泄漏 | 字段 allowlist、投影契约和下载审查 |

## 15. 发布计划

每个阶段遵循：

1. 在同一 data_version 上生成旧投影与新投影；
2. 运行 Schema、数量、引用、体积和公开字段对账；
3. 构建 Vue 并运行单元、E2E、axe 和视觉验证；
4. 使用本地 Preview 验证真实 current 数据；
5. 只有 Owner 明确要求时才执行 PublishOnline 或 ECS 部署；
6. 发布后验证 current Release、核心路由、报告、项目详情和性能；
7. 失败时回滚整个 Web Release 或应用镜像，不做文档级部分切换。

本方案确认不等于生产发布授权。

## 16. 预计文件影响

| 范围 | 预计修改 |
| --- | --- |
| 配置 | config/presentation 下的 Label Registry 与页面规则 |
| Pipeline 契约 | contracts 中的 presentation、coverage、report/project view models |
| Schema | packages/contracts/schema 中对应公开契约 |
| 编译 | serving.py 及必要时提取的 presentation.py |
| 发布 | Serving Manifest、submission artifacts、Web Release 文档校验 |
| API | 原有文档读取保持；必要时补充报告下载响应，不新增数据库直写旁路 |
| Web 数据 | serving.ts 或按职责拆分的 typed loaders |
| Web 布局 | router、TopNav、AppShell、通用 presentation/research 组件 |
| 页面 | Overview、Projects、Project、Trends、Landscape、Reports、Methodology 及新增子路由 |
| 测试 | Pipeline 契约/对账、Web 单元、Playwright、axe、视觉和体积门禁 |
| 文档 | 产品信息架构、呈现框架、架构、测试、当前状态和操作说明随实现同步 |

## 17. 完成定义

- 产品功能、数据契约、编译、API/static 读取、Vue 页面和测试全部实现；
- 目标路由、旧路径迁移、移动端和可访问性通过；
- current 正式成果的 coverage manifest 全部通过；
- 页面不丢失现有 Project Insight、Analytics、Macro Report 的语义内容和引用关系；
- 普通用户理解测试达到目标，专业用户仍能访问研究细节；
- 文档与真实实现一致，尚未实现能力不再使用已上线语气；
- 发布和回滚路径经过验证；
- 未降低模型、Evidence、统计、样本或语义质量门槛。
