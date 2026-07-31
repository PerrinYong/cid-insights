# 第一阶段系统交付与操作入口

> 交付日期：2026-07-30
>
> 最后更新：2026-08-01
>
> 交付范围：数据生产、Agent Insight、确定性分析、数据编译与本地产品预览框架
>
> 当前结论：本地生产、Insight、确定性分析、MySQL 增量持久化协议和 Web 预览框架可以
> 交付；真实 RDS / ECS / 域名仍需生产环境验收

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
  → 受认证 API 提交到阿里云 RDS MySQL
  → README 摘要、公开读 API 和 Vue 产品网页
```

这意味着系统的生产方法、数据契约、脚本入口、失败恢复、质量门禁和产品消费路径已经
成立。它不意味着全部历史项目已经完成 Insight，也不代表 MySQL Migration、ECS/RDS 和公开 Web 已完成
本仓库可验证的生产联调验收。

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
| ChatGPT Desktop Scheduled task | 当前暂停；流程验收后启用使用 `prompts/daily-production.md` 的本地日程 |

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
10. 生成可通过上传客户端提交的原始、规范、LLM Insight 和编译结果。

如果有复核项：

```powershell
.\scripts\cid-insights.ps1 -Phase Review
```

然后打开 `data/owner/review-workspace.html`，按其中的项目路径和恢复命令处理。程序不提供
绕过证据或 Taxonomy 门槛的“一键批准”。

### Step 3.5：提交到线上 API

生产路径不让本地 Agent 或浏览器直连 RDS：

> 生产流程只使用细分的 MySQL 增量资源接口。旧版本未上线，因此不保留 Publication /
> Macro Insight 兼容路由。

```powershell
$env:CID_API_BASE_URL = "https://api.cid.example.com"
$env:CID_API_WRITE_TOKEN = "<secret>"

.\scripts\cid-insights-upload.ps1 capture-source
.\scripts\cid-insights-upload.ps1 project-insight `
  data\analysis-artifacts\<project-id>\<analysis-id>
.\scripts\cid-insights-upload.ps1 analytics `
  data\serving\<data-version>\manifest.json -RunType current
.\scripts\cid-insights-upload.ps1 report `
  data\macro-insights\<report-id> -AnalyticsRunId <analytics-run-id>
.\scripts\cid-insights-upload.ps1 web-release `
  data\serving\<data-version>\manifest.json -AnalyticsRunId <analytics-run-id>
```

完整编译后的常规线上提交使用：

```powershell
.\scripts\cid-insights.ps1 -Phase PublishOnline
```

Windows 本地批量 Insight 有两个等价入口：

```powershell
# Codex CLI：每批 8 个，最多 10 批
.\scripts\cid-insights.ps1 -Phase AnalyzeLoop -RunId bulk-2026-08-01 `
  -Limit 8 -BatchCount 10 -ExecuteAgent

# ChatGPT Desktop：生成 Session 入口 Prompt
.\scripts\cid-insights.ps1 -Phase DesktopAnalyze -RunId desktop-2026-08-01 `
  -Limit 8 -BatchCount 10
```

Desktop 随后只需执行 `data/owner/project-insight-desktop-request.md`。Linux 服务器只运行
MySQL、API 与 Web，不安装或调用 LLM；本地 Agent 不持有 MySQL 凭据。

macOS / Linux 使用 `./scripts/cid-insights.sh publishonline`，Windows Batch 使用
`scripts\cid-insights.bat publishonline`；三者调用同一 Python 控制面。

正式顺序是 Raw → Normalized → Project Insight → Analytics → Report → Web Release。
每个资源按稳定 ID 和内容哈希幂等提交。新实例先执行 `DatabaseMigrate`，启动 API 后执行
`SubmitCurrent` 首次装载；日常发布执行 `PublishOnline`。所有业务数据均走相同 API。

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
authenticated API
    ↓
Alibaba Cloud RDS MySQL incremental assets
    ↓
lightweight Web Release
    ↓
public read API → Vue Web
```

### 编译结果

| 层 | 路径 | 用途 | 是否正式输入 |
| --- | --- | --- | --- |
| Analysis Artifact | `data/analysis-artifacts` | 经审核的长期项目 Insight 私有资产 | 是 |
| Serving | `data/serving/{data_version}` | 完整 Canonical、指标、报告和项目详情 | 可重建 |
| Analytical | `data/analytical/{data_version}` | DuckDB、Parquet、SQL 对账与数据清单 | 可重建 |
| RDS | Raw / Core / Insight / Analytics / Report / Web Release | 增量生产持久化与服务端查询 | 是 |
| Web API | `apps/api` | 当前发布读取和受认证数据提交 | 是 |
| Web data | `apps/web/public/data/{data_version}` | 本地预览与降级投影 | 可重建 |
| Web build | `apps/web/dist` | 可部署的前端静态产物 | 可重建 |

当前系统已经编译到 Web 产品可以直接消费，MySQL 同步协议已实现：

- 浏览器生产环境只读取公开 API，不在客户端重算正式指标；
- DuckDB / Parquet 支持本地分析、SQL 对账和可重建交换；
- 阿里云 RDS MySQL 增量保存原始、规范、Project Insight、周期 Analytics 和 Report；
- RDS current Web Release 是线上原子引用，本地 `current.json` 是 Serving 回退指针；
- 所有数据包带 manifest、SHA-256、数据版本、来源 revision 和口径版本。

私有生产仓库保存完整实现和文件资产；RDS 是受管生产持久化；FastAPI 提供公开读取与
受认证上传边界；Vue Web 只消费公开数据投影。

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
- MySQL Migration、PyMySQL Store、幂等同步和轻量 Web Release；
- FastAPI 公开读取、六类正式上传、两个兼容上传、OpenAPI 回归和 API 模块边界；
- README 摘要、Vue 产品框架、项目详情、趋势、图谱、报告和方法页；
- 桌面、移动、键盘、数据表、错误重试和浏览器回归；
- 手动脚本入口与可选本地 Scheduled task。

## 7. 不属于本阶段完成条件

- 2,725 个项目全部完成 Insight；
- 低覆盖下强行生成趋势；
- 个人博客子域名、CDN、缓存和访问日志；
- ECS 自动部署；
- ECS/RDS 网络、凭据、真实上传和恢复演练的本仓库联调验收；
- 浏览器内人工复核后台；
- 订阅、收藏、个性化和面向第三方的通用开放 API。

这些能力需要新的产品与部署决策，不应被包装成当前系统缺陷或为了“框架完整”提前实现。

## 8. 交付成熟度审计

2026-07-31 的本地生产与 Web 预览框架评分为 **88 / 100**。2026-08-01 已补齐 MySQL
增量持久化、周期 Report 绑定和轻量 Web Release 的工程实现；真实 RDS 验收仍单独标记。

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
- MySQL Migration、Store、增量接口：通过；真实 RDS 生产联调：未完成；
- FastAPI 公开读取、六类正式上传和兼容接口：通过；OpenAPI 协议回归已建立；
- Python、前端、Schema、语义回归、构建、端到端与可访问性门禁：通过；
- 历史 2,725 项全部完成 Insight：明确不是本阶段硬门槛。

旧评分的剩余 12 分主要来自内容样本覆盖、成本遥测、ECS/RDS/Web 生产联调、域名和运维
闭环。MySQL 工程实现已经完成，但不能替代真实环境验收。

## 9. 下一阶段实施边界

### 已确定

- `PerrinYong/cid-insights` 是私有生产仓库；
- `PerrinYong/chinese-independent-developer-insights` 是公开摘要和引流仓库；
- 公开仓库已作为 `public/chinese-independent-developer-insights` submodule 接入，独立
  保存 Git 历史和发布权限；
- Web 产品发布到 Project Owner 个人博客子域名；
- 完整代码、后端、Prompt 和分析数据不进入公开仓库；
- 生产持久化采用阿里云 RDS for MySQL 8.4；
- 数据按真实变化增量保存，周期统计和报告按周/月保存，Web Release 只保存引用；
- 周报、公众号和其他自媒体承担持续内容分发。

### 仍需实现

- 用真实数据执行并验收首个 Macro Insight；Owner 不可变批准和线上发布门槛已实现；
- 定义 Web 公开字段与私有字段；
- 配置个人博客子域名和正式部署；
- 完成 ECS/RDS 的 VPC、白名单、TLS、密钥、首次增量装载和恢复验收；MySQL Migration、
  Store 与增量上传契约已实现；
- 建立公开成果摘要的自动筛选与更新流程；
- 将来需要搜索、账户、复核写入或订阅时，在现有私有 API 上增加经过验证的独立能力；
