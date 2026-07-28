# Changelog

本项目使用清晰、可审计的变更记录。尚未发布的改动放在 `Unreleased`。

## Unreleased

### Framework

- 将 V1.1 数据聚合、Agent 分析与结果呈现设计设为实施基线。
- 建立 `apps/pipeline`，包含 Analysis Job、Project Analysis 2.0、Evidence、Agent Run 和 Bundle 校验。
- 建立每日运行状态机、幂等运行目录、版本化来源、taxonomy、质量、Prompt 与日程配置。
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
- 增加独立于 Agent 自报结果的项目内容一致性门槛：程序校验 Markdown 固定章节、
  项目标题、Markdown/JSON 一句话一致性，并从声明与 Evidence 重新计算证据覆盖率；
  同一门槛同时用于 Agent 的 `validate-bundle` 自检和正式 review 分流。
- 将 21 个已人工审阅的正式分析资产纳入长期内容质量回归集，防止 Prompt、Schema
  或质量规则变更静默破坏既有内容。
- 完成第二次独立真实日常运行：同一上游 revision 产生 0 个内容变化和 0 个重复
  Agent 任务，链接健康增量覆盖由 100 个扩展到 200 个项目，并完成原子发布。
- 区分链接健康累计确认失效数与本次新增确认数，修正数据健康页“已确认失效链接”
  语义，并加入跨三次运行的连续失败/累计确认回归。
- 将 serving 生成器版本明确纳入数据版本指纹并升级至 1.9；新增回归证明相同数据在
  生成语义升级后产生新版本，避免错误复用旧发布。

### Web

- 建立 Vue 3 + TypeScript + Vite + Apache ECharts 新应用。
- 实现 Overview、Discover、Projects、Project、Trends、Landscape、Reports 与 Methodology 视觉框架。
- 建立现代编辑型数据产品令牌、SVG 图表、ARIA 基础、响应式与状态语义。
- 接入 2,717 个真实上游项目、确定性概览指标和 21 个审核分析。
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

### Architecture

- 正式以“Agent 负责理解，程序负责计算”替代 DeepSeek 逐项目批量标签。
- 从当前工作树移除旧 Python / DeepSeek / CSV / Chart.js / Express 原型，历史仍可通过 Git 追溯。
- 用 Vue 3、Vite 与 ECharts 替代文档阶段暂定的 Next.js 与 Observable Plot。
- 保持静态优先、DuckDB + Parquet、Pydantic 与版本化 serving bundle 方向。
- 将契约模型与契约文件操作收敛到 `cid_insights.contracts`，移除含糊且无独立实现的 `services` 层。
- 明确前端图表注册、serving 适配、分析状态和展示类型的模块名称与归属。

### Maintenance

- 修正过宽的 `lib/` 忽略规则，确保前端必要源码进入版本控制。
- 删除重复字体、占位编辑器规则以及旧原型操作说明。
- 清理可重建的依赖目录、构建输出和 Python/测试缓存。
- 删除已被当前指针替代的旧浏览器 serving 数据版本，只保留当前可发布版本。

### Documentation

- 新增 V1.1 数据聚合、分析与结果呈现设计。
- 新增前端视觉框架、ADR-0005 和 ADR-0006。
- 对齐系统架构、技术栈、数据模型、内容运营、路线图、当前状态与文档导航。

### Not included

- 尚未实现大规模历史项目研究或生产托管。
- 尚未实现 DuckDB / Parquet 持久分析表、周期性周报/月报/专题和图形化人工复核界面。
