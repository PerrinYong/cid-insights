# 数据聚合、分析与结果呈现设计

> 版本：V1.1<br>
> 日期：2026-07-29<br>
> 状态：已接受，并已建立工程框架<br>
> 替代：基于 DeepSeek 的逐项目批量标签与自由报告方案

## 1. 决策摘要

CID Insights 采用：

> Agent 驱动内容生产，程序驱动数据分析，产品驱动价值呈现。

每天由 Codex / ChatGPT 研究新增或实质变化项目，读取上游记录、官网、官方 GitHub、文档等公开证据，输出固定格式项目分析资产。确定性程序负责变化检测、Schema 校验、证据解析、合并、指标、趋势、报告数据和发布。

旧 `step3_analyze` 及其 DeepSeek 逐项目标签结果只作历史参考，不再进入目标主链路。

### 资产与发布边界

- 私有仓库 `PerrinYong/cid-insights` 保存完整生产实现和分析资产；
- 发布程序从正式资产生成公开 Web 数据投影；
- Web 产品在 Project Owner 个人博客子域名呈现；
- 公开仓库 `PerrinYong/chinese-independent-developer-insights` 只发布成果摘要和网站入口；
- 周报、公众号和其他自媒体内容从已审核的数据版本生成。

## 2. 三层系统

### Agent 内容生产

输出：

- 项目事实与来源；
- 用户、情境、问题和 Job To Be Done；
- 产品形态、能力和工作流；
- 差异、权衡、限制与可借鉴点；
- 事实、推断和编辑解释；
- 受控 taxonomy 标注；
- 证据覆盖、置信度和复核原因。

### 程序分析

负责：

- 项目身份、来源变化和任务清单；
- JSON Schema、证据、taxonomy 与质量校验；
- 不可变分析版本和复核队列；
- DuckDB 聚合、趋势、共现和相似度；
- Metric Snapshot、Insight Candidate 与 serving bundle；
- 将通过校验的四层数据同步到阿里云 RDS PostgreSQL。

### 产品呈现

页面围绕三个能力组织：

| 能力 | 用户问题 |
|---|---|
| 观察 | 最近新增什么，什么值得关注 |
| 探索 | 哪些项目解决相似问题，采用不同机制 |
| 洞察 | 项目共同反映什么需求、模式和技术变化 |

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
DuckDB metrics + insight candidates
    ↓
versioned serving bundle
    ↓
RDS PostgreSQL production persistence
    ↓
Vue product + reports
```

## 4. Agent 与程序的边界

| Agent | 程序 |
|---|---|
| 阅读和综合公开资料 | 发现新增与变化 |
| 理解问题、用户与机制 | 稳定 ID、去重与版本 |
| 形成项目级解释 | Schema 与证据校验 |
| 标注不确定性 | 精确计数、比例、窗口 |
| 提议 taxonomy 新词 | 聚合、排序与图表数据 |
| 生成项目级可读内容 | 报告模板与 serving bundle |

Agent 不计算全局指标，不直接更新生产数据，不修改 taxonomy，不发布。程序不通过关键词规则冒充产品理解。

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

### 变化

```text
recent_count
previous_count
recent_share
previous_share
absolute_change
share_change
growth_ratio
rolling_average
```

默认同时展示数量、占比、对照和样本。收录日期只代表进入上游列表的时间，不代表项目发布日期。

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
- 可复用设计；
- 权衡、限制和未知。

### 聚合级

程序先生成 `Insight Candidate`：

- 指标、窗口、对照；
- 当前数量和占比；
- 变化和强度；
- 代表项目；
- 样本限制。

日报和周报默认由固定模板组装。月报与专题可以安排 Agent 编辑，但输入只包含已计算指标、已审核项目分析、明确结构和限制；Agent 不重新计算数字。

## 10. 页面与阅读层级

```text
Overview
Discover
Projects
Project
Trends
Landscape
Reports
Methodology
```

标签不作为孤立的主导航，而是贯穿筛选、下钻和相关内容。

| 层级 | 内容 | 目标 |
|---|---|---|
| L0 | 一句话结论、核心数字 | 5 秒理解 |
| L1 | 图表、变化与比较 | 30 秒验证 |
| L2 | 代表项目与分析内容 | 2–5 分钟探索 |
| L3 | 原始证据、方法与版本 | 复核与信任 |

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

视觉实现说明见[前端视觉框架](frontend-visual-framework.md)。

## 13. 日常运行

完整节奏、Scheduled task 边界与恢复策略见
[每日内容生产运行手册](../operations/daily-production-runbook.md)。

框架确认：

- 本地 Codex / ChatGPT Scheduled task 可以研究项目文件，但机器和应用必须保持运行；
- 云端 Scheduled task 不能直接访问本机目录；
- 初期使用独立任务和隔离 worktree；
- 每个日常循环共享最多 8 个项目的研究额度：新增与实质变化优先，剩余额度才用于人工
  复核或历史回填；
- 日常来源运行与维护运行分别巡检；维护积压不阻塞上游同步，人工复核优先于普通回填；
- 覆盖计算必须应用当前 Agent / 模型来源策略，旧模型资产和隔离资产不计入正式覆盖；
- 在启用无人值守前手动测试 Prompt 并审核最初几次运行；
- GitHub Actions 负责代码和契约质量，不冒充本地研究 Agent。

## 14. 当前实现边界

已实现：

- 新工程目录；
- Pydantic 分析契约与 JSON Schema；
- 固定 revision 的四板面来源快照、解析、稳定身份和增量变化检测；
- 增量 Analysis Job、分析 Bundle 关系、Evidence 1.1 来源快照与摘录复现校验；
- approved、review、rejected、pending 四路分流；
- 每日运行状态机、可重试发布和来源基线推进；
- Agent Prompt 与运行手册；
- 基础指标、交叉矩阵、关联规则、可解释相似度和洞察候选；
- 16 张 Canonical / Enriched / Metrics DuckDB + Parquet 关系表、不可变分析快照和
  跨项目、开发者、声明、证据、矩阵、趋势窗口与报告的 SQL 对账；
- 分析输入指纹、过期分析状态和质量策略版本；
- 带校验和的不可变 serving bundle；
- 阿里云 RDS PostgreSQL 五 Schema、版本化 Migration、幂等事务同步和运行审计；
- Vue 真实数据页面、ECharts 图表、组合筛选、分页与 URL 状态；
- 趋势候选按维度分组的两期占比点线比较、完整分子分母、集中限制说明与代表项目下钻；
- Pytest、Vitest、Playwright、axe 与 CI 质量门槛；
- 已持续发布通过 Codex / ChatGPT GPT-5.6 最低模型门槛的正式真实分析；当前数量由
  README 与 `docs/planning/current-state.md` 的受控数据区块确定，不在设计文档复制；
- 可按收录日期限定范围、优先覆盖不同开发者的稳定样本回填，以及要求两期分别达到
  n≥10 和 10% 分析覆盖率的趋势发布门槛。
- 模型策略感知的覆盖巡检、日常与维护双队列选择，以及使用每日剩余研究额度的持续回填。

后续实现：

- taxonomy 词表完整治理；
- RDS 生产实例、VPC、白名单、TLS、密钥和首次真实同步验收；
- 跨版本预置查询与更多指标的 SQL 双算迁移；
- 批量历史分析、历史 Evidence 1.0 快照迁移和二次语义校验；
- 生产部署、报告和人工复核界面。
