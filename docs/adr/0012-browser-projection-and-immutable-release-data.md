# ADR 0012：Browser Projection 与不可变 Release 数据

> 状态：已接受
> 日期：2026-08-11

## 背景

完整 Serving Analytics 包含研究观察、关联规则、项目集合和全部下钻引用，适合 RDS 持久化与
离线复算，不适合在页面首次访问时整体传给浏览器。项目库也不应为了显示第一页而下载全部项目。

## 决策

1. `PublishOnline` 将完整 `analytics.json` 提交到 RDS Analytics 层；Web Release 只接收由
   `publish_frontend_bundle` 生成并通过 Manifest 校验的 Browser Projection。
2. Browser Projection 禁止 `canonical.json`、`projects.json`、完整 observations 和
   association rules；每个发布文档不超过 500 KB。
3. 项目库发布目录、50 项分页、350 项搜索分片和按项目详情；搜索分片与 CSV 只在用户实际搜索、
   筛选或导出时读取。项目详情内嵌相关项目名称，不依赖全局索引。
4. Analytics 按 Overview、Trends、Landscape、单 Chart Dataset 和 50 行下钻分片发布；图表接近
   可视区域时加载，下钻数据只在交互后加载。
5. `/web-releases/current` 使用 ETag 与 `no-cache` 检查最新指针；带 `release_id` 的文档 URL 使用
   一年不可变缓存。浏览器优先呈现缓存 Release，并在后台发现新 Release 后自动切换。
6. RDS 以 `web_release_documents` 保存 Release 到文档哈希的映射，以
   `web_release_document_blobs` 按 SHA-256 去重正文。旧版本 URL 不改写，内容相同的文档不重复存储。

## 结果

在线请求不执行统计；页面只加载当前任务所需的预计算数据。新 Release 通过指针切换，旧页面可
继续读取其不可变版本；发布失败不会污染当前版本。代价是增加投影编译、分片 Manifest 和版本映射，
这些均由确定性程序与数据库约束维护。
