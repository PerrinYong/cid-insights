# 研究统计与 Macro Insight

> 当前契约：Research Analytics 2.0、Metric Registry 2026.2、统计方法 2.1、Macro Report 2.1、Macro Prompt 2.8

本系统把“程序可复算的统计事实”和“LLM 的解释性判断”分开：Python 生成并冻结测量、比较、
趋势、矩阵和图表数据；`gpt-6.3-astra` 只读取有界研究包，生成带类型与引用的宏观结论；程序再
解析数字、校验证据并编译报告。

这也是宏观与趋势任务的默认工程分工：确定性的第一阶段全部交给程序，LLM 只承担必须依赖自然
语言理解和推理的解释阶段。Main Agent 负责编写/迭代统计程序和 Prompt、监督运行、审读 Pilot 或
正式报告，而不手算指标或逐步驱动重复计算。程序可以验证数值、方向和引用，却不能自动判断文本
是否真正形成了具体、有意义的结论。

实现的单一事实源：

| 内容 | 位置 |
| --- | --- |
| Metric Registry 与统计默认值 | `config/analytics/metrics.json` |
| 时间、统计、编译与图表逻辑 | `pipeline/src/cid_insights/research_analytics/` |
| Research / Macro 数据契约 | `pipeline/src/cid_insights/contracts/` |
| Macro 研究方法 | `prompts/macro-insight.md` |
| 控制面步骤 | `scripts/control-steps.json` |
| RDS 持久化 | `apps/api/src/cid_insights_api/database/migrations/0005_research_analytics_v2.sql`、`0006_research_measurement_contract.sql` |
| Web 图表适配 | `apps/web/src/charts/research-chart.ts` |

文档解释这些契约，不作为运行时输入；任何方法或版本变更都必须先修改上述
实现资产及其测试，再同步本文。

## 1. 统计口径

- 观察单位：通过质量门禁的项目级 Insight；每个项目权重为 1。
- 主时间轴：上游新增收录日期；ISO 周、自然月，时区 `Asia/Shanghai`。
- 当前未结束周期标记为 `partial`，不参与正式比较。
- 多标签维度允许一个项目进入多个类别；每个类别的分母仍是全部合格项目。
- `unknown` 保留在分母中，同时输出 `unknown_count`、coverage 和 known-only 敏感值。
- 每个 MetricDefinition 显式保存指标语义、分子、分母、单位、时间粒度、缺失值策略、允许维度、
  最小样本量和最大区间宽度；不能只依赖指标名称解释口径。
- 每个 ISO 周和自然月，包括零项目周期，都保存总体项目数、合格分析数、分析覆盖率、开发者数、
  重复开发者占比、来源板面构成和项目 ID；周期计数必须与总体对账。
- 指标定义由 `config/analytics/metrics.json` 版本化；Analytics Run 绑定来源、项目 Insight、
  Taxonomy、Metric Registry、统计方法、质量门槛和代码指纹。

时间变化只说明“上游新增收录样本的构成变化”，不代表项目发布日期、完整市场规模、市场份额
或商业成功率。

## 2. 程序分析

| 问题 | 方法 |
| --- | --- |
| 数量与构成 | count、all-project share、Wilson 95% CI |
| 两期变化 | 绝对数量、百分点、相对变化、Newcombe 差值区间、score test |
| 多重检验 | Benjamini–Hochberg FDR |
| 时间趋势 | 按开发者聚类的二项 GEE，来源板面调整 |
| 鲁棒性 | Theil–Sen、未调整模型、开发者归一化敏感性 |
| 交叉关系 | count、行/列分母、support、lift；关联不解释为因果 |
| 平滑观察 | 周度 4/8/12/52 周、月度 3/6/12 月尾随窗口；只汇总完整周期 |

GEE 只对样本、覆盖、区间精度和实际变化幅度通过确定性预筛的候选执行。结果分为 `strong`、
`moderate`、`watch`、`insufficient`；确认性措辞必须同时满足效应量、FDR、方向一致性、来源调整
和开发者归一化敏感性门槛。

时间序列采用稀疏持久化：`period_populations` 保存每个周期的完整总体与覆盖信息，
`observations` 保存 snapshot 与非零周期观察，`rolling_windows` 保存预先计算的尾随窗口；缺失类别
表示该周期计数为零。正式比较和趋势模型
在稀疏化前使用完整周期数据计算，因此压缩不改变统计结果。

## 3. 产物

`Compile` 一次生成同一版本的：

- Serving `analytics.json`；
- DuckDB `catalog.duckdb`；
- Canonical、Enriched、Metrics Parquet；
- Research Metric、Period Population、Rolling Window、Comparison、Trend、Matrix、Chart Dataset / Spec；
- Web 可消费的 ECharts 数据契约。

当前 2,788 项目基线已验证：24 张 DuckDB 关系表、15 项对账全部通过。统计编译是周/月、
Macro 或发布边界操作，不进入每个项目 Insight 的热路径。

## 4. Macro Insight

```text
Compile
  → MacroPrepare
  → 有界 research-pack.json
  → MacroResearch (gpt-6.3-astra / medium / Standard)
  → validate-macro-insight
  → MacroFinalize
  → validated Report
```

`MacroPrepare` 默认选择最近一个完整 ISO 周或完整自然月；`trend` 默认覆盖全部已完成自然月。
程序只把当前周期观察、滚动窗口、有实际幅度的比较、可发布趋势、Top Insight Candidate、压缩矩阵、图表
说明和限制写入冻结研究包，避免让 Agent 读取全量 Serving。

每个 Claim 必须声明：

- `kind`：statistical observation、interpretation、hypothesis 或 implication；
- 业务、技术、社会或跨视角 perspective；
- Evidence Grade、替代解释和限制；
- Typed Reference，例如 `{{comparison:<id>:share_change_pp}}`。

每个 Claim 还必须形成真实结论：明确具体维度或群体、观察/变化内容、周期或比较窗口，以及这项
证据在业务、技术、社会或跨视角上的含义。Typed Reference 只保证数字正确，不能把“相关指标
呈现变化”“该趋势值得关注”之类的模板句变成有效洞察。删除指标 ID 和数字后仍可套用于任意
指标的句子视为低信息量失败；研究包无法支持具体结论时应省略该 Claim，而不是填充空泛叙述。

LLM 不写最终数字、不重新计算指标。程序从冻结输入解析 Metric、Rolling Window、Comparison、
Trend、Matrix 和 Chart Typed Reference，拒绝缺失引用、数字漂移、无外部证据的因果措辞和
证据等级不匹配的强结论，再确定性生成 Markdown。Agent 输出固定为
`validation_status=pending_validation`；`MacroFinalize` 通过全部门禁后写入
`validation_status=validated` 候选并原子替换同一报告范围的 current。报告绑定精确
`analytics_run_id`、模型、推理强度、服务档位
和 Prompt 版本。系统性问题通过统计方法、Prompt、Schema 或 validator 修复，不以人工签字绕过。

## 5. Web 图表

前端使用 ECharts 6.1 的 tree-shakable 模块，消费 `ChartDataset + ChartSpec`，不在浏览器重算
统计口径。当前包含：排序条形图、带程序计算置信区间的时间序列、带差值区间的效应量森林图、
来源活动图和交叉热力矩阵。ChartSpec 显式携带方法、分母、时间口径、Taxonomy / Registry /
统计方法版本和限制；图表点击只使用预编译 `project_ids` 下钻，不在浏览器反推项目集合。

完整 Research Analytics 保存在 Serving、DuckDB / Parquet 和 RDS；浏览器投影只保留当前页面
消费的图表、候选及其 Metric / Comparison / Trend 引用闭包，不传输原始观察表、全量关联规则或
全量相似度。当前真实基线的完整 `analytics.json` 为 57.66 MiB，契约有效的浏览器投影为
7.49 MiB；投影增长来自预计算滚动窗口和图表下钻项目 ID，而不是把统计移到浏览器。

每张图必须提供问题、时间/样本/口径、直接值、证据等级、限制、CSV、数据表和项目下钻。默认
SVG；高密度矩阵使用 Canvas。状态不能只依赖颜色，键盘和表格是正式替代路径。

## 6. 存储

- DuckDB / Parquet：本地可重建计算、SQL 查询和独立对账。
- RDS MySQL：`analytics_runs`、周期总体、指标定义/观察、比较、趋势、矩阵、Chart Dataset /
  Spec、报告 Claim 与 Typed Reference。
- Web Release：引用 Project Dataset、Analytics Run 和已验证报告，不把统计方法交给前端。

Analytics Migration 为 `0005_research_analytics_v2.sql` 和
`0006_research_measurement_contract.sql`；Macro 验证状态由
`0007_automatic_macro_validation.sql` 迁移。未来迁移 PostgreSQL 时保留领域契约和 Store
边界，不在当前阶段维护第二套数据库实现。

## 7. 分阶段边界

当前实现对应方案 Phase 1–4：正式测量契约、统计推断、图表契约和 Macro Insight V2 已进入主
链路。以下能力按方案保留为后续阶段，不以占位实现冒充完成：

- Phase 5：统计模拟校准、Macro Gold Set / Eval、研究图表视觉回归、Taxonomy Bridge 与历史
  Restatement；在 Bridge 建立前，需求来源、隐私和技术事实/推断仍保留为项目级证据，不把自由文本
  强行聚合成伪精确指标。
- Phase 6：Change Point、长期演化分析、外部 Context Pack 和更完整的专题研究工作流。

任何上述能力进入正式链路时，都必须先版本化 Schema、Registry / Taxonomy、方法、迁移、测试和
历史可比性策略。

## 8. 操作

```powershell
.\scripts\cid-insights.ps1 -Phase Compile
.\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType weekly
.\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType monthly
.\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType trend
.\scripts\cid-insights.ps1 -Phase MacroResearch -RunId <macro-job-id>
.\scripts\cid-insights.ps1 -Phase MacroFinalize -RunId <macro-job-id>
```

命令、Agent 入口和恢复规则见[日常操作](../operations/日常操作.md)。
