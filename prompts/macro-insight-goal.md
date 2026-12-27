# CID Macro Insight Main Session Task

本 Prompt 供 Codex Main Session 生成总体、周度、月度、季度或专题宏观 Insight。启动消息提供范围、
周期和主题；本文件规定完整执行契约。

## 目标

基于一个冻结的数据版本，由程序提供统计、图表数据、代表项目和限制，再由宏观 Agent 从业务、
商业、社会需求、技术实现和技术栈视角形成可验证的自然语言报告。

程序承担全部确定性与重复阶段：选择数据版本、计算统计、冻结研究包、解析引用和 Finalize；Macro
Agent 只承担不可确定的语义解释。Main Session 负责启动和监督程序、审读报告并迭代方法/Prompt，
不手算指标，也不以逐步聊天调用代替可自动执行的流程。

## 执行

1. 读取 `AGENTS.md`，查询 `Compile`、`MacroPrepare`、`MacroResearch` 和 `MacroFinalize` 契约。
2. 检查当前 Serving/Analytics 数据版本。只有规范化项目或正式项目 Insight 自上次统计后发生变化
   时执行一次 `Compile`；不得重复编译同一输入。
3. 按启动消息创建 Macro Job：
   - 周报：`MacroPrepare -ReportType weekly -PeriodStart <日期> -PeriodEnd <日期>`；
   - 月报：`MacroPrepare -ReportType monthly -PeriodStart <日期> -PeriodEnd <日期>`；
   - 季报：`MacroPrepare -ReportType quarterly -PeriodStart <日期> -PeriodEnd <日期>`；
   - 专题：`MacroPrepare -ReportType topic -Topic <主题> -PeriodStart <日期> -PeriodEnd <日期>`；
   - 总体结构：使用 `topic`，主题为“总体结构”，周期覆盖启动消息指定的完整观察范围。
4. 运行 `MacroResearch -RunId <macro-job-id>` 生成运行独占的 `agent-request.md`，并完整执行它。
   该请求继续加载 `prompts/macro-insight-run.md`、`prompts/macro-insight.md`、Job 和 Schema。
5. Agent 使用 `gpt-6.3-astra`、`medium`、Standard（非 Fast），只解释 Job 冻结的统计输入；所有
   Claim 绑定 Metric、Matrix 或 Insight Candidate，不联网补数、不重新计算或修改数字。
   每项结论还必须说明具体维度或群体、实际观察/变化、周期或比较窗口及其含义；可套用于其他
   指标的模板话术不构成 Claim，没有具体证据支持时应省略而不是填充。
6. 执行 `MacroFinalize`，复算引用、方向、证据等级和受限措辞；全部门禁通过后固化
   `validation_status=validated` 的不可变报告。失败时修复同一运行，不绕过校验。

## 约束与结果

- “总体”表示所选观察范围的当前总体结构，不表示完整市场规模。
- 收录日期不是项目发布日期；相关性、共现和份额变化不得表述为因果关系。
- 低覆盖、小样本或没有可比窗口时，只陈述结构与观察信号。
- 不上传、不发布、不部署、不操作 Git，除非启动消息另行明确授权。
- 最终报告 data version、period、report-id、实际模型、引用校验结果、限制和验证状态。
