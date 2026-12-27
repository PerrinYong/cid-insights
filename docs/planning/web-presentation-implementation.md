# Web 数据成果呈现实施方案

> 状态：实现完成，等待完整 Verify 与发布授权
>
> 产品契约：[产品信息架构](../product/information-architecture.md)
> 数据边界：[Research Analytics](../data/research-analytics.md)

## 1. 本轮目标

在不降低专业性、不重新计算统计数字、不删除正式成果的前提下，把当前数据成果重组为普通读者
可以快速理解的 Web 产品。完成标准不是“页面更少”，而是用户能识别站点模块、页面归属、时间
口径、数字含义和下一步入口，同时 Coverage Manifest 能证明没有遗漏成果。

## 2. 已实现的信息架构

公开一级入口：

```text
总览 / 项目库 / 数据与趋势 / 分析报告
```

关键路由：

| 模块 | 路由 |
| --- | --- |
| 总览 | `/` |
| 项目库 / 详情 | `/projects`、`/projects/:projectId` |
| 数据首页 | `/analytics` |
| 总体统计 | `/analytics/overview` |
| 月度观察 | `/analytics/monthly` |
| 趋势 / 详情 | `/analytics/trends`、`/analytics/trends/:signalId` |
| 关系 / 详情 | `/analytics/relationships`、`/analytics/relationships/:matrixId` |
| 完整研究数据 | `/analytics/research/*` |
| 报告 / 详情 | `/reports`、`/reports/:reportId` |
| 管理员登录 / 方法 | `/admin/login`、`/admin/data-methodology` |

旧 `/insights/*`、`/trends`、`/landscape`、`/data/research/*` 兼容重定向并保留 query 与 hash。
`/data` 和 `/methodology` 进入管理员登录。TopNav、页脚和公开推荐不含管理员入口。

路由 `meta.navSection` 是一级导航归属的权威来源；数据与趋势、报告详情使用二级导航和面包屑。

## 3. 页面实现

### 总览

`OverviewView` 采用“定位—全貌—变化—报告—最新项目”结构：

- 产品定位和两个核心动作；
- 当前项目数、开发者数、快照日期、最新完整月份；
- 四模块地图；
- 当前分析覆盖、主要领域、活跃状态和 AI 使用快照；
- 关键总体分布与最多四条有效趋势；
- 最新月度/长期趋势报告；
- 八个最新收录项目及分组标签。

首页先获取轻量 `overview.json`，趋势与报告并行渐进加载；ECharts 不阻塞首屏。

### 项目库与详情

`ProjectListItem` 和 Browser Projection 增加：

- `human_need_tags`；
- `technical_domain_tags`；
- `technical_layer_tags`；
- `pricing_models`；
- `monetization_status`；
- `open_source`。

列表以产品、用户、商业、技术、状态分组并允许展开；新增相同维度筛选、URL 状态和 CSV 字段。
详情复用同一标签组件，并继续展示业务、产品、商业、技术、Claim、Evidence、相似项目和未知边界。
模型、Prompt、Run 和内部版本不进入公众页面。

### 数据与趋势

`/analytics` 直接展示真实指标、构成、趋势、最新报告与清晰的下钻动作。新增总体统计和月度观察页面；
趋势、关系、矩阵、关联、图表与研究目录迁移到统一路由，标题改为名词，疑问句只作解释。

共享 `TimeScope` 统一四类时间语义：`snapshot`、`cumulative`、`monthly_increment`、`trend`；共享
`MeaningBoundary` 说明收录时间、样本外推、多标签和因果边界。

### 分析报告

报告成为一级公开入口。列表与 API 过滤 weekly，只显示月度、长期趋势和确有内容的专题成果；
详情保留验证后的正文、数字、Claim、图表、代表项目、替代解释和限制，不显示生产方法和运行元数据。
历史周度资产不删除，管理员完整对账记录其处置。

## 4. 数据契约与完整性

Browser Projection 版本升级到 3.3。Presentation Registry 的四模块固定为
`overview/projects/analytics/reports`。

成果覆盖分成两个投影：

| 文档 | 读者 | 内容 |
| --- | --- | --- |
| `presentation-coverage-summary.json` | 公众 | complete、对象类型数、总数、已处置数 |
| `presentation-coverage.json` | 管理员 | 每类正式结果的数量、入口、层级和说明 |

完整 Manifest 继续作为发布前对账依据。`surfaced > total` 或 complete 与数量不一致会在 Pydantic
契约校验中失败。项目、分析、Claim、Evidence、指标、观测、序列、比较、趋势、矩阵、关联、相似
项目、信号、图表、Dataset、公开报告和历史周报均有明确条目。

公共 Web 投影过滤 weekly，但权威 Macro 资产与数据库记录不删除。公开报告 API 同样过滤 weekly。

## 5. 管理员边界

API 增加独立 `CID_API_ADMIN_TOKEN`，要求至少 32 字符且不得与 `CID_API_WRITE_TOKEN` 相同。以下
文档从公开 current/versioned 文档端点返回 404：

- `analysis-health.json`；
- `data-health.json`；
- `version-history.json`；
- `presentation-coverage.json`。

管理员通过 `/api/v1/admin/web-releases/current/documents/{document_path}` 和 Bearer Token 读取，
响应使用 `private, no-store`。Vue 登录只在 `sessionStorage` 保存令牌，路由守卫保护方法页；生产
环境不得把任一服务端令牌放入 `VITE_*`。

## 6. API/static 兼容

新 Release 直接提供公开覆盖摘要。为了让尚未重新 Compile 的本地 current 数据仍可预览，static
模式在摘要文件不存在时可从旧完整 Manifest 派生同义摘要；连接 API 时不允许此降级，因此线上
公众无法绕过服务端边界。

所有页面继续通过 `serving.ts` 获取 current pointer 和版本文档，不自行拼接业务数据或重算指标。

## 7. 验证矩阵

实现至少通过：

- Schema 导出与契约漂移检查；
- API 管理员鉴权、public 404、weekly 过滤测试；
- Serving 投影数量、Coverage、文档体积与浏览器禁入材料测试；
- Vue 单元测试与 `vue-tsc`；
- Vite 生产构建；
- Playwright 导航、旧路由、项目筛选、报告、数据加载、响应式和下载；
- axe 严重/致命违规为零；
- `.\scripts\cid-insights.ps1 -Phase Verify`。

本轮只改实现、契约、测试和文档。未获得明确授权时，不执行 Compile、PublishOnline、生产数据库
写入、ECS 部署、commit 或 push。

## 阅读界面与报告引用

默认采用冷灰白背景、白色内容面和蓝色交互强调，导航栏可切换深蓝灰色的深色模式。浏览器仅在本机记住选择，兼容旧版深浅偏好。左上角使用几何标志和单行中文名称。正文使用 17–18 px 字号、1.85 倍行高，报告正文最大宽度 790 px。章节定位、点选状态和焦点同时使用位置或形状提示。图表使用与页面联动的画布颜色，保留表格和 CSV。

首页以标题、项目搜索和关键读数为主，不使用装饰插图或密集点阵。领域选项取自 `overview.json` 的 `primary_domain`，可与关键词组合，通过 `domain` 和 `q` 进入项目库。

FastAPI 1.1 新增只读 `GET /api/v1/web-releases/{release_id}/reports/{report_id}/projects`。读取同一版本的公开报告证据及 `projects/references.json`，仅返回引用的项目 ID 和名称，沿用 ProjectReferencePayload 1.0。ETag 同时绑定两份文档，版本路径允许不可变缓存。报告不存在、周报或引用索引缺失时返回 404。仅本地无 API 静态预览沿用公开项目索引。API 1.3 起生产页面不再通过全量名称表兜底，研究表格由分页接口附带当前行示例，中文展开项按批读取项目名称。无需数据库迁移、重新分析或重发数据。

验收时检查 1440、390、320 px 和减少动态偏好。切换主题后核对图例和读数，按领域进入项目库，从章节访问代表项目后返回，确认恢复阅读位置。对照报告正文抽查占比、百分点、方向及极小的 q 值。
