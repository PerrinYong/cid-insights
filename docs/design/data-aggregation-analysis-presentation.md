# 数据聚合、分析与结果呈现设计

> 版本：V2.2<br>
> 日期：2026-08-15<br>
> 状态：已接受并实现；统计方法以[研究统计与 Macro Insight](../data/research-analytics.md)为准

## 1. 决策摘要

CID Insights 采用：

> 项目级 Agent 理解单个项目，Python 计算整体事实，聚合级 Agent 解释宏观信号，产品负责价值呈现。

其中，项目级 Insight 的核心分析理念是业务与技术双视角：从技术视角识别项目使用的语言、
依赖环境、框架与工具等技术栈，并判断其解决的技术问题、所属技术范畴及实现层级；从业务
视角分析项目在现实世界中所属的领域、解决的具体问题、应用场景、需求来源及其对应的人类
需要。两个视角都必须形成可读结论与受控分类，并进入同一条证据、校验、聚合和呈现链路。

由 Owner 通过 Codex / ChatGPT Main Session 或控制面增量研究新增或实质变化项目，
读取上游记录、官网、官方 GitHub、文档等公开证据，输出固定格式项目分析资产。
确定性程序负责变化检测、校验、合并、指标、趋势和统计输入包。随后由独立的聚合级
Agent 基于冻结统计结果形成业务、社会与技术层面的宏观解释；程序验证其数字和
引用后再进入报告与发布。自动日常循环当前暂停，不改变这一生产契约。

### 资产与发布边界

- 私有仓库 `PerrinYong/cid-insights` 保存完整生产实现和分析资产；
- 发布程序从正式资产生成公开 Web 数据投影；
- Web 产品在 Project Owner 个人博客子域名呈现；
- 公开仓库 `PerrinYong/chinese-independent-developer-insights` 只发布成果摘要和网站入口；
- 周报、公众号和其他自媒体内容从已审核的数据版本生成。

### 存储与周期内容边界

- 生产持久化目标是阿里云 RDS MySQL；
- Raw、Normalized Project 和 Project Insight 按真实变化增量保存，不按天复制；
- Python / DuckDB 在周、月、Macro 或发布边界对同一输入只编译一次；
- 趋势统计由程序按周或按月更新；
- 周报、月报和有必要独立发布的趋势报告都由“程序统计与图表数据 + LLM 解释”组成；
- Web Release 只引用当前项目集合、Analytics Run 和报告，不在 RDS 中复制完整 Serving Bundle。

## 2. 四个连续阶段

### 2.1 项目级 Agent Insight

输出：

- 项目事实与来源；
- 业务视角：现实世界领域、具体问题、用户、应用场景、Job To Be Done、需求来源和人类需要；
- 产品形态、能力和工作流；
- 业务价值、商业模式、定价、开放与交付方式；
- 技术视角：语言、依赖环境、框架、工具、平台、AI 角色、数据存储和部署等技术栈事实或
  推断，以及项目解决的技术问题、所属技术范畴和实现层级；
- 差异、权衡、限制与可借鉴点；
- 事实、推断和编辑解释；
- 受控 taxonomy 标注；
- 证据覆盖、置信度和复核原因。

### 2.2 Python 确定性分析

负责：

- 项目身份、来源变化和任务清单；
- JSON Schema、证据、taxonomy 与质量校验；
- 不可变分析版本和复核队列；
- DuckDB 聚合、共现和相似度；
- Research Analytics 2.0：周期总体、置信区间、比较、FDR、来源调整趋势、敏感性、矩阵与候选；
- Analytics Run、Metric Registry、Chart Dataset / Spec 与 Serving Bundle；
- 将通过校验的增量领域资产、周期统计、报告和轻量 Web Release 经认证 API 提交到阿里云
  RDS MySQL。

### 2.3 聚合级 Agent Insight

输入是程序从同一 Analytics Run 裁剪的有界 `research-pack.json`，不是原始项目集合。Agent 负责：

- 解释产品方向、用户问题和商业模式变化；
- 结合社会环境与工作方式变化提出有边界的可能解释；
- 解释技术栈、架构、AI 角色和交付方式的变化；
- 识别反例、替代解释、局限和后续观察信号；
- 为每项结论声明类型、视角、证据等级、替代解释和限制，并使用 Typed Reference 绑定统计字段。

Agent 不重新计算或修改数字，不将相关性写成因果，不绕过已审核的项目级分析。

两级 Agent 都受同一信息密度契约约束。项目级摘要必须保留具体用户任务、产品能力、问题和上游
已知简介信息；聚合级结论必须指出具体维度、观察或变化、窗口与含义。删除项目名、指标 ID 和
数字后仍可批量套用的句子不构成洞察，不能进入正式资产或展示层。

### 2.4 产品呈现

页面围绕四个用户任务组织：

| 能力 | 用户问题 |
|---|---|
| 找项目 | 有哪些项目，服务谁，解决什么问题 |
| 看变化 | 哪些需求、产品形态和技术方向发生变化 |
| 看关系 | 哪些用户、任务、能力、形态和技术更常共同出现 |
| 读结论 | 这些数字综合起来可能意味着什么，有哪些反证和限制 |

产品不是把全部专业对象平铺在同一阅读平面，而是把同一份 current 正式结果确定性编译为“快速
理解、深入分析、研究详情”三层。默认页面服务普通读者，专业用户继续下钻到数量、分母、区间、
Typed Reference、Claim、Evidence、运行版本和方法。任何层级调整都不能删除正式语义或引入第二份
手工正文。

## 3. 主链路

```text
Upstream source
    ↓
source snapshot + deterministic parsing
    ↓
identity matching + change events
    ↓
Analysis Job Manifest
    ↓
Codex / ChatGPT scheduled research
    ↓
project-analysis.json + project-brief.md
+ evidence.json + source-snapshots.json
+ source-snapshots/* + agent-run.json
    ↓
schema / evidence / taxonomy / quality gates
    ↓
review queue or canonical merge
    ↓
Research Analytics 2.0 + Chart Dataset / Spec
    ↓
bounded research-pack.json
    ↓
Codex / ChatGPT macro research
    ↓
macro-insight.json + metric-evidence-map.json + agent-run.json
    ↓
typed-reference / wording validation + deterministic Markdown + review
    ↓
versioned serving bundle for preview/deploy
    ↓
RDS MySQL incremental persistence + lightweight Web Release
    ↓
Vue product + reports
```

## 4. 两级 Agent 与程序的边界

| 项目级 Agent | Python 程序 | 聚合级 Agent |
|---|---|---|
| 阅读单项目公开资料 | 发现新增、变化与重复 | 读取冻结统计包 |
| 理解用户、问题与产品机制 | 校验、合并和版本化 | 解释整体结构与变化 |
| 分析业务、商业和技术实现 | 精确计算数量、比例和窗口 | 形成业务、社会和技术趋势判断 |
| 标注事实、推断和未知 | 生成矩阵、候选与代表项目 | 提出反例、限制和观察信号 |
| 输出项目结构化资产 | 验证宏观报告数字和引用 | 输出带指标引用的宏观报告 |

两级 Agent 均不直接更新生产数据、不修改 taxonomy、不发布。项目级 Agent 不计算全局指标；聚合级 Agent 不重新计算统计数字；程序不通过关键词规则冒充产品理解。

## 5. 固定分析资产

```text
data/analysis-artifacts/{project_id}/{analysis_version}/
├── project-analysis.json
├── project-brief.md
├── evidence.json
├── source-snapshots.json
├── source-snapshots/
│   └── {bounded-source-text}
└── agent-run.json
```

当前代码契约在 `pipeline/src/cid_insights/contracts/analysis.py`，生成的公开 Schema 在
`packages/contracts/schema/`。
Analysis Job 1.2 要求 Evidence 1.1：每条 Evidence 绑定带 URL、捕获时间、内容路径、
SHA-256、字节数和截断标记的有界来源快照。程序校验摘录可复现、快照文件边界和
Agent Run 时间范围；历史 1.0 资产只通过显式兼容路径读取。

`agent-run.json` 是 Insight 质量来源契约，不是可选日志。它必须保存实际执行 Agent、
宿主提供的 LLM 模型标识、Prompt / Schema / Taxonomy 版本、输入指纹和真实 UTC
时间。当前发布策略只接受 Codex / ChatGPT 使用 GPT-5.6 或后续模型产生的结果；旧
DeepSeek、GPT-5、模型未知或缺少运行证明的结果均视为未分析。

### 关键契约增强

除项目结构化字段外，V1.1 使用 `claims[]` 显式表达重要断言：

```json
{
  "claim_id": "claim-001",
  "kind": "source_fact",
  "statement": "支持 Windows、macOS 和 Linux。",
  "evidence_ids": ["ev-001"],
  "confidence": 1
}
```

这使事实、代码事实、结构化提取、分析推断和编辑解释可以共享证据机制，但在产品中保持不同语义。

## 6. 重分析规则

首次出现时执行基础研究。只在以下情况重分析：

- 描述、状态、主入口或官方资料实质变化；
- 原分析缺少关键证据或质量不足；
- taxonomy 发生需要迁移的重要升级；
- 人工指定复核；
- 新专题需要以前不存在的分析维度。

模型升级本身不触发无边界历史全量重跑。缓存与幂等键至少包含项目输入哈希、Prompt
版本、Schema 版本和 taxonomy 版本。

当 Owner 提高最低模型质量门槛时，低于新门槛的历史资产立即退出正式统计与展示，并通过
有界 `prepare-backfill` 逐批重新研究；不得只改写模型字段。网页项目卡片和详情必须公开
Agent、LLM 模型和版本上下文，使用户能够评估结论质量。

## 7. 事实与不确定性

| 类型 | 定义 | 产品表达 |
|---|---|---|
| Source Fact | 官方来源明确写出 | 已验证事实 |
| Code Fact | 代码或配置明确提供 | 代码证据 |
| Structured Extraction | 程序可靠提取 | 已提取 |
| Reasoned Inference | Agent 根据有限资料推断 | 分析推断 + 置信度 |
| Editorial Interpretation | 对产品意义的解释 | 编辑洞察 |

禁止把未找到写成不存在、把推断包装成事实、用收录量代表市场规模、用 Star 或营销表述代表商业成功。

## 8. 确定性指标模型

### 覆盖与健康

- 规范项目数、开发者数；
- 7 / 30 / 90 天新增；
- 分析覆盖率、证据覆盖率；
- 分析延迟、Schema 首次通过率；
- 待复核、失败和人工修正率；
- 链接健康度和 serving bundle 新鲜度。

### 构成

- Domain；
- Target User；
- Job To Be Done；
- Product Form；
- Core Capability；
- AI Role；
- Delivery & Privacy；
- Open Source；
- Source Board。

### 变化与统计推断

```text
recent_count
previous_count
recent_share
previous_share
absolute_change
share_change
growth_ratio
Wilson 95% CI
Newcombe difference interval
Benjamini-Hochberg FDR
source-adjusted clustered GEE
Theil-Sen and developer-normalized sensitivity
```

默认同时展示数量、占比、区间、对照、效应量、样本、覆盖率和证据等级。正式比较只使用完整
自然周期；确认性措辞必须通过效应量、FDR、方向一致性、来源调整和敏感性门槛。收录日期只代表
进入上游列表的时间，不代表项目发布日期。完整口径见
[研究统计与 Macro Insight](../data/research-analytics.md)。

### 交叉与关系

优先矩阵：

- Target User × Job To Be Done；
- Domain × Product Form；
- Domain × AI Role；
- Core Capability × Delivery & Privacy；
- Domain × Technology；
- Source Board × Domain。

只有单元格样本超过质量门槛，才生成关联候选。`support`、`confidence` 和 `lift` 可以用于内部筛选，但产品必须显示原始项目数和分母。

### 相似项目

首版采用可解释的加权字段：

```text
30% Job To Be Done
20% Target User
20% Core Capability
15% Product Form
10% Domain
 5% Technology
```

语义向量只作辅助，不成为唯一理由。详情页应解释“为什么相似”。

## 9. 洞察生产

### 项目级

Agent 直接生成并经过校验：

- 为什么值得关注；
- 真实问题与用户情境；
- 产品机制与差异；
- 业务价值和商业模式；
- 技术实现、AI 角色和技术栈；
- 可复用设计；
- 权衡、限制和未知。

### 聚合级

程序先生成 `Insight Candidate`：

- 指标、窗口、对照；
- 当前数量和占比；
- 变化和强度；
- 代表项目；
- 样本限制。

程序将当前周期观察、有实际幅度的比较、可发布趋势、候选、压缩矩阵、图表、代表项目、方法
版本和限制裁剪为 Macro Insight Job。聚合级 Agent 输出：

```text
macro-insight.json
metric-evidence-map.json
agent-run.json
```

最终 `macro-report.md` 由程序解析 Typed Reference 并确定性生成，LLM 不直接抄写正式数字。

宏观报告至少覆盖：

- 业务问题和产品方向变化；
- 商业模式和交付方式变化；
- 可能相关的社会与工作方式变化；
- 技术栈、架构与 AI 角色变化；
- 对独立开发者的意义；
- 反例、替代解释、样本限制和后续观察信号。

每项结论必须绑定指标和必要的代表项目。程序逐一核验报告中的数值、时间窗口和引用；公开宏观报告在首阶段还需要人工复核。日报数字摘要可以继续使用固定模板，周报、月报、季度报告和专题按数据版本或信号阈值触发聚合级 Agent。

## 10. 页面与阅读层级

一级产品域收敛为“总览、项目库、生态洞察、数据与方法”。Discover 的内容迁移为项目库精选；
Trends、Landscape 和 Reports 作为生态洞察的变化、关系和综合解释三个视角。完整页面、路由与迁移
规则见[产品信息架构](../product/information-architecture.md)。标签不作为孤立的主导航，而是贯穿
筛选、下钻和相关内容。

| 层级 | 内容 | 目标 |
|---|---|---|
| 快速理解 | 一句话结论、核心数字、解释边界 | 5—30 秒理解 |
| 深入分析 | 图表、比较、代表项目和替代解释 | 2—5 分钟探索 |
| 研究详情 | 统计对象、Evidence、方法与版本 | 复核、引用和信任 |

确定性 Presentation Compile 负责中文标签、模块清单、View Model、页面间引用和成果覆盖清单，不
调用 LLM，不重新计算统计。每类正式对象必须有主展示、深入展示或符合公开边界的研究入口；
coverage manifest 在缺少去向时阻断 Web Release。详细契约与分阶段实现见
[Web 数据成果呈现实施方案](../planning/web-presentation-implementation.md)。

## 11. 图表地图

| 分析问题 | 首选形式 | 关键约束 |
|---|---|---|
| 类别数量和排名 | 排序水平条形图 | 长标签左对齐，显示精确值 |
| 连续时间变化 | 折线图 | 默认至少 8–12 个时间点 |
| 多类别趋势 | 小多图 | 尺度一致，避免十几条线 |
| 构成变化 | 100% 堆叠条形图 | 分母明确，Top N + Other |
| 两维交叉 | 热力矩阵 | 显示单元格数和样本门槛 |
| 两期变化 | 点图、哑铃或发散条形 | 显示基线与百分点 |
| 项目查找 | 分析表格 | 服务查找，不替代总览图 |
| 数据质量 | KPI、条形图、质量漏斗 | 区分阻断、警告和覆盖 |
| 相似项目 | 局部关系图或邻居列表 | 只显示高置信度局部关系 |

不把 3D、Gauge、雷达图、双 Y 轴、彩虹色、超大力导向图和装饰动画作为核心表达。

每张图必须包含：描述性标题；时间、样本和口径副标题；必要的精确值；对应项目入口；数据版本、更新时间和限制。不能只靠 Hover 才能理解。

## 12. 视觉基线

目标是“现代编辑型数据产品”：

- 明亮、安静、清晰；
- 高信息密度但不拥挤；
- 以排版、位置、对比和直接标注建立层级；
- 近白与暖中性背景，深墨色文字；
- 单图优先单一蓝色根色，比较最多两种非中性色；
- 图表不使用渐变填充和装饰性背景；
- 状态同时使用文字、形状或线型，不只依赖颜色；
- 桌面和移动保持同一信息顺序。

所有页面先说明“本页回答什么问题”，长页提供带数量和解释的模块地图；每个关键结论按“结论、
解释、数据、证据、方法”分层。图标只帮助扫描并始终配文字，用户可见标签由版本化 Presentation
Label Registry 提供。视觉实现说明见[前端呈现与视觉框架](frontend-visual-framework.md)。

## 13. 日常运行

完整节奏、Agent 入口与恢复策略见[日常操作](../operations/日常操作.md)。

框架确认：

- 优先使用无参数的统一维护入口，由 Agent 根据当前进度补齐项目、统计、报告和线上版本；单步入口
  保留用于补跑、恢复、审核、上传和部署；
- 项目研究使用稳定 Worker Pool 滚动补位，一个 Worker 同时只处理一个 Run；
- 新增、实质变化和待复核优先；正式资产、来源指纹、活动 Job 与 Attempt 共同去重；
- `Finalize` 只校验和晋级；不在每个项目后重复 Compile、Web 构建、README、截图或发布；
- 聚合级 Agent 使用独立 Job、Prompt 和运行记录；幂等输入包含数据版本、报告类型、
  时间窗口、Prompt 和 Schema 版本；
- 自动生产循环当前暂停；GitHub Actions 只负责工程质量，ECS cron 只负责上游
  Raw / Normalized 同步。

## 14. 当前实现基线

已实现：

- Project Analysis 2.2 与 Macro Insight Pydantic / JSON Schema；项目级结果显式包含现实问题、
  需求来源、人类需要、技术问题、技术范畴、技术层级与技术栈事实/推断；
- 固定 revision 的四板面来源快照、解析、稳定身份和增量变化检测；
- 增量 Analysis Job、分析 Bundle 关系、Evidence 1.1 来源快照与摘录复现校验；
- approved、review、rejected、pending 四路分流；
- 运行状态机、可重试发布和来源基线推进；
- Agent Prompt 与运行手册；
- Research Analytics 2.0 的 Metric Registry、周/月周期、置信区间、两期比较、FDR、
  来源调整 GEE、敏感性、矩阵、候选和 Chart Dataset / Spec；
- 24 张 Canonical / Enriched / Metrics DuckDB + Parquet 关系表、不可变分析快照和
  15 项 SQL 对账；
- 分析输入指纹、过期分析状态和质量策略版本；
- 带校验和的不可变 serving bundle；
- MySQL 单 Database、逻辑表前缀、Macro Job / Report、版本化 Migration、幂等事务同步、
  轻量 Web Release 和运行审计已实现；
- Vue 真实数据页面、ECharts 6.1、排序条形图、带区间时间序列、效应量森林图、
  热力矩阵、数据表、CSV、组合筛选、分页与 URL 状态；
- Pytest、Vitest、Playwright、axe 与 CI 质量门槛；
- 已持续发布通过 Codex / ChatGPT GPT-5.6 最低模型门槛的正式真实分析；当前数量由
  README 与 `docs/planning/current-state.md` 的受控数据区块确定，不在设计文档复制；
- Macro Report 2.1 / Prompt 2.8、有界 Research Pack、Typed Reference、数字与措辞门禁、
  确定性 Markdown 和自动确定性验证；
- 当前周报、月报和长期趋势报告均已 validated 并通过 API 发布；现有 Web `Reports` 页面仍只展示
  `recent_analysis_digest`，尚未消费这三类 Macro Report；
- MySQL Migration 0005–0007、增量提交、轻量 Web Release、FastAPI 读写边界与 ECS 部署。

后续产品化：

- 按[Web 数据成果呈现实施方案](../planning/web-presentation-implementation.md)补齐 Macro 报告、
  项目商业模块、四域导航、趋势/图谱详情、词典和 coverage manifest；
- taxonomy 词表完整治理；
- Owner 明确恢复后的 Macro Insight 无人值守周期调度；
- ECS cron、日志轮转、失败告警与 RDS 备份恢复演练；
- 跨版本预置查询与更多指标的 SQL 双算迁移；
- 报告编辑、人工复核与 Taxonomy 治理界面；
- 在真实用户行为证明需要后，再扩展订阅、收藏和个性化。
