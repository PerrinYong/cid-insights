# 仓库结构与模块边界

> 状态：当前工程结构的权威说明

## 1. 结构总览

```text
.
├── apps/
│   ├── api/                         # FastAPI、提交契约、RDS Store、Migration 与产品数据库 CLI
│   └── web/                         # 面向用户的独立 Vue 前端
├── pipeline/
│   ├── src/cid_insights/            # Python 数据生产与编译实现
│   │   ├── contracts/               # 数据契约与跨文件一致性
│   │   ├── research_analytics/      # 统计口径、推断、趋势与图表契约
│   │   └── workflows/               # 运行生命周期与状态流转
│   └── tests/                       # 流水线行为与质量回归
├── scripts/
│   ├── cid-insights.ps1             # Windows PowerShell 入口
│   ├── cid-insights.bat             # Windows CMD 入口
│   ├── cid-insights.sh              # macOS / Linux POSIX Shell 入口
│   ├── cid-insights-upload.*         # 跨平台线上数据提交入口
│   ├── cid-insights-sync-upstream.sh # ECS cron 上游同步入口
│   ├── control-steps.json             # 人类与 Agent 共用的可发现步骤目录
│   └── cid_insights.py              # 三种入口共享的控制面编排
├── prompts/                         # Agent 可执行的版本化指令
├── config/                          # 版本化规则和运行配置
├── deploy/                          # 生产 Dockerfile、Compose、Nginx 与 ECS 检查脚本
├── data/                            # 数据资产与可重建运行数据
├── packages/contracts/schema/       # 生成的跨语言 JSON Schema
├── tests/fixtures/                  # 合成且可审计的测试输入
├── tests/product/                   # 部署、运行时和跨产品边界回归
├── docs/                            # 人类与 Agent 阅读的工程文档
├── public/
│   └── chinese-independent-developer-insights/
│                                      # 独立公开成果仓库的 Git submodule
└── .github/workflows/               # 代码质量与可选部署工作流
```

仓库在两个顶层业务域内按“它本质上是什么”继续细分：`pipeline`、分析 Prompt、分析配置和
`data` 属于数据生产与分析；`apps`、`deploy` 和生产数据库属于 Web 产品。`packages/contracts/schema`
与 `scripts` 只作为两层之间的契约和控制入口，不构成第三个业务层。Prompt 会影响系统行为，
因此与代码一样属于实现资产；运行手册解释如何操作系统，因此属于文档。

| 顶层域 | 拥有目录 | 完成边界 |
| --- | --- | --- |
| 数据生产与分析（analysis） | `pipeline/`、分析类 `prompts/`、`config/`、`data/` | 产生 validated Insight、Analytics、Report 与 Browser Projection |
| Web 产品（product） | `apps/api/`、`apps/web/`、`deploy/`、`.local/` | 认证接收、MySQL 持久化、公开读取、前端构建部署与运维 |

层间依赖只能通过 Schema、Submission、Manifest 和认证 API。详细决定见
[ADR 0013](../adr/0013-two-layer-project-framework.md)。

## 2. 一级边界

### `docs/`：知识与操作说明

只保存需要被人类或 Agent 阅读的稳定说明：

- 产品定位、范围与信息架构；
- 系统架构、模块边界与技术决策；
- 数据模型、质量口径和治理方法；
- 开发、测试、发布、日常运行和故障恢复方法；
- 当前阶段、路线图和交付说明。

`docs/` 不保存会被自动任务直接执行的 Prompt、程序入口、原始运行产物或机器消费数据。
允许保存面向 Owner 的状态摘要、交付记录和分析报告；这些内容是人的阅读视图，不是后续
流水线的事实来源。

### `prompts/`：Agent 执行资产

保存参与系统运行的版本化 Prompt：

- `daily-production.md`：已暂停的本地日常自动化契约，不代表当前已启用；
- `maintenance-assessment.md`：Owner 聊天询问当前维护需求时使用的非执行评估契约；
- `maintenance-cycle.md`：Main Session 根据当前进度自动执行来源、项目、周期分析与线上发布的统一契约；
- `project-insight-goal.md`：Main Session 长期项目分析 Goal 的协调契约；
- `project-insight-run.md`：CLI 与 ChatGPT Desktop 单批任务共同使用的有界运行 Prompt；
- `project-insight-desktop-session.md`：Desktop 多批循环入口模板；
- `project-insight-desktop-workers.md`：Desktop 内置 N Worker 并行协调模板；
- `project-insight.md`：单项目 Insight 的研究、证据和输出规范；
- `macro-insight-goal.md`、`trend-insight-goal.md`：Main Session 宏观与趋势任务契约；
- `macro-insight-run.md`、`macro-insight.md`：宏观运行与统计解释规范；
- `online-publication.md`、`web-deployment.md`：线上数据发布与服务部署契约。

Prompt 的变更与代码变更采用相同审查标准。Prompt 版本必须写入 Agent Run，不能通过
`docs/` 中的说明文字暗中改变生产行为。

### `scripts/`：人类操作控制面

保存 Owner、维护者和 CI 调用的薄入口。按操作系统选择入口：

```powershell
.\scripts\cid-insights.ps1 -Phase <Phase>
```

```bat
scripts\cid-insights.bat <phase>
```

```sh
./scripts/cid-insights.sh <phase>
```

三种入口调用同一个 `scripts/cid_insights.py`，阶段、默认值、校验、退出码和命令组合
只有一份实现。Shell 和 BAT 使用 `--run-id`、`--limit`、`--project-id`、
`--execute-agent`、`--worker-count`；PowerShell 保留 `-RunId`、`-Limit`、`-ProjectId`、
`-ExecuteAgent`、`-WorkerCount` 的原生参数风格。`scripts/control-steps.json` 提供可发现的步骤目录，
`Steps` 阶段向人类和 Agent 输出当前命令、所属 Layer、执行类型与 Prompt；可用
`Steps -Layer analysis` 或 `Steps -Layer product` 只查看一层。`Analyze` 统一提供指定项目和
增量 N 两种入口。

它负责：

- 校验参数和运行前置条件；
- 组合稳定的 Python CLI 与前端命令；
- 明确阶段边界、失败退出和下一步提示；
- 汇总只读进度快照并生成 Agent 更新文档的请求；
- 启动受约束的 Codex Agent；
- 不重复实现解析、质量、聚合或发布规则。

控制面应保持薄、可读和可审计。业务规则属于 `pipeline/`，不是 PowerShell。

### `deploy/`：生产容器运行契约

- `docker/api.Dockerfile`：固定 Python 运行时、非 root API 与一次性 Migration 镜像；
- `docker/web.Dockerfile`：Node Builder 与只含静态产物的 Nginx Runtime；
- `compose.production.yml`：内部 API 网络、Web 回环端口、健康检查、资源限制、安全能力和有界日志；
- `nginx.conf`：Web 容器内的 SPA、缓存、压缩与 `/api/` 反向代理；
- `edge-nginx.conf`：共享系统 Nginx 中只属于 `CID_DEPLOY_PUBLIC_DOMAIN` 的 HTTPS / Host 路由；
- `bootstrap-ecs.sh` / `status-ecs.sh`：幂等宿主准备与只读状态检查。

生产凭据不属于 `deploy/`，Owner 控制面只读取国内配置 `.local/production.cn.env`，
兼容旧 `.local/production.env`，仅向阿里云源站发布。`deploy/` 只保存
无凭据的目标配置示例、跨发行版 Bootstrap、基础/CA Compose、Nginx 和镜像构建资产。控制面将
运行密钥写入对应源站的 `/etc/cid-insights/`，再以环境文件或只读挂载提供给指定容器。

### `pipeline/`：数据生产与编译实现

这是离线生产系统，不是用户应用，因此不放在 `apps/`：

- `contracts/`：外部数据契约、跨文件一致性和契约文件读写；
- `workflows/`：每日运行、回填、复核、覆盖检查和发布生命周期；
- `research_analytics/`：时间语义、Metric Registry、统计方法、Research Analytics
  编译和 Chart Dataset / Spec；
- 顶层领域模块：来源解析、身份、变化、证据质量、Serving 和分析快照；
- `cli.py`：Python 命令行适配，只把命令映射到领域函数；
- `tests/`：行为、质量门槛和兼容性验证。

Agent 负责语义研究，Python 负责确定性解析、校验、统计、编译和发布。Python CLI 是
控制面的执行接口，不是另一套 Owner 操作规范。

`cid_insights.storage` 仅保留旧命令和不可变 ECS Release 的兼容导入门面；数据库新实现、Migration
和测试均归属 `apps/api`，不得再向该兼容路径增加能力。

### `data/`：数据资产

- `analysis-artifacts/`：每个项目一个当前 Insight；版本与证据关系在对象内记录；
- `quarantine/`：已作废的本地只读审计资产，永不参与正式聚合或上传；
- `current/`：当前来源、身份和链接健康基线；
- `runs/`：增量运行、任务、复核和失败现场；
- `serving/`：面向产品消费的当前数据；
- `analytical/`：DuckDB、Canonical / Enriched / Metrics Parquet 和 SQL 对账；
- `owner/`：本地清单、逐项目分析历史、交接和复核工作区。

整个 `data/` 默认由 `.gitignore` 排除，只保留目录占位符；正式 Raw、Normalized、Insight、
Analytics、Report 和 Web Release 通过认证 API 持久化到 RDS。`apps/web/public/data` 是 Compile
生成的 Serving 部署适配副本，同样不进入 Git，也不是新的事实来源。
生产数据按层经认证 API 提交到阿里云 RDS；本地文件仍是 Agent、审核、分析构建和灾难恢复边界，
不因引入数据库而被省略。

`data/macro-runs/{macro_job_id}/output/macro-insight.json` 由 Agent 写为
`validation_status=pending_validation`；`MacroFinalize` 通过全部确定性门禁后，将不可变正式报告
晋级到 `data/macro-insights/{报告范围}/` 并写为 `validation_status=validated`。API 与 Web
Release 不接受未验证报告。

`prompts/project-insight-desktop-session.md` 是 Windows ChatGPT Desktop 的批量入口模板；
控制面将工程绝对路径、每批数量和批次数写入
`data/owner/project-insight-desktop-request.md`。它仍逐批加载共享的
`prompts/project-insight-run.md`，不会形成第二套分析规则。

`DesktopWorkers` 是常规滚动并行入口：控制面启动固定 Worker 池和有界 Campaign，根据正式资产、
来源指纹和活动 Job 生成互斥单项目 Run。Job 可以隔离提供 prior analysis 作为只读研究上下文；
Worker 始终输出符合当前完整契约的结果，不覆盖历史正式资产。
`data/owner/desktop-workers-manifest.json` 和协调 Prompt；当前 Desktop Session 再通过内置任务
接口优先复用 `data/owner/desktop-worker-pool.json` 的稳定 Worker 映射，仅补建缺失或失效
Session。控制面不启动 CLI 子进程冒充 Desktop Worker，Worker 不写共享状态，Finalize 仍由
协调 Session 串行执行。每个 Worker 完成后立即通过 `DesktopWorkerAdvance` 完成 Finalize 与
补位，不等待整批；`DesktopWorkerNext` 仅用于恢复；
Campaign 状态位于 `data/owner/desktop-worker-campaigns/`，使用原子写入和领取互斥锁。

### `apps/api/`：线上数据与查询边界

FastAPI 后端只承担真实在线职责：

- 公开读取当前 Web Release 的单份 current projection；
- 目标接收原始变化、规范变化、Project Insight、Analytics、Report 和 Web Release；
- 校验 Bearer Token、Pydantic 契约、模型来源、校验和、依赖顺序和幂等键；
- 以事务写入 RDS，并记录 `ops_api_submissions` 回执；
- 不运行 LLM，不重新计算统计，不读取浏览器状态。
- `database/` 保存 MySQL 连接、Migration、状态检查和产品数据库运行时；
- `cid-insights-product database-migrate|database-status` 是数据库底层标准 CLI，Owner 仍通过
  `DatabaseMigrate` / `DatabaseStatus` 控制步骤操作。

内部文件按“协议、装配、副作用”划分：

| 文件 | 单一职责 |
| --- | --- |
| `app.py` | HTTP 路由、中间件、异常映射和应用装配 |
| `dependencies.py` | API Store 可用性和 Bearer Token 认证 |
| `contracts.py` | 提交协议、跨字段约束和内容完整性 |
| `submission_artifacts.py` | 从本地产物加载提交协议 |
| `client.py` | HTTPS 上传、上游抓取编排和 CLI |
| `store.py` | MySQL 事务、增量资源、current Web projection 和提交回执 |
| `database/mysql.py` | MySQL 配置、连接、Migration 与数据库状态 |
| `cli.py` | 产品层数据库维护 CLI，不承载分析命令 |

允许依赖方向是 `app → dependencies/store/contracts`、`client → submission_artifacts/contracts`
和 `submission_artifacts → pipeline contracts`。Store 不依赖文件系统 Artifact，Artifact
加载器不依赖 HTTP 或 RDS。

### `apps/web/`：面向用户的产品应用

当前 Web 是 Vue 3 + TypeScript + Vite + ECharts 6.1 的独立前端：

- `src/data` 只读取版本化 Web JSON，并处理加载、缓存与展示适配；
- `src/types/serving.ts` 只描述浏览器消费的 Serving 资源契约，`src/types/view-models.ts`
  只描述组件使用的展示模型；
- `src/data/serving-client.ts` 负责 API / 静态回退地址、请求与失败后缓存释放，
  `src/data/serving-presentation.ts` 负责从 Serving 资源到展示模型的纯映射；
- `src/data/serving.ts` 是稳定导入门面，保留既有调用路径，不承载实现；
- `src/router/routes.ts` 保存路径、重定向与页面元数据，`src/router/index.ts` 只装配 History、
  管理员守卫和浏览器文档元数据；
- `src/components` 保存可复用的产品和可视化组件；
- `src/views` 按用户任务组织页面；
- `src/charts` 只负责图表库装配；
- Research 图表只消费版本化 `ChartDataset + ChartSpec`，不在浏览器重算统计；
- 浏览器只下载页面所需图表、候选及其引用闭包，完整观察表保留在
  Serving、DuckDB / Parquet 和 RDS；
- 生产环境通过公开 API 读取当前发布投影；
- `public/data` 只作为无 RDS 的本地预览、CI 和灾难降级数据。

### `public/chinese-independent-developer-insights/`：公开成果子模块

该目录是独立公开仓库
[`PerrinYong/chinese-independent-developer-insights`](https://github.com/PerrinYong/chinese-independent-developer-insights)
的 Git submodule，只保存项目定位、经过筛选的结果摘要、Web 截图和网站入口。

它不属于流水线输入、Serving 数据目录或 Web 构建源，不能保存生产代码、Prompt、Schema、
运行配置、原始数据、完整 Analysis Artifact、Evidence、内部日志或后端实现。公开内容先在
子模块仓库独立提交和推送，再由私有仓库提交新的 submodule commit pointer。

## 3. 依赖方向

```text
analysis control → pipeline → current Insight / Analytics / Report / Projection
                                      │
                                      ▼
                         versioned submission contract
                                      │
                                      ▼
product control → FastAPI → MySQL → current Web Release → Vue Web

scripts → routes both layers; packages/contracts/schema → validates the boundary
docs → describes both layers; never serves as runtime input
```

必须遵守：

1. `docs` 不成为运行时输入，生成到文档的状态摘要不得再被程序反向解析；
2. `prompts` 不反向承载运维说明；
3. `scripts` 不实现业务算法；
4. `pipeline` 不依赖数据库实现、Web 组件或浏览器状态；
5. Web 不读取运行目录、内部 CSV 或 Python 对象；
6. 公共协议由 `packages/contracts/schema` 表达；
7. 公开成果子模块不读取 `data`、`pipeline`、`prompts` 或 `apps/web` 源码；
8. Agent 和 Web 前端不直连 RDS；只有产品层后端 API、Migration 和数据库检查程序持有数据库权限；
9. 没有第二个真实实现前，不引入仓储接口、插件层或通用 `service` 层。

## 4. 数据目标结构

```text
data/
├── current/                          # 当前来源
│   ├── source/                       # 原文、来源清单与校验值
│   ├── source-snapshot.json          # 规范化项目记录
│   ├── link-health.json
│   └── identity-review.json
├── analysis-artifacts/
│   └── project-<稳定项目标识>/current/ # 解释、标签、证据与执行凭证
├── analytical/current/               # 统计底表、指标、DuckDB、Parquet 与 manifest
├── serving/current/                  # 面向产品的指标、图表与项目读取模型
├── macro-insights/
│   ├── weekly/                       # 最近一次通过校验的周报
│   ├── monthly/                      # 月报；季报使用 quarterly/
│   ├── trend-8w/                     # 八周与六个月是两种不同的比较
│   ├── trend-6m/
│   ├── trend/                        # 其他长期趋势
│   └── topic-<主题标识>/
├── owner/                            # 游标、检查点、审计和控制记录
├── runs/                             # 项目处理工作区，不是项目库
└── macro-runs/                       # 报告生成工作区，不是报告库
```

新增对象新建目录；相同对象只在新结果通过校验后替换，未变化的对象原地复用。
分析 ID、报告 ID、输入哈希、数据版本和时间写在对象与清单内，不按日期保存多份正文。
`analytical/current.json` 与 `serving/current.json` 记录版本与 `manifest_path`，
读取方按指针定位，兼容旧目录。浏览器投影是脱敏、分片后的独立格式，保留单一版本 URL
以兼容客户端，不能用私有 Serving 目录替代。

运行 ID 只隔离并发写入及定位恢复现场。未完成、待复核、待语义审计或状态不明的任务不得按
历史垃圾处理。迁移与回收分开：`DataCompact -MigrateOnly` 迁移正式对象，`DataCompact`
只读检查；核对清单并获确认后才使用 `DataCompact -Apply`。不因项目从来源消失删除其唯一证据。

## 5. 配置边界

- 环境变量：凭据、端点和宿主环境；
- `config/`：来源、项目身份、Taxonomy、质量规则、日程、统计和非密钥存储定义；
- `prompts/`：Agent 的可执行语义规范；
- 运行参数：Run ID、阶段、额度和调试范围；
- 业务定义不得散落在视图组件、控制脚本或 Scheduled task 的临时文字中。

## 6. 命名与扩展原则

- 目录以稳定职责命名，不使用 `common`、`helpers` 或泛化 `services`；
- 控制面入口以项目名命名，阶段由参数表达；
- Python 函数和模块以领域动作与结果命名；
- 前端组件按读者任务和可视化职责命名；
- 只有真实职责出现时才新增目录；
- 新模块必须能说明输入、输出、所有者和禁止承担的职责。
