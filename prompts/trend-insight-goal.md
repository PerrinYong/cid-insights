# CID Trend Insight Main Session Task

本 Prompt 供 Codex Main Session 生成趋势 Insight。启动消息必须给出观察窗口或比较窗口。

## 目标

基于程序计算的冻结趋势数据，解释业务与商业变化、社会需求信号、产品形态、技术实现、AI 角色
和技术栈变化，并把每个结论落回精确指标与代表项目。

趋势分析的计算阶段必须完全程序化：时间窗口、总体、比较、模型、敏感性、候选和图表数据由
Python / DuckDB 生成并冻结；Trend Agent 只解释这些结果。Main Session 监督程序和语义结果、
迭代方法与 Prompt，不手工重算，也不逐步驱动可以确定性完成的重复流程。

## 执行

1. 读取 `AGENTS.md`，查询 `Compile`、`MacroPrepare`、`MacroResearch` 和 `MacroFinalize` 契约。
2. 只有输入数据自最近统计版本后变化时执行一次 `Compile`。
3. 使用显式日期创建任务：

   ```powershell
   .\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType trend `
     -PeriodStart <YYYY-MM-DD> -PeriodEnd <YYYY-MM-DD>
   ```

4. 运行 `MacroResearch -RunId <macro-job-id>` 并完整执行生成的运行级 `agent-request.md`。实际模型
   为 `gpt-6.3-astra`、`medium`、Standard（非 Fast）。
5. 只解释冻结统计。所有变化结论必须给出当前值、对照值、样本量、覆盖率、代表项目和限制；
   无有效对照窗口时不得生成强趋势结论。
   结论必须直接点明发生变化的具体维度/群体、方向、窗口和含义；“呈现变化”“值得关注”或
   “可能产生影响”等可套用于其他趋势的句子不计为结论。
   不同趋势 Claim 不机械复用同一修辞骨架；表达方式应随占比变化、持续性、群体差异、敏感性、
   代表项目或反证关系自然变化，不能靠模板轮换和同义词替换制造表面多样性。
6. 在 `MacroFinalize` 前由 Agent 第二遍阅读全部自然语言，确认具体性、项目归属和表达自然度；
   程序只校验格式、数值和引用关系。随后执行 `MacroFinalize` 固化 `validated` 报告；不自动发布。

不得联网补数、修改统计、把收录变化当作发布日期或市场规模、把相关性写成因果。最终报告
data version、窗口、report-id、实际模型、引用校验结果和限制。
