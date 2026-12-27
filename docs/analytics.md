# CID Insights 用户行为分析

**Global Staging 已真实入库并通过 API 验收。正式 Website 已独立创建，生产构建已配置 Global，访客主动同意后才采集。** 2026-12-28，Owner 指定使用 Global，产品仍部署在中国大陆。

## Website 与构建

| 项目 | 取值 |
| --- | --- |
| 产品 / 域名 / 责任人 | CID Insights · `cid-insights` · `cidinsight.cn` · Web 维护者 |
| 分析服务 | [Global Formami](https://umami.seetheforest.net)，不依据语言、IP 或故障切区 |
| Staging | [cid-insights-staging](https://umami.seetheforest.net/websites/fa95416d-6933-4f64-8e59-3212b4a01cf0)，通过可信脚本查重建站并回读，公开 ID 来自 `CID_FORMAMI_STAGING_ID` |
| Production | [cid-insights-production](https://umami.seetheforest.net/websites/18cddd3b-a9ca-4d27-bb8b-73ec0817b8ae)，由 ProductAnalytics 负责人创建，公开 ID 来自 `CID_FORMAMI_PRODUCTION_ID`，已只读验证 |
| 依赖 | `@seetheforest/formami-sdk/web`，npm latest 核对为 0.1.3，精确版本、来源与 SHA-512 见 [lockfile](../apps/web/package-lock.json)，Schema 与 Policy 均为 1 |
| 版本 | `CID_FORMAMI_VERSION` 取本次 Git SHA，7–40 位小写十六进制。未提交测试基于 HEAD，不代表已发布版本 |
| 采集范围 | 仅公开路由且主动同意后。`formami-staging` 仅 localhost / 127.0.0.1，`formami-production` 仅 https://cidinsight.cn |
| 隔离 | 普通 npm 构建关闭，国内生产 Docker 构建使用 Global Production ID。显式候选产物各在 `apps/web/node_modules/.tmp/<mode>`。离线测试另用 formami-offline 和随机测试 ID |

npm Registry 的正式包优先于笔记中的 0.1.2 和本地未发布的 0.1.4。接入遵循 ProductAnalytics 的个人实例文档、SDK 接入手册、注册表、隐私规则与 Formami Agent API。未修改控制工程或 SDK。

## Consent 与身份

中英文页脚的“隐私与访问统计 / Privacy & analytics”可同意、拒绝和撤回。默认 unknown，DNT 或 GPC 启用时不加载 Tracker。选择存于浏览器 `cid-insights:<staging 或 production>:analytics:v1`，键随政策版本变化。拒绝不影响阅读、检索或导出。撤回调用 setConsent、停止监听并清队列，刷新以清除 Tracker 会话，其他标签页监听变更。Staging 重新同意后新建运行标记。选择保存到更改或清除。撤回停止后续采集，不自动删除已入库的历史数据。

采用未登录、未绑定账号的会话级统计。Website、Session、Visit 及事件标识可关联浏览路径，不能可靠识别跨设备自然人。网站不调用 identify，无安装 ID、账户 ID、持久行为队列或设备指纹。后台管理路由和未知路由不计。SDK 只在同意后异步加载，单一实例，手动 PV，禁用自动采集、性能和 UTM 透传。内存队列 32，等待单次 Tracker 调用上限 2 秒，超时不保证取消底层网络。产品不等待 flush，不因上报异常阻塞读写。重新使用普通构建即可关闭，不删除历史数据。

## 事件和字段

| 事实 | 位置与口径 |
| --- | --- |
| 页面访问 | [index.ts](../apps/web/src/analytics/index.ts) 路由成功或首次同意，路径改变才重记。查询、哈希、同页翻页不新增 PV。动态详情按类型归并，标题固定为 CID Insights |
| 页面阅读 | [reader.ts](../apps/web/src/analytics/reader.ts) 的 `page_summary` 在进入、累计活跃达到 10 秒、隐藏及切页时记累计快照。page_id 为随机页面 UUID，snapshot_seq 递增，page_key 为语言与路由名。visible_ms 和 active_ms 上限 24 小时。滚动后记录最大视口底部百分比，未滚动时深度记 0。game_available 固定 false |
| 下载意向 | 中英文 ProjectsView.exportFilteredProjects 与 EnglishView.exportMatches 开始时触发 `download_clicked`，artifact_type 为 projects_csv，channel 为 directory。下载完成和保存结果未知 |
| 有价值外链 | `outbound_link_clicked`，ProjectView、ReportsView、EnglishView 和 AppShell 中的项目、证据、作者、上游入口。link_category 为 project、evidence、author、directory。仅记录白名单 HTTPS 主机，不记录 URL 路径和点击后的行为 |

[policy.ts](../apps/web/src/analytics/policy.ts) 定义路由、来源和域名白名单。入口 medium 只映射 email、paid、organic、social、referral，其他按已知来源判定或记 internal、other、unknown。缺失来源不推断为直接访问。仅保留受控域名，不传原始 UTM。语言用 zh-CN/en。SDK 自定义事件携带产品版本和上下文，PV 只带专用页面元数据。Staging 发送 synthetic=true 和随机 run_id，正式候选发送 synthetic=false 且不带 run_id。access_type 按 webdriver 区分，不作为身份验证。

不记录搜索词、筛选值、项目及作者信息、正文、原始标题、错误文本、键值或凭据。服务端能从网络请求获知 IP 和浏览器信息并推断地区与设备，Tracker 会发送屏幕尺寸和浏览器语言。禁用回放、热图、错误正文采集。

## 指标与分析

- PV、visits、visitors 分别是页面事件、visit 去重和 session 去重。按 UTC 统计，会话不可当作自然人。原生统计包含全站流量，脚本的 Production 阅读汇总仅纳入 manual 快照。每日去重人数不可相加。
- 版本和入口渠道按有快照的页面实例统计，按 session_id、page_id 取最大 snapshot_seq。按查询窗内最后快照日期归属，跨日页面存在偏差。
- 有效阅读只含项目、报告、趋势详情、矩阵和图表数据。内容出现后，按键、指针、触屏或滚轮活动开启最长 15 秒前台活跃窗，不记录输入。累计 10 秒计一次有效阅读，是阅读代理指标。激活代理为窗口内首次有效阅读的去重会话 / 有快照的去重会话。仅浏览不操作会低估。
- 有意义活跃按有效阅读会话在 1、7、30 天窗口独立去重。readingCohorts 以本窗口第一次观测到有效阅读的 UTC 日分组，列出 D1、D7、D30 有记录的再次有效阅读数。缺失项可能尚未成熟。仅在目标日完整结束且采集正常时再求比例。原生 retention 另列，按窗口内首次活动分组，回访可为任意活动。
- 转化查看中文和英文项目库进入后 30 分钟内点击 CSV 下载的 session 漏斗。入口语言由第一步限定，第二步可跨语言。结合外链事件、页面分布及版本变化观察流失。比较前一等长窗口的访问量、按日事件和有效阅读，排查断流、异常波动或新版本覆盖下降。
- SDK 负责人已确认通用 `operation_*`、`feature_used`、`product_activated` 仅限 installation。未登录网站暂无合规的操作结果、耗时与失败类别事件，已交 ProductAnalytics 协调并登记在 `docs/guides/匿名Web功能分析需求.md`。不得冒充安装或借用博客事件。后续按搜索、筛选、翻页、CSV 生成分别在实际完成处统计，成功率为完成 /（完成 + 失败），取消单列，超时、网络、服务、数据校验、未知按受控类别归并。现阶段仅有合成旅程的本地计时。

## 可信查询与 Staging 验收

ProductAnalytics 维护者已为两套环境分别创建普通账号和可撤销 Key。账号与站点一一对应，Key 继承账号写权限，勿给账号添加其他产品。撤销入口为该账号的 [Global API Keys](https://umami.seetheforest.net/settings/api-keys)。仅 Python 管理进程从受限、Git 忽略的文件读取 `FORMAMI_API_TOKEN`，也可由可信环境直接注入。传入文件时失败即停止，不回退到环境中的其他账号。禁止粘贴密钥进聊天、命令、客户端、构建环境或 Git。脚本不跟随重定向，不使用 SSH 或数据库。

```powershell
# 仓库根目录，使用工程 Python 3.12+ 环境。仅传路径
$privateConfig = 'E:/1-Projects/ProductAnalytics/.local/cid-insights-staging/formami-global.env'
$site = .venv/Scripts/python.exe scripts/formami.py check --token-file $privateConfig | ConvertFrom-Json
if ($LASTEXITCODE -or -not $site.id) { throw 'Staging verification failed' }
.venv/Scripts/python.exe scripts/formami.py report --token-file $privateConfig --start-ms 1798395996776 --end-ms 1798396030000

# 生产只读查询
$prodConfig = 'E:/1-Projects/ProductAnalytics/.local/cid-insights-production/formami-global.env'
.venv/Scripts/python.exe scripts/formami.py report --environment production --token-file $prodConfig --days 7
```

[formami.py](../scripts/formami.py) 仅提供 GET。按所选环境校验 Global、唯一站名、域名及固定 ID，默认 staging。可用 `--days`（1–90，默认 7）或 UTC 毫秒起止时间限定窗口。realtimeTotals 始终是当前实时值。调用 stats、realtime、pageviews、events/series、metrics、funnels/stats、retention 和 event-data-pivot。前 50 排名，不输出会话明细。单次查询最多 60 请求、每接口 20 页、每页 100 行、响应 5 MiB、总时间预算 120 秒。超限缩短窗口，权限或契约错误不可解释为零。不要将查询脚本或其环境嵌入 Web 和构建作业。

```powershell
# 同一终端只使用 --token-file，不设置管理密钥环境变量
$env:CID_FORMAMI_STAGING_ID = $site.id
$env:CID_FORMAMI_VERSION = git rev-parse HEAD
npm --prefix apps/web run build:staging
npm --prefix apps/web run preview:staging
```

真实验收顺序为检查无同意零请求、同意后中英文项目库、搜索、CSV、详情交互阅读 10 秒、报告、外链、撤回并继续导航。核对 Network 与后台 realtime、页面和事件、版本及渠道、会话范围、两步漏斗和留存查询。SDK 入队或 HTTP 200 均不能证明入库。次日按真实回访观察，不伪造时间或固定匿名身份。

## 正式候选与回滚

仅在本地断网且拦截请求的环境验证候选，不向生产站点发送合成事件。构建端只需要公开配置。

```powershell
$env:CID_FORMAMI_PRODUCTION_ID = '18cddd3b-a9ca-4d27-bb8b-73ec0817b8ae'
$env:VITE_CID_API_BASE_URL = 'https://cidinsight.cn'
$env:CID_FORMAMI_VERSION = git rev-parse HEAD
npm --prefix apps/web run build:formami-production
```

[部署控制面](../scripts/deployment.py) 在 [公开构建配置](../deploy/build.cn.env) 中指定 `CID_FORMAMI_PRODUCTION_ID`。实际使用的构建配置及部署校验配置（`.local/production.cn.env` 或对应受控文件）需设置相同的公开 ID。若使用 `.local/build.cn.env`，它完整替代公开构建配置。镜像版本取 Git SHA，Docker 仅向 Web 构建传入公开参数。镜像标签 `cid.formami` 和发布清单 `formami_website` 记录 ID 或 off，校验不一致时拒绝发布。默认关闭的旧包可没有此字段。不要把管理密钥传入 Docker、Jenkins 或应用。

发布时先小范围检查真实同意、来源、事件新鲜度、版本、首屏耗时和禁传字段。回滚时将构建和部署校验配置中的公开 ID 同步置空并重建，或恢复此前未开启的应用版本。无需修改数据版本，不跨区补发，不删除历史统计。

## 2026-12-28 验收记录

- Staging 先查重再建站，创建后按站名、ID 和域名回读。北京时间 02:26:36.776 至 02:27:10 两条合成旅程使用真实 Global Tracker 和收集接口，英文桌面与中文模拟手机各 11 条 HTTP 200。独立窗口排除了之前两次中断留下的 12 条记录，未删除测试数据。
- API 复查得到 6 PV、2 visits、2 个未绑定账号的会话、12 条 page_summary、2 次 CSV 意向、2 次作者链接点击。自定义事件全为 staging 和 synthetic=true，共两个 run_id。6 个页面实例均对应测试基线 `ace64c8b5e363493322cacf60d097bc3620d179c` 与受控 email 渠道。回读 0 条查询串、0 个 distinctId，详情均为归并路径。
- 两个会话各有一次项目有效阅读。中英文导出漏斗各 1 → 1，原生留存 D0 为 2/2，D1、D7、D30 尚未观测。两个样本只验证链路。英文/中文各一次本地搜索 208/827 ms、CSV 173/76 ms，仅为测试计时。
- Production 独立账号查询近 1 天 0 PV。离线浏览器模拟正式域名，拦截本地真实 Tracker 的 PV 与快照，验证生产 ID、环境、synthetic=false、无 run_id、撤回停止。交换站点 ID 或让离线测试使用真实 ID 均被构建校验拒绝。
- 本地正式候选和显式关闭的 Web Docker 镜像均构建成功。候选在禁网容器挂载项目配置后通过 `nginx -t` 和 QuickJS 初始化。关闭时镜像不含分析端点和站点 ID。两个镜像的 Web 文件均未检出管理密钥模式。
- `./scripts/cid-insights.ps1 -Phase Verify` 通过。分析 435、产品 149、Vitest 43、Playwright 92 项通过。两项 Python 因隔离语料和符号链接权限跳过，40 项浏览器用例按运行模式跳过。查询脚本单独复测 [4 项](../tests/product/test_formami.py) 通过，含模拟跨日和凭据隔离。
- `npm --prefix apps/web run test:formami` 使用隔离 UUID，禁止对外发送。桌面英文、手机中文、DNT、加载迟到、断网、Tracker 429/503、无响应 8 项通过。覆盖同意前、拒绝及撤回后零请求、CSV、详情活跃快照和外链。需本地公开投影和 Playwright Chromium。
- 指定 `CID_TEST_TRACKER_FILE` 为 Global 公开 script.js 的本地副本，额外两组真实 Tracker 拦截通过。检查待发送字段，无查询、原始标题、项目 ID 或管理授权。普通产物未检出分析域名或 Tracker 加载代码，普通、Staging、正式候选均未检出管理令牌模式，候选各只含对应的 Website ID。
- 按 ProductAnalytics 确认的策略，正式和测试站分别长期保存普通 PV、自定义事件、属性和关联会话明细，不设固定到期日，不按记录年龄自动删除。备份及访问证据另行管理。未核验主机外部定时任务。经核准或依法须处理的删除请求由负责人核对区域、站点与可验证的会话范围，不凭 IP、时间或路径推断个人身份。没有生产数据可据以判断实际用户转化或留存。
