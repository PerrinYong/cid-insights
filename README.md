# Chinese Independent Developer Insights

> 中文名称：中国独立开发者洞察<br>
> 项目简称：CID Insights<br>
> 当前阶段：V1.1 工程、日常运行与前端视觉框架<br>
> 定位基线：2026-07-28 · 实施方案：2026-07-29

**把中国独立开发者项目列表，转化为可追踪、可比较、可用于行动的产品与技术洞察。**

CID Insights 基于公开的中国独立开发者项目资料，通过结构化处理、Agent 研究、确定性统计和现代数据可视化，帮助开发者理解项目解决的问题、服务的用户、产品机制和技术方向。

本项目与 [`1c7/chinese-independent-developer`](https://github.com/1c7/chinese-independent-developer) 不存在隶属、授权、官方合作或品牌从属关系。

## 当前架构

```text
上游公开项目
    ↓
程序同步、解析、身份与变化检测
    ↓
Codex / ChatGPT 定时研究新增或变化项目
    ↓
固定 Schema 项目分析 + 证据 + 运行记录
    ↓
程序校验、复核、聚合、统计和趋势
    ↓
版本化 serving bundle
    ↓
Vue 数据产品与日报、周报、月报、专题
```

核心原则：

- Agent 负责理解，程序负责计算；
- 只研究新增、实质变化和待复核项目；
- 事实、代码证据、结构化提取、分析推断和编辑洞察分离；
- Agent 不直接修改正式数据、指标、taxonomy 或前端；
- 页面从结论进入图表、代表项目、证据与方法；
- 收录样本不被包装成完整市场或成功预测。

完整方案见[数据聚合、分析与结果呈现设计](docs/design/data-aggregation-analysis-presentation.md)。

<!-- cid-insights:summary:start -->
## 当前公开数据摘要

> 本区块由当前已校验 Serving 版本确定性生成；数字来自程序计算，不由 ChatGPT 自由撰写。

| 指标 | 当前结果 | 口径 |
| --- | ---: | --- |
| 正式项目 / 开发者 | 2,715 / 1,631 | 规范化并完成项目身份去重 |
| 最近 30 天收录 | 312 | 上游收录日期，不是项目发布日期 |
| 正式分析覆盖 | 35 / 2,715（1.3%） | 仅统计通过质量审查且输入仍然新鲜的分析 |
| 声明证据覆盖 | 161 / 161（100.0%） | 90 条 Evidence 记录 |
| 可追溯人工复核 | 0 / 35（0.0%） | 只统计随正式分析保存的 Review Resolution |
| 链接检查覆盖 | 1,000 / 2,715（36.8%） | 已检查链接中 789 / 1,000 可达（78.9%） |
| 达到门槛的变化候选 | 0 | 同时披露两期基数、占比、覆盖率和样本限制 |
| 已校验发布版本 | 8 | 版本历史描述数据资产成熟度，不是生态趋势 |

**近期审核样本：** 当前发布版本中，最近完成证据审核的 12 个项目覆盖 7 个主领域，其中 4 个项目以 AI 为核心能力或采用 Agentic 工作流。以下内容只描述已审核样本，不代表完整生态分布。

数据版本 `data-84868fe201647423ad4e` · 来源 revision `a9658bae` · Taxonomy `2026.1` · 质量策略 `1.2` · 生成时间 `2026-07-29T06:27:34Z`

**解释边界：** 收录日期表示项目进入上游列表的日期，不是项目发布日期。
<!-- cid-insights:summary:end -->

## 已建立的框架

### 数据与 Agent 契约

- `apps/pipeline/`：来源快照、Markdown 解析、可撤销身份决策、变化检测、Analysis Job、
  有界链接健康检查、Pydantic 契约、证据与 taxonomy 质量审查、四路任务分流、
  确定性分析、DuckDB / Parquet 分析快照、每日运行状态机和恢复巡检；
- 正式 Insight 只接受 Codex / ChatGPT 使用 GPT-5.6 或后续模型生成的结果；每份结果
  保留并公开 Agent、LLM 模型、Prompt、Schema、Taxonomy 和分析时间；
- `packages/contracts/schema/`：从 Pydantic 导出的 JSON Schema；
- `config/`：来源、taxonomy、质量门槛、Prompt 与日程；
- `automation/`：Codex / ChatGPT Scheduled task 提示词和运行手册；
- `tests/fixtures/analysis-bundle/`：明确标注的合成分析样本。

### 前端视觉

- `apps/web/`：Vue 3 + TypeScript + Vite + Apache ECharts；
- Overview、Discover、Projects、Project、Trends、Landscape、Reports、Methodology；
- 项目卡片和详情页公开执行 Agent / LLM 模型，结论可追溯到版本化 Agent Run；
- 现代编辑型数据产品视觉令牌；
- 版本化真实上游数据、确定性指标和通过审核的项目分析；
- SVG 图表、ARIA、桌面与移动端响应式和证据状态；
- 项目名称、开发者、描述性使用场景与标签的全文搜索，四种稳定排序、分页和可复制
  URL 状态；
- 分析状态、领域、用户、Job To Be Done、产品形态、AI 角色、项目状态、来源板面、
  交付方式、核心能力和明确技术组合筛选；
- 用户 × 任务等交叉矩阵、关联规则、可解释相似度和洞察候选；
- 达到审核样本门槛后自动生成的确定性项目观察报告；
- 首页直接呈现达到样本门槛的图谱单元和项目观察，并可下钻到对应项目；
- 图表提供不依赖 Hover 的数据表和安全 CSV 下载，项目浏览可导出包含描述性使用
  场景的当前筛选结果；
- Agent 模型、Prompt、记录耗时、来源数和声明证据覆盖率生产健康页；
- 5 个不可变发布快照的生产资产版本比较，明确区分数据成熟度与生态趋势；
- Playwright + axe 的核心路由浏览器回归。

2025 年 Python / DeepSeek / CSV / Chart.js 原型已经从当前工作树移除。需要历史审计时使用 Git 历史；旧分析结果不再是目标主数据源。

## 本地验证

目标 Python 为 3.12+，Node.js 为 24 LTS。

```powershell
uv sync --extra dev --locked
uv run python -m cid_insights export-schemas
uv run python -m cid_insights render-readme-summary --check
uv run python -m cid_insights validate-bundle --directory tests/fixtures/analysis-bundle
uv run pytest
```

```powershell
cd apps/web
npm ci
npm run test
npm run build
npm run dev
```

验证 GitHub Pages 仓库子路径与直接访问嵌套路由：

```powershell
cd apps/web
$env:VITE_BASE_PATH = "/chinese-independent-developer-insights/"
npm run build:pages
npm run test:pages
Remove-Item Env:VITE_BASE_PATH
```

创建不含业务结果的本地运行目录：

```powershell
$env:PYTHONPATH = "apps/pipeline/src"
python -m cid_insights inspect-runs --active-only
python -m cid_insights scaffold-run --run-id local-demo
```

`inspect-runs` 是自动任务和维护者共用的只读恢复入口。它对照 `run-state.json` 与真实
任务目录，区分日常运行和历史回填，并给出 `research`、`process`、`review`、
`publish` 或 `repair` 建议；存在多条未完成日常运行或状态损坏时不会建议创建新运行。

首次接入现有上游时，先建立增量基线，避免把全部历史记录误排为新增任务：

```powershell
python -m cid_insights bootstrap-baseline
```

从真实上游准备一次可审计运行：

```powershell
python -m cid_insights prepare-run `
  --run-id 2026-07-29 `
  --sources config/sources/sources.json `
  --baseline data/current/source-snapshot.json
```

首次建立基线时省略 `--baseline`。程序保存 Git revision、原始文件及 SHA-256，
解析四个来源板面，输出质量问题与变化事件，并且只为新增或实质变化项目创建
Analysis Job。`--local-repository` 可用于固定本地 checkout 的复现与测试。

研究任务完成后执行确定性审核与原子发布：

```powershell
python -m cid_insights process-run --run-directory data/runs/2026-07-29
python -m cid_insights publish-run --run-directory data/runs/2026-07-29
```

历史覆盖采用有界回填，不与每日新增任务混在一起：

```powershell
python -m cid_insights prepare-backfill `
  --run-id backfill-2026-07-29-01 `
  --limit 5 `
  --collected-from 2026-01-31 `
  --collected-through 2026-04-30 `
  --selection-strategy stable_sample
```

时间边界使用上游收录日期而非项目发布日期。`stable_sample` 以稳定项目身份排序并优先
覆盖不同开发者，降低“最近项目”或单一开发者集中进入样本的选择偏差；它不等同于
随机抽样，也不能单独证明样本具有全量代表性。

当质量门禁要求人工复核或拒绝可返修的任务时，维护者修改并确认任务产物后，用
`resume-review` 记录复核原因并返回确定性校验；不能直接绕过门禁。

`publish-run` 只晋级通过审核的 Analysis Artifact，生成带校验和的不可变 serving
版本与 `data/analytical/{data_version}` DuckDB / Parquet 快照，执行 SQL 对账后发布
浏览器所需的最小数据集，最后才推进下一次增量比较使用的来源基线。维护者也可以
对已有 serving 单独执行：

```powershell
py -3.12 -m cid_insights build-analytical `
  --serving-manifest data/serving/<data_version>/manifest.json
```

分析快照包含可直接查询的 `catalog.duckdb`、Canonical / Enriched / Metrics Parquet
关系和逐文件校验和；详细表结构与查询方式见
[分析快照说明](docs/data/analytical-snapshot.md)。

## 当前边界

当前已经完成首个真实纵向闭环，但尚未接入：

- 大规模历史项目研究；
- 完整 taxonomy、图形化人工复核界面和历史分析的来源网页快照迁移；
- DuckDB 跨版本专题查询和更多指标 SQL 化；方法页已经提供生产资产版本比较；
- 周报、月报、专题与分享；
- SEO 预渲染、canonical 和 sitemap；
- GitHub Pages 发布框架已完成并通过仓库子路径与 404 深链回归，但当前仓库尚未在
  Settings 中启用 Pages，因此没有对外生产地址。

本地 Codex 自动任务 `cid-insights` 已启用，每天 01:00（Asia/Shanghai）在本仓库
执行有界生产循环；仓库内的完整提示词和日程配置分别位于
`automation/prompts/daily-production-cycle.md` 与 `config/schedules/daily.json`。

真实上游准备链路已用 revision `19d37429297097edd466d0674390a9e0bbdac493`
验证：识别 2,758 条项目项，结构化保留 2,755 条；URL 规则先产生 2,717 个原始
身份，再由 5 条版本化复核决策合并 3 组入口并保留 2 组独立项目，形成 2,714 个
正式项目身份；
3 条因没有可用主链接而作为
明确质量错误保留。相同 revision 再运行时产生 0 个变化和 0 个 Agent 任务。

仓库包含 81 个真实、固定证据版本的项目分析资产，包括 OpenTypeless、Waggle、
PilotDeck、CrewBee、intro3d、氛寸、薪跳、独立星选、Chrome Renamer、OptPulse、
摸鱼解压玩具、str-emoji-hash、Vibe Roaster、AISeedance25、FluxDown 和 Scribix。
第四批又加入 Site Guard、OpenFiles、算了么、FileTags 与 CelebrateYou。
第五批加入 Grow a garden2、Probe、AI快站模型质量检测、工智审图与
cocodot LLM 降智检测。
第六批加入 Adeve、ky3 Launcher、PDF2MD、mcpp 与 Paste It。
第七批加入 AI菜谱生成器、whisper-input、听歌Next、AI-Novel-Writer 与 Doc2Md；
其中 AI菜谱生成器因上游简介与当前官网产品定位冲突经过人工复核后发布。
第八批加入 agent-xiaohongshu-workbench、shex、Invoice-Downloader、Fin-Agent 与
moyu-fish；其中 Fin-Agent 因涉及金融决策场景和 taxonomy 建议连续经过内容边界与
分类治理复核，复核前后 Bundle 指纹与修正结果随正式分析长期保存。
Evidence 1.1 资产包括 AI故事书生成器，以及随后回填的 supergeo.info、8码快传、
Semaphore、AI杂志生成器与 Palworld Breeding Calculator；它们的上游记录、官网、
README 或文档研究文本以有界、带 SHA-256 的来源快照随 Bundle 保存，证据摘录必须
能在对应快照中复现。
较早一批 Evidence 1.1 回填加入诗经阅读、Voor AI、TomlJump、diffMaster 与
CodeScope；五个项目的 taxonomy 建议均经过人工治理复核，未将单样本自由词直接
写入受控分类体系。
第九批加入 EloLin Domains、PlotCraft、Pulse、Onrix AI 与 FocusLens；其中
PlotCraft 明确保留许可证呈现冲突，Onrix AI 不根据平台模型名称推断底层供应关系，
Pulse 的金融内容只描述行情观察机制，不提供投资判断。
第十批首次按对照时间窗口和稳定样本策略回填，加入回声笔AI、Stock Scope、
Movart.ai、banana-PPT 与 seedance2，覆盖五位不同开发者；涉及学术诚信、金融信息、
不可访问部署、基础开源项目归因和模型供应关系的边界均经过人工复核。
第十一批加入 trans、Gliss、热点智读、Create a Caricature of Me 与 nano banana2，
并修复回填窗口和趋势窗口对项目收录日期的口径错位。
第十二批加入 LeafResume、Parseword、Octopus、SVGView 与 xinsight智创汇；所有项目
均保存可复现官网或 README 快照，并对未经独立验证的广泛能力、趋势与机会判断保留
明确限制。
第十三批继续使用对照时间窗口和稳定样本策略，加入有名、Photo Animate AI、
fluxchat、Wan AI、thesis_paper、Qwen Image、表极客手表应用商店、yizhan.club 与
Seedance 2.0；学术审查边界、模型品牌从属关系、页面数据冲突和第三方资源安全声明
均经过人工复核或证据边界约束。
它们已经通过 Schema、项目身份、证据引用、来源访问、受控 taxonomy 和质量阈值
检查；这些资产用于验证日常与有界回填闭环，不代表全量历史项目已经完成 Agent
分析。

当前前端读取真实、版本化的上游项目索引与确定性指标；只有通过审核的分析才显示
项目级洞察。分析覆盖率目前仍很低，页面会明确呈现“待分析”状态，不把上游简介
包装成完整研究结论。语义矩阵、关联和趋势候选遵守样本门槛；当前 81 个审核分析
在六组矩阵中产生 264 个单元格，其中 57 个达到 n≥5，其余低样本单元格继续抑制。趋势比较还
要求两期各自至少 10 个已分析项目且分析覆盖率达到 10%：近期窗口为 57/489
（11.7%），对照窗口为 24/235（10.2%）。程序首次生成 16 条占比变化候选；趋势页按
交付方式、产品形态、AI 角色和主领域分组，以两期点线比较显示基数、占比和百分点变化，
并连接近期代表项目。页面集中披露实际覆盖率和研究样本选择限制，因此这些结果仍属于
待验证信号，而不是完整生态或市场结论。

报告页已发布首份“近期完成审核的项目观察”：它从 81 个 approved 分析中确定性选择
最近 12 个，汇总 49 条声明、100% 声明证据覆盖率、主领域和 AI 角色构成，并提供
项目详情下钻。方法页同时展示正式分析数、记录中位耗时、来源数、279 条证据记录、
模型与 Prompt 分布、人工复核率、复核修正率，以及逐运行 token / 费用遥测覆盖率。
当前宿主没有提供逐项目
token 与费用，因此覆盖率诚实显示为 0%，不通过模型定价猜测。该报告只描述当前审核
样本，不被表述为周报、增长趋势或完整生态结论。
方法页还发布 5 个经过校验的不可变数据版本，可比较正式分析、声明、证据、人工复核与
链接检查覆盖。当前五版使用相同来源 revision、Taxonomy 和质量策略；该比较只说明数据
生产资产从 67 个正式分析增长到 81 个，不被解释为独立开发者生态趋势。

每日准备现在还会按策略最多检查 100 个项目主链接：九次有界运行已覆盖
900 / 2,714 个正式项目（33.16%），已检查链接可达率 78.78%，191 个单次失败尚未
被判定失效。只有连续两次失败才产生
`link_unreachable` 变化，并且每次最多确认 5 个新失效；401、403、405、429 和
重定向限制不计为失效。本地、私有及保留网络目标在请求前阻断。结果作为版本化
`data-health` 发布；兼容性通过正式项目 ID 与全部规范 URL 生成的身份指纹，并结合
来源 revision 和统计分母校验。方法页还公开 5 / 5 身份候选复核覆盖、0 个待复核
候选和 24 个来源身份冲突。

## 文档导航

| 主题 | 文档 |
| --- | --- |
| 产品定位 | [项目定位](docs/product/positioning.md) |
| V1.1 实施设计 | [数据聚合、分析与呈现](docs/design/data-aggregation-analysis-presentation.md) |
| 前端视觉框架 | [前端视觉框架](docs/design/frontend-visual-framework.md) |
| 系统分层 | [工程架构](docs/engineering/architecture.md) |
| 技术选型 | [目标技术栈](docs/engineering/target-stack.md) |
| 数据实体 | [数据模型](docs/data/data-model.md) |
| Owner 日常流程 | [日常维护与发布手册](docs/operations/owner-daily-workflow.md) |
| 每日运行 | [运行手册](automation/runbooks/daily-cycle.md) |
| 当前状态 | [当前状态与差距](docs/planning/current-state.md) |
| 后续路线 | [路线图](docs/planning/roadmap.md) |

所有文档入口见 [docs/README.md](docs/README.md)。

## License

[MIT](LICENSE)
