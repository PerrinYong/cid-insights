# 研究统计与 Macro Insight

> 当前契约：Research Analytics 2.0、Macro Report 2.0、Macro Prompt 2.4

本系统把“程序可复算的统计事实”和“LLM 的解释性判断”分开：Python 生成并冻结测量、比较、
趋势、矩阵和图表数据；`gpt-5.6-sol` 只读取有界研究包，生成带类型与引用的宏观结论；程序再
解析数字、校验证据并编译报告。

## 1. 统计口径

- 观察单位：通过质量门禁的项目级 Insight；每个项目权重为 1。
- 主时间轴：上游新增收录日期；ISO 周、自然月，时区 `Asia/Shanghai`。
- 当前未结束周期标记为 `partial`，不参与正式比较。
- 多标签维度允许一个项目进入多个类别；每个类别的分母仍是全部合格项目。
- `unknown` 保留在分母中，同时输出 `unknown_count`、coverage 和 known-only 敏感值。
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

GEE 只对样本、覆盖和实际变化幅度通过确定性预筛的候选执行。结果分为 `strong`、
`moderate`、`watch`、`insufficient`；确认性措辞必须同时满足效应量、FDR、方向一致性、来源调整
和开发者归一化敏感性门槛。

时间序列采用稀疏持久化：`period_populations` 保存每个周期的总体分母，
`observations` 保存 snapshot 与非零周期观察；缺失类别表示该周期计数为零。正式比较和趋势模型
在稀疏化前使用完整周期数据计算，因此压缩不改变统计结果。

## 3. 产物

`Compile` 一次生成同一版本的：

- Serving `analytics.json`；
- DuckDB `catalog.duckdb`；
- Canonical、Enriched、Metrics Parquet；
- Research Metric、Period Population、Comparison、Trend、Matrix、Chart Dataset / Spec；
- Web 可消费的 ECharts 数据契约。

真实 2,725 项目基线已验证：23 张 DuckDB 关系表、15 项对账全部通过。统计编译是周/月、
Macro 或发布边界操作，不进入每个项目 Insight 的热路径。

## 4. Macro Insight

```text
Compile
  → MacroPrepare
  → 有界 research-pack.json
  → MacroResearch (gpt-5.6-sol / medium / Standard)
  → validate-macro-insight
  → MacroFinalize
  → Owner MacroApprove
```

`MacroPrepare` 默认选择最近一个完整 ISO 周或完整自然月；`trend` 默认覆盖全部已完成自然月。
程序只把当前周期观察、有实际幅度的比较、可发布趋势、Top Insight Candidate、压缩矩阵、图表
说明和限制写入冻结研究包，避免让 Agent 读取全量 Serving。

每个 Claim 必须声明：

- `kind`：statistical observation、interpretation、hypothesis 或 implication；
- 业务、技术、社会或跨视角 perspective；
- Evidence Grade、替代解释和限制；
- Typed Reference，例如 `{{comparison:<id>:share_change_pp}}`。

LLM 不写最终数字、不重新计算指标。程序从冻结输入解析 Typed Reference，拒绝缺失引用、数字
漂移、无外部证据的因果措辞和证据等级不匹配的强结论，再确定性生成 Markdown。公开前必须由
Owner 审核，报告绑定精确 `analytics_run_id`、模型、推理强度、服务档位和 Prompt 版本。

## 5. Web 图表

前端使用 ECharts 6.1 的 tree-shakable 模块，消费 `ChartDataset + ChartSpec`，不在浏览器重算
统计口径。当前包含：排序条形图、带区间时间序列、效应量森林图和交叉热力矩阵。

完整 Research Analytics 保存在 Serving、DuckDB / Parquet 和 RDS；浏览器投影只保留当前页面
消费的图表、候选及其 Metric / Comparison / Trend 引用闭包，不传输原始观察表、全量关联规则或
全量相似度。当前真实基线的完整 `analytics.json` 为 46.94 MB，契约有效的浏览器投影为 3.60 MB。

每张图必须提供问题、时间/样本/口径、直接值、证据等级、限制、CSV、数据表和项目下钻。默认
SVG；高密度矩阵使用 Canvas。状态不能只依赖颜色，键盘和表格是正式替代路径。

## 6. 存储

- DuckDB / Parquet：本地可重建计算、SQL 查询和独立对账。
- RDS MySQL：`analytics_runs`、周期总体、指标定义/观察、比较、趋势、矩阵、Chart Dataset /
  Spec、报告 Claim 与 Typed Reference。
- Web Release：引用 Project Dataset、Analytics Run 和已审核报告，不把统计方法交给前端。

Migration 为 `0005_research_analytics_v2.sql`。未来迁移 PostgreSQL 时保留领域契约和 Store 边界，
不在当前阶段维护第二套数据库实现。

## 7. 操作

```powershell
.\scripts\cid-insights.ps1 -Phase Compile
.\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType weekly
.\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType monthly
.\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType trend
.\scripts\cid-insights.ps1 -Phase MacroResearch -RunId <macro-job-id>
.\scripts\cid-insights.ps1 -Phase MacroFinalize -RunId <macro-job-id>
.\scripts\cid-insights.ps1 -Phase MacroApprove -RunId <report-id> -Reviewer <name>
```

命令、Agent 入口和恢复规则见[日常操作](../operations/日常操作.md)。
