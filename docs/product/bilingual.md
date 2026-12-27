# CID Insights 中英文站点

中文沿用根路径，英文使用 `/en/` 和同路径的详情页。两种语言共用一个 Web 镜像、一个 API 和同一个公开数据版本。管理端仅有中文。访问者通过导航切换语言，浏览器整页打开另一版相同路径，带上查询参数和片段。主题使用现有偏好。语言由 URL 决定，不自动按 IP 或浏览器语言跳转。

## 公开内容

- `apps/web/src/locale.ts` 和 Vue Router 管理地址。站内英文路由以 `/en` 为 history 基址。数据请求继续走应用根路径下的 Web Release API 或本地公开数据。
- `apps/web/src/english/resolve.ts` 将同一份公开投影用于 Vue 和 Nginx 首屏。只展示已有统计，项目检索复用 project-explorer，表格和 CSV 共用筛选。筛选依赖浏览器加载搜索分片。项目名、作者名及来源保留原文。英文页提供独立编排的阅读视图，中文站仍提供完整研究正文和原有交互。
- `catalog.ts` 管理面向读者的页面与字段用语。新增的公共页面要同时定义英文的页面意图、导航、首屏内容和错误状态。动态字段须通过 `html.ts` 的转义函数，不能直接拼入 HTML。属性一律双引号。公开详情和资源 ID 先验证再加载。
- `editions.ts` 管理已核对的项目简介与英文报告摘要。项目译文绑定项目 ID 及公开 one_sentence 的文本指纹。按 Unicode 码点依次累加 `hash = (hash * 31 + codePoint) >>> 0`，初始值为 0。指纹只用于检测文案变化。过期或未收录时显示结构化用途、用户、技术和来源，并提供中文原文入口。
- 英文报告使用 `apps/web/src/english/reports.json`。API 镜像和 Web 镜像从同一份文件构建，维护报告译文时两者需同批更新。每份稿件绑定 report_id、generated_at 和标题、摘要、时间窗口与限制的文本指纹，逐条发现以 claim_id 对应英文段落。单条指纹的输入为分组键、标题、陈述、注意事项、引用项目和限制组成的紧凑 JSON 数组。组内排序改变可继续使用，条目缺失、重复、原文变化或版本失配时回退为中文入口并移除英文索引。报告详情按需获取相关项目名称，旧服务仅在 404 时回退全量名称表。
- 更新项目说明只需重建 Web。较长的项目解读还绑定对应 analysis_id。图表、计数、样本与窗口只读当前公开投影。英文趋势标题与摘要使用实际周或月窗口，保留各期分子、分母、占比和证据等级。
- 可索引页面使用本语言 canonical。完整对应的目录、分页、可索引趋势和已有英文摘要的报告提供自指和相互指向的 zh-CN/en hreflang。技术下钻、筛选、观察级趋势与未完整翻译的英文项目详情保留 noindex。API 站点地图收录英文一级入口、合格趋势与通过上述校验的英文报告。项目库无筛选时沿用投影顺序，第一页提供每十页及末页直链。

首响应由 Nginx 提供可读 HTML。Vue 只在首批主内容就绪后移除摘要，首批加载有错误时保留摘要及重试入口。可选的次级图表和报告不会阻塞首页。

## 验证

运行仓库 Verify 后，用 `tests/product/compose.seo.yml` 的本地容器验证 Nginx 与 Vue。常规预览可测试浏览器内导航，无法验证 HTTP 状态和原始 HTML。先确认本地公开数据存在，测试夹具目录 `.local/seo-check/` 中的 mode 为 a。以下步骤只作用于本机。

```powershell
docker compose -f tests/product/compose.seo.yml up -d --build
$env:CID_WEB_BASE_URL = 'http://127.0.0.1:43881'
Push-Location apps/web
npm run test:e2e -- e2e/bilingual.spec.ts e2e/seo-container.spec.ts --workers=2
Pop-Location
uv run python tests/product/check_local_seo.py
docker compose -f tests/product/compose.seo.yml down
```

最后的地址检查会短暂切换本地夹具到异常模式并恢复。不要与其他使用该端口的验收并发。发布使用既有中国大陆单源站应用流程。
