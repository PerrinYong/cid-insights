# 第一阶段系统交付与操作入口

> 交付日期：2026-07-30
>
> 交付范围：数据生产、Agent Insight、确定性分析、数据编译与本地产品预览框架
>
> 当前结论：系统框架可以交付；历史项目 Insight 覆盖不作为本阶段完成条件

## 1. 交付结论

当前仓库已经达到“由项目 Owner 驱动真实生产流程”的第一阶段交付标准：

```text
上游公开数据
  → 程序增量同步、清洗和格式化
  → 生成边界明确的 Analysis Job
  → 本地 ChatGPT / Codex 研究单个项目
  → 程序校验、复核分流和正式晋级
  → 程序聚合、统计并生成 DuckDB / Parquet
  → 编译版本化 Serving 与 Web JSON
  → 按生产版本同步到阿里云 RDS PostgreSQL
  → README 摘要和本地产品网页
```

这意味着系统的生产方法、数据契约、脚本入口、失败恢复、质量门禁和产品消费路径已经
成立。它不意味着全部历史项目已经完成 Insight，也不意味着 RDS 实例和 Web 生产部署
已经完成。

本阶段以“系统是否能正确、可重复地处理任意新增项目”为验收对象，不以“已处理多少历史
项目”为验收对象。扩大覆盖率是交付后的内容生产任务，可以由 Owner 按容量和价值逐批
执行。

## 2. 当前真实进度

截至当前数据版本 `data-084e5f521de0c3be1a0b`：

| 项目 | 当前值 | 本阶段含义 |
| --- | ---: | --- |
| 正式项目 | 2,725 | 已完成来源解析与项目身份规范化 |
| GPT-5.6+ 正式 Insight | 111 | 已通过模型、Schema、证据、Taxonomy 和输入新鲜度门槛 |
| 尚无正式 Insight | 2,614 | 内容生产积压，不是系统框架缺陷 |
| 不合格正式资产 | 0 | 旧 DeepSeek、GPT-5 和不可信资产不进入正式结果 |
| 活动研究队列 | 0 | 当前没有未完成运行 |
| 当前分析覆盖率 | 4.1% | 只描述内容覆盖，不代表系统完成度 |

当前 111 个正式 Insight 均由 `codex` / `chatgpt` 使用 GPT-5.6 或后续模型产生。新的标准
执行配置是 `gpt-5.6-sol`、推理强度 `medium`。新任务的 Agent Run 会同时记录 Agent、
模型、执行界面和推理强度；旧 Agent Run 没有相应字段时显示“历史运行未记录”，不会
事后伪造。

文档不复制 2,725 行容易过期的项目名单。执行：

```powershell
.\scripts\cid-insights.ps1 -Phase Status
```

即可生成本地精确清单：

```text
data/owner/analysis-progress.csv
data/owner/analysis-history.json
data/owner/analysis-history.csv
```

进度 CSV 每一行包含项目 ID、名称、开发者、`analysis_status`、Agent、模型、Prompt、
收录日期、项目状态、URL 和来源板面。两份历史索引逐项记录正式分析时间、任务触发方式、
Agent、精确 LLM 模型、正式结果目录和文件清单。`approved` 表示已经完成正式 Insight，
`not_analyzed` 表示尚未完成；网页 Projects 页也可以按分析状态筛选并导出当前结果。

`data/owner` 是本地 Owner 工作区，不提交 Git。清单由当前正式覆盖和当前 Web 项目索引
对账生成，不是人工维护的进度表。

## 3. 推荐的手动生产流程

### Step 0：查看环境和当前进度

```powershell
.\scripts\cid-insights.ps1 -Phase Preflight
.\scripts\cid-insights.ps1 -Phase Inspect
.\scripts\cid-insights.ps1 -Phase Status
```

- `Preflight` 检查仓库、基线、配置和本地 ChatGPT/Codex 任务契约；
- `Inspect` 检查是否存在需要恢复的运行、研究、复核或修复；
- `Status` 输出覆盖数据并生成逐项目进度 CSV。

### Step 1：程序同步、清洗并生成增量任务

```powershell
.\scripts\cid-insights.ps1 `
  -Phase Prepare `
  -RunId 2026-07-30
```

程序会：

1. 固定上游 Git revision；
2. 获取四个来源板面的原始 Markdown；
3. 解析并规范化开发者、项目、URL、状态和收录日期；
4. 应用项目身份决策；
5. 与最近成功基线比较；
6. 只为新增或实质变化项目创建 Analysis Job；
7. 保存解析、变化、链接和身份质量结果。

没有变化的项目不会重复创建任务，也不会重复调用 LLM。

### Step 2：驱动 ChatGPT / Codex 研究

先选择任务，再选择 LLM 执行方式：

| 任务 | 命令 |
| --- | --- |
| 每日新增与变化 | `Research -RunId <run_id>` |
| 指定项目 | `Analyze -RunId <run_id> -ProjectId <id...>` |
| 接下来 N 个未分析项目 | `Analyze -RunId <run_id> -Limit <N>` |

| 执行方式 | 操作 |
| --- | --- |
| Codex CLI | 增加 `-ExecuteAgent` |
| ChatGPT Desktop Session | 省略 `-ExecuteAgent`，执行 `data/owner/analysis-run-request.md` |
| ChatGPT Desktop Scheduled task | 启用使用 `prompts/daily-production.md` 的本地日程 |

示例：

```powershell
.\scripts\cid-insights.ps1 -Phase Analyze `
  -RunId analysis-selected-2026-07-30 `
  -ProjectId project-abc,project-def `
  -ExecuteAgent

.\scripts\cid-insights.ps1 -Phase Analyze `
  -RunId backfill-2026-07-30-01 `
  -Limit 8 `
  -ExecuteAgent
```

所有入口都由程序去重；只有来源实质变化或现有结果不满足 GPT-5.6 质量门槛时才会重新
分析。CLI 与 Desktop Session 复用同一份生成 Prompt，固定使用
`gpt-5.6-sol` / `medium`；正式结果记录模型、执行界面、Prompt、时间和结果文件。完整
操作见 [Owner 日常维护与交付流程](owner-daily-workflow.md)。

### Step 3：程序审核、晋级、分析和编译

```powershell
.\scripts\cid-insights.ps1 `
  -Phase Finalize `
  -RunId 2026-07-30
```

`Finalize` 会：

1. 阻止读取 Agent 仍在写入的任务；
2. 校验 JSON Schema、项目身份、证据引用、来源快照、Taxonomy 和模型来源；
3. 将结果分为 approved、review required、rejected 或 pending；
4. 只晋级 approved Analysis Artifact；
5. 从正式资产确定性计算指标、交叉分析、相似度和报告数据；
6. 生成 DuckDB / Parquet Analytical Snapshot；
7. 生成不可变 Serving 版本；
8. 发布浏览器 JSON；
9. 更新 README 数据摘要、Owner 状态和产品预览；
10. 配置 RDS 后，事务式同步原始、规范、LLM Insight 和编译结果。

如果有复核项：

```powershell
.\scripts\cid-insights.ps1 -Phase Review
```

然后打开 `data/owner/review-workspace.html`，按其中的项目路径和恢复命令处理。程序不提供
绕过证据或 Taxonomy 门槛的“一键批准”。

### Step 4：验证和本地预览

```powershell
.\scripts\cid-insights.ps1 -Phase Verify
.\scripts\cid-insights.ps1 -Phase Preview
```

`Verify` 执行 Schema 漂移、语义回归、Python、Web、TypeScript、生产构建、产品预览和
浏览器端到端检查。`Preview` 启动本地 Vue 产品，终端会显示访问地址；按 `Ctrl+C` 停止。

## 4. 单独重新编译正式数据

如果正式 Analysis Artifact 已经存在，只需要重新生成分析快照、RDS 投影和 Web 数据，不需要
创建或处理一个运行：

```powershell
.\scripts\cid-insights.ps1 -Phase Compile
```

编译链路是：

```text
data/current/source-snapshot.json
  + data/analysis-artifacts/**
  + 当前质量、身份、链接和 Taxonomy 规则
    ↓
data/serving/{data_version}
    ↓
data/analytical/{data_version}
    ↓
apps/web/public/data/{data_version}
    ↓
Alibaba Cloud RDS PostgreSQL
```

### 编译结果

| 层 | 路径 | 用途 | 是否正式输入 |
| --- | --- | --- | --- |
| Analysis Artifact | `data/analysis-artifacts` | 经审核的长期项目 Insight 私有资产 | 是 |
| Serving | `data/serving/{data_version}` | 完整 Canonical、指标、报告和项目详情 | 可重建 |
| Analytical | `data/analytical/{data_version}` | DuckDB、Parquet、SQL 对账与数据清单 | 可重建 |
| RDS | `cid_raw` / `cid_core` / `cid_insight` / `cid_analytics` | 生产持久化与未来服务端查询 | 是 |
| Web data | `apps/web/public/data/{data_version}` | 当前 Vue 产品读取的公开数据投影 | 是 |
| Web build | `apps/web/dist` | 可部署的前端静态产物 | 可重建 |

当前系统已经编译到 Web 产品可以直接消费、并可同步到生产数据库的程度：

- 浏览器只读取版本化静态 JSON，不在客户端重算正式指标；
- DuckDB / Parquet 支持本地分析、SQL 对账和可重建交换；
- 阿里云 RDS PostgreSQL 分层保存原始、规范、LLM Insight 和最终编译数据；
- `current.json` 是原子版本指针；
- 所有数据包带 manifest、SHA-256、数据版本、来源 revision 和口径版本。

私有生产仓库保存完整实现和文件资产；RDS 是受管生产持久化；Web 只消费公开数据投影。
当前不为数据库额外建设空的后端 API，未来出现服务端查询或写入职责时再接入。

## 5. 历史项目的按需处理

历史覆盖不是本阶段验收条件。Owner 确认需要处理某一批历史项目时，可以显式执行：

```powershell
.\scripts\cid-insights.ps1 `
  -Phase Analyze `
  -RunId backfill-2026-07-30-01 `
  -Limit 8 `
  -ExecuteAgent

.\scripts\cid-insights.ps1 `
  -Phase Finalize `
  -RunId backfill-2026-07-30-01
```

`Analyze -Limit N` 只选择尚无合格、输入新鲜 Insight 且未在其他运行排队的 N 个项目。
它不会修改来源增量基线，也不会使历史覆盖阻塞每日新增。

## 6. 本阶段已经交付的能力

- 四板面公开数据同步、清洗、格式化和稳定身份；
- 增量变化检测和无变化跳过；
- Analysis Job 1.2、指定项目 / 增量 N 双入口、单项目写入边界和幂等研究尝试；
- GPT-5.6+ 来源门槛，新的 `gpt-5.6-sol` / `medium` 标准配置；
- 触发方式、时间、Agent、精确模型、推理强度、Prompt、Schema、Taxonomy、输入指纹、
  结果目录和文件清单审计；
- 事实、代码事实、推断、编辑洞察和未知信息分离；
- Evidence 1.1、可复现来源快照和哈希校验；
- 自动审核、人工复核队列、失败隔离和恢复；
- 正式分析晋级与旧 DeepSeek 结果隔离；
- 确定性指标、交叉矩阵、相似度、趋势门槛和报告数据；
- DuckDB / Parquet、SQL 对账、不可变 Serving 和原子 Web 数据发布；
- RDS PostgreSQL 分层 Schema、版本化 Migration、幂等同步和运行审计；
- README 摘要、Vue 产品框架、项目详情、趋势、图谱、报告和方法页；
- 桌面、移动、键盘、数据表、错误重试和浏览器回归；
- 手动脚本入口与可选本地 Scheduled task。

## 7. 不属于本阶段完成条件

- 2,725 个项目全部完成 Insight；
- 低覆盖下强行生成趋势；
- 个人博客子域名、CDN、缓存和访问日志；
- ECS 自动部署；
- RDS 生产实例开通、网络与凭据配置、首次真实同步验收；
- 聚合级 Macro Insight Job、报告 Schema、指标引用校验和运行入口；
- 写入型后端 API；
- 浏览器内人工复核后台；
- 订阅、收藏、个性化和公开访问 API。

这些能力需要新的产品与部署决策，不应被包装成当前系统缺陷或为了“框架完整”提前实现。

## 8. 交付成熟度审计

当前第一阶段评分为 **88 / 100**。评分评价系统是否具备可靠的人工驱动生产能力，不把
历史内容覆盖率误当作系统成熟度。

| 维度 | 权重 | 评分 | 依据 |
| --- | ---: | ---: | --- |
| 产品定位与用户价值 | 15 | 12 | 定位、阅读层次、事实与推断边界明确 |
| 数据正确性与可追溯性 | 15 | 14 | 固定来源、证据快照、哈希、SQL 对账和版本指针 |
| Agent Insight 质量体系 | 15 | 14 | 固定模型标准、Agent Run 1.1、Schema、复核与失败隔离 |
| 聚合分析能力 | 15 | 11 | 确定性指标、矩阵、相似度和趋势门槛成立；样本覆盖仍限制洞察广度 |
| Web 视觉与交互 | 15 | 14 | 产品级页面、下钻、数据表、移动端和可访问性回归 |
| 自动化与恢复 | 10 | 9 | 全流程脚本、幂等运行、巡检、重试和显式复核 |
| 工程质量 | 10 | 9 | 清晰契约边界、测试、类型检查、构建和生成物校验 |
| 性能与可访问性 | 5 | 5 | 静态载荷预算、键盘、axe 和多视口端到端检查 |

交付硬门槛：

- 增量来源处理、Analysis Job 和无变化跳过：通过；
- LLM 研究可由脚本启动并固定模型/推理强度：通过；命令构造、参数和宿主 CLI
  可用性检查已验证，本轮按交付范围未额外启动新的真实研究任务；
- 所有正式结论可追溯到模型、Prompt、证据与数据版本：通过；
- DeepSeek、GPT-5 和无运行证明资产不能进入正式数据：通过；
- 程序聚合、DuckDB / Parquet、Serving 和 Web JSON 可重建：通过；
- RDS Schema、Migration、幂等同步和状态检查框架：通过；生产实例连接待验收；
- Python、前端、Schema、语义回归、构建、端到端与可访问性门禁：通过；
- 历史 2,725 项全部完成 Insight：明确不是本阶段硬门槛。

剩余 12 分主要来自内容样本覆盖仍低、成本遥测未被所有宿主提供，以及 RDS 实例、Web
生产部署和写入型后端尚未完成。它们不会阻止当前系统作为第一阶段框架交付。

## 9. 下一阶段实施边界

### 已确定

- `PerrinYong/cid-insights` 是私有生产仓库；
- `PerrinYong/chinese-independent-developer-insights` 是公开摘要和引流仓库；
- 公开仓库已作为 `public/chinese-independent-developer-insights` submodule 接入，独立
  保存 Git 历史和发布权限；
- Web 产品发布到 Project Owner 个人博客子域名；
- 完整代码、后端、Prompt 和分析数据不进入公开仓库；
- 生产持久化采用阿里云 RDS for PostgreSQL；
- 周报、公众号和其他自媒体承担持续内容分发。

### 仍需实现

- 建立聚合级 Macro Insight Agent：冻结统计输入、生成业务 / 社会 / 技术宏观报告，并由
  程序校验指标、时间窗口和代表项目引用；
- 定义 Web 公开字段与私有字段；
- 配置个人博客子域名和正式部署；
- 开通 RDS 实例，完成 VPC、白名单、TLS、密钥和首次全量同步验收；
- 建立公开成果摘要的自动筛选与更新流程；
- 需要搜索服务、账户、复核写入或订阅时再建立私有后端 API；
- 未来 API 继续消费现有 Canonical / Analysis Artifact 契约和 RDS 数据层。
