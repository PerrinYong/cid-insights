# 当前状态与定位差距

> 更新日期：2026-07-29<br>
> 框架基线：V1.1<br>
> 目的：区分已经建立的框架、遗留能力和仍未实现的业务功能。

## 1. 总体结论

仓库已经从“遗留分析原型 + 方案文档”进入“新工程框架可构建”阶段。

新框架不再围绕 DeepSeek、中文 CSV、按步骤脚本和 Chart.js 原型演进。旧实现已从当前工作树移除，需要审计时通过 Git 历史查看。数据和 Web 应用分别位于 `apps/pipeline` 与 `apps/web`。

## 2. 已建立

### 工程

- 新 Python 包、Pydantic 契约和 CLI；
- Project Analysis 2.0、Evidence、Agent Run 和 Analysis Job Schema；
- Bundle 跨文件 project ID 与 evidence 引用校验；
- 每日运行状态机和幂等运行目录；
- 来源、taxonomy、质量、Prompt 和日程配置；
- 合成分析夹具与 Pytest；
- GitHub Actions 代码、契约、测试和 Web 构建门槛。

### 日常运行

- Codex / ChatGPT Scheduled task 耐久 Prompt；
- Agent 受限输出目录与禁止操作；
- 01:00–02:30 推荐节奏；
- 无新增、失败隔离、复核和恢复原则；
- 确定性程序与研究 Agent 的职责分离。

### 前端视觉

- Vue 3 + TypeScript + Vite + ECharts 新应用；
- 8 个核心路由；
- Overview、Discover、项目表、项目详情、趋势、矩阵、报告和方法页面；
- 现代编辑型数据产品视觉令牌；
- 事实、代码证据、分析推断和编辑洞察状态；
- SVG、ARIA 基础、响应式与 reduced motion；
- 演示数据显式标注。

## 3. 已清除的遗留内容

以下内容不再占用当前工程结构：

- Python / DeepSeek / CSV / Matplotlib 旧流水线；
- Vue / Chart.js / Express 旧展示原型；
- 重复字体资产；
- 无实际规则的编辑器占位配置；
- 旧原型专用操作说明；
- 依赖安装目录、构建产物和运行缓存。

删除不影响当前 CLI、Schema、测试、配置、页面路由或构建。旧原型仍可从 Git 历史恢复，不作为当前兼容目标。

## 4. 尚未实现

### 数据

- 全板面抓取和 CommonMark 解析；
- 稳定项目 ID、别名和去重；
- 新增、修改、移动、状态和链接事件；
- Analysis Job 自动生成；
- 分析产物正式合并和历史回填；
- DuckDB / Parquet canonical 与 enriched 数据；
- 指标 SQL、相似度和 Insight Candidate；
- serving bundle。

### Agent 运营

- 正式创建 Scheduled task；
- 真实项目端到端研究；
- 网页快照与来源缓存；
- 二次语义校验；
- 人工复核工具；
- Agent 成本、延迟和修正率监控。

### 产品

- 真实数据适配；
- 搜索、组合筛选、URL 状态和分页；
- 图表点击下钻、Brush、Compare、Export；
- 真实报告内容；
- SEO / 预渲染；
- Playwright、axe、Lighthouse；
- 生产托管与原子发布。

## 5. 当前诚实状态

| 能力 | 状态 |
|---|---|
| V1.1 架构和契约 | 框架已实现 |
| 分析 Bundle 校验 | 可运行 |
| 每日运行状态机 | 可运行骨架 |
| Scheduled task | Prompt 和手册已就绪，尚未创建 |
| 全量数据接入 | 未实现 |
| Agent 真实研究 | 未实现 |
| 确定性指标 | 设计完成，未实现 |
| 前端页面与视觉 | 可构建框架 |
| 前端真实数据 | 未实现 |
| 生产发布 | 未实现 |

框架页面中的数字全部是合成演示数据，并在界面显式声明，不得用于项目结论。
