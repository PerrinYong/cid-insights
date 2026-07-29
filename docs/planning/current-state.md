# 当前状态

> 更新时间：2026-07-29
> 实施基线：V1.4
> 当前来源 revision：`d642cee1e40d5573ada07f4d6b3cf0e0a10049a6`
> 当前公开数据版本：`data-e1d4403d6cc66cb2bb4e`

## 1. 当前结论

项目已经建立“Agent 负责理解、程序负责计算、产品负责呈现”的真实工程闭环：

```text
固定上游 revision
  → 解析、清洗、身份与增量变化
  → Analysis Job
  → 本地 ChatGPT / Codex 项目研究
  → Schema、证据、模型、Taxonomy 与质量门槛
  → Canonical / Analytical / Serving
  → README 摘要与产品网页
```

当前重点不是继续扩展宽泛标签，而是：

1. 让所有历史项目逐批获得 GPT-5.6 或后续模型的证据化 Insight；
2. 保持每日新增优先、每个循环总研究额度最多 5 个项目的增量节奏；
3. 提升分析覆盖后，再恢复满足双期覆盖门槛的趋势结论；
4. 完成生产部署、复核界面和持续运营。

## 2. 当前真实数据

| 项目 | 当前值 | 说明 |
| --- | ---: | --- |
| 正式项目 | 2,722 | 完成规范化和项目身份去重 |
| 开发者 | 1,634 | 基于当前正式身份 |
| Source Record | 2,759 | 来自四个上游板面；另有 1 条缺少项目 URL 的未结构化记录，解析错误为 0 |
| 正式分析 | 40 | 全部为 `codex / gpt-5.6` 或 `gpt-5.6-sol` |
| 正式分析覆盖 | 1.5% | 40 / 2,722 |
| 过期正式分析 | 0 | 最新分析输入指纹与当前规范来源记录一致 |
| 当前维护队列 | 3 | `quality-repair-2026-07-29`：2 个已批准结果已检查点发布，3 个待研究 |
| 尚未排队覆盖 | 2,679 | 已扣除 40 份合格分析与 3 个活动任务 |
| 有证据声明 | 188 | 声明证据覆盖 100% |
| Evidence | 104 | 公开来源记录 |
| 链接检查覆盖 | 1,200 / 2,722 | 947 个可达 |
| 变化候选 | 0 | 模型门槛提高后，双期分析覆盖不足，程序正确抑制 |

README 的“当前公开数据摘要”由当前 Serving 版本确定性生成，是公开数字的首要入口。

## 3. 模型来源门槛

Owner 已明确要求：

> 每个项目最终至少由 ChatGPT / Codex 使用 GPT-5.6 或后续模型完成一次 Insight。

质量策略 `1.2` 已把该要求变成程序门槛：

- 只允许 `codex` 或 `chatgpt`；
- 模型必须可解析为 GPT-5.6 或后续版本；
- `agent-run.json` 必须保存实际 Agent、模型、Prompt、Schema、Taxonomy、输入指纹和时间；
- DeepSeek、GPT-5、未知模型和缺少运行证明的结果均不进入正式分析；
- Serving 构建再次执行相同过滤，避免历史文件被误发布；
- 项目卡片和项目详情公开 Agent / LLM 模型及版本上下文。

本轮已把 42 份 GPT-5 分析和 5 份 UTC 时间元数据不可信的分析移入
`data/quarantine/analysis-artifacts`。它们只用于审计，不计入覆盖、指标、报告或网页
Insight。仓库正式目录当前只保留 40 份符合最低模型门槛的已发布资产。

## 4. 已实现的工程能力

### 数据与增量

- 固定 Git revision 的四板面来源同步；
- Markdown 解析、URL 规范化、稳定项目和开发者身份；
- 可撤销身份决策与身份质量报告；
- 新增、描述、状态、链接、移动、移除和格式变化检测；
- `data/current/source-snapshot.json` 成功基线；
- 有界、缓存、受 SSRF 防护的链接健康检查；
- 无变化不创建重复 Agent 任务。

### Agent 生产

- Analysis Job 1.1；
- Project Analysis 2.0、Evidence 1.1、Agent Run 1.0；
- 有界研究来源快照和 SHA-256；
- 固定项目 Brief；
- 事实、代码事实、推断和编辑洞察分离；
- GPT-5.6 最低模型来源门槛；
- UTC 时间边界和未来时间检查；
- approved、review required、rejected、pending 四路分流；
- `prepare-review` Owner 定向复核；
- `prepare-backfill` 有界历史回填；
- `inspect-coverage` 按当前模型来源策略计算合格、失效、排队与剩余覆盖；
- 变化检测、Agent Job、回填、链接健康和 Serving 共享同一项目代表记录规则；
- 幂等恢复和单项目失败隔离。

### 确定性分析与发布

- Canonical 项目数据；
- 基础盘点、构成、交叉矩阵、关联、相似度和趋势候选；
- 双期项目数与分析覆盖门槛；
- DuckDB + Parquet Analytical Snapshot；
- SQL 对账、文件清单和 SHA-256；
- 不可变 Serving 版本和原子 `current.json`；
- Windows 文件观察器阻止目录 rename 时的校验后复制回退；
- README 受控数据摘要和漂移检查；
- 版本历史只解释数据资产成熟度，不冒充生态趋势。

### 产品网页

- Vue 3、TypeScript、Vite、Apache ECharts；
- Overview、Discover、Projects、Project、Trends、Landscape、Reports、Methodology；
- 项目搜索、筛选、排序、分页、可复制 URL 和 CSV；
- 事实 / 推断 / 编辑判断的非纯颜色区分；
- 项目详情证据下钻、相似项目和分析模型来源；
- 图表数据表、CSV、键盘、移动端、reduced motion 与 axe 回归。

### 日常运行

- 本地 Codex 自动任务 `cid-insights` 已启用，使用 `gpt-5.6-sol`、`high` 推理强度，
  Asia/Shanghai 每天 01:00 执行，只通知失败运行；
- 当前 `quality-repair-2026-07-29` 的 2 个已批准项目已经增量发布，仍保留 3 个待研究
  项目；下一次本地自动任务将从这 3 个项目继续，批次完成后再正式收口；
- `Inspect → Prepare → 本地 Agent 研究 → Finalize → Backfill → Verify → Preview`
  Owner 入口；
- 日常来源与维护运行分别选择，人工复核优先，历史回填不阻塞每日同步；
- 每日统一 5 个研究额度，新增优先，剩余容量自动恢复或创建有界回填；
- 运行状态、覆盖状态、恢复建议和发布摘要；
- 维护批次已批准结果的检查点发布；不关闭批次、不推进来源基线，pending 任务可继续恢复；
- GitHub Actions 负责质量与可选 Pages，不承担本地 ChatGPT 研究；
- ECS 仍是后续部署选项。

桌面应用保存真正的触发器；`config/schedules/daily.json` 保存可版本化的期望契约。当前两者
已对齐。任何时间、模型或 Prompt 变更都需要同时复核两处，研究结果仍以每个
`agent-run.json` 记录的实际模型为准。

## 5. 当前运行方法

Owner 入口：

```powershell
.\automation\scripts\daily-production.ps1 -Phase Inspect
.\automation\scripts\daily-production.ps1 -Phase Prepare -RunId 2026-07-29
.\automation\scripts\daily-production.ps1 -Phase Finalize -RunId 2026-07-29
.\automation\scripts\daily-production.ps1 -Phase Backfill -RunId 2026-07-29 -Limit 5
.\automation\scripts\daily-production.ps1 -Phase Verify
.\automation\scripts\daily-production.ps1 -Phase Preview
```

有界历史覆盖：

```powershell
uv run python -m cid_insights inspect-coverage
```

Owner 指定项目复核：

```powershell
uv run python -m cid_insights prepare-review `
  --run-id review-2026-07-29-01 `
  --project-id <project_id>
```

完整说明见
[`项目 Owner 日常维护与发布手册`](../operations/owner-daily-workflow.md)。

## 6. 已验证行为

- 真实上游 revision 增量同步和零变化幂等；
- 单项目真实 Agent 研究、Evidence、来源快照、校验和发布；
- 人工复核、拒绝、恢复和发布中断重试；
- 不合格 GPT-5 / DeepSeek / unknown 模型判断；
- 未来 Agent 时间与分析区间阻断；
- 模型门槛变化后，旧模型、未知模型和输入过期资产会被确定性排除，README 与网页数字一致；
- 已完成运行不再永久占用回填队列，失效模型资产会重新进入待覆盖集合；
- 运行巡检能独立选择日常来源运行与人工复核 / 历史回填维护运行；
- Serving、Analytical Snapshot、README 和网页共享同一数据版本；
- Windows Vite watcher 占用公开父目录时仍可保持原子指针发布；
- Python 单元与集成测试、Web 单元、TypeScript、生产构建和 Playwright 浏览器回归。

最近一次完整命令结果以本次提交的 Changelog 和 CI 为准。

## 7. 当前限制

### 重要但不阻塞

- 正式 Insight 只覆盖 40 / 2,722 个项目；
- 当前还有 2,682 个项目处于排队或未排队待研究状态；按每轮 5 个的当前配置，即使没有
  新增、失败、复核和停机，理论上也至少需要 537 个完整研究循环；
- 日程额度已经成为单一配置源，`inspect-coverage` 会持续输出剩余项目和理论最少循环数；
  该数字暴露容量问题，但不构成完成日期承诺；
- 当前覆盖不足以支持可靠双期趋势，因此变化候选为 0；
- 仍有大量项目链接尚未完成连续健康检查；
- 人工复核仍通过文件与 CLI，没有图形化队列。

### 尚未实现

- ECS 自动部署脚本、域名、缓存和访问日志；
- 周报、月报和专题的稳定生产节奏；
- Taxonomy 图形化治理；
- 订阅、收藏、个性化和开放 API；
- 大规模实时知识图谱。

## 8. 下一阶段优先级

1. 每日保持新增和实质变化项目零积压；
2. 在前几次 Scheduled task 真实运行中记录单项目耗时、复核率和成本，形成可承担的回填
   吞吐目标；不得把当前 537 个循环的理论下限当作可接受的默认完成计划；
3. 调整 `config/schedules/daily.json` 中的统一研究额度，并继续按 `stable_sample` 回填，
   直到全覆盖；
4. 优先把新分析升级为 Evidence 1.1 来源快照；
5. 观察复核率、修正率、分析延迟和单项目成本；
6. 覆盖达到门槛后重新审阅趋势、报告和首页洞察；
7. 决定 GitHub Pages 或 ECS 的正式部署路径。

不能通过降低模型、证据或样本门槛来提高表面覆盖率。
