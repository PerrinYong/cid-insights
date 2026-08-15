# CID Insights Web

Vue 3 + TypeScript + Vite + Apache ECharts 的独立前端应用。

当前版本实现：

- Overview、Discover、Projects、Project、Trends、Landscape、Reports、Methodology 路由；
- 现代编辑型数据产品视觉令牌；
- ECharts SVG 与 ARIA 基础；
- 事实、代码证据、分析推断和编辑洞察的视觉语义；
- 版本化真实上游项目索引和确定性指标；
- 通过审核的项目分析与证据详情；
- 项目名称、开发者、描述性使用场景与标签的全文搜索，四种稳定排序、十类组合筛选、
  分页、URL 查询状态和包含使用场景的排序后筛选结果 CSV 导出；
- 样本门槛约束的趋势候选、交叉矩阵和相似项目入口；
- 首页聚合观察、确定性近期项目报告，以及图谱到项目的下钻路径；
- 所有 ECharts 图表的数据表替代视图和安全 CSV 下载；
- 桌面与移动端响应式；
- Playwright 与 axe 浏览器回归。
- 50 项项目首屏分页、懒加载搜索分片和按需 CSV；项目详情只请求当前项目；
- Overview、Trends、Landscape 与独立 Chart Dataset 分区加载，图表和下钻渐进呈现；
- current ETag 校验、版本化不可变数据 URL、浏览器缓存优先和新 Release 自动切换。

生产环境通过 `VITE_CID_API_BASE_URL` 读取独立 CID Insights API。未配置该变量时，开发和
回归测试继续读取 `public/data` 中的本地 Serving 快照，便于在没有 RDS 的情况下预览。

```bash
npm install
npm run dev
npm run build
npm run test:e2e
```

连接本地后端：

```powershell
$env:VITE_CID_API_BASE_URL = "http://127.0.0.1:8080"
npm run dev
```

API 模式下，前端构建物与数据版本独立发布；上线新数据无需重新构建前端。静态回退模式仍是
构建时快照，发布新的本地 Serving 数据后需要重新执行 `npm run build`。

生产 Browser Projection 不包含完整 `analytics.json`、`canonical.json`、`projects.json`、
observations 或 association rules，且每个 JSON 不超过 500 KB。完整 Analytics 只进入 RDS
Analytics 层。

## 代码边界

- `src/types/serving.ts`：浏览器 Serving JSON 的只读契约；
- `src/data/serving-client.ts`：API / 静态回退请求、版本解析和请求缓存；
- `src/data/serving-presentation.ts`：Serving 数据到组件展示模型的纯映射；
- `src/data/serving.ts`：兼容既有导入路径的稳定门面；
- `src/router/routes.ts`：路由声明、兼容重定向和页面元数据；
- `src/router/index.ts`：Router 装配、管理员访问守卫和浏览器元数据同步。
