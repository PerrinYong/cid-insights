# CID Insights Web

Vue 3 + TypeScript + Vite + Apache ECharts 的静态优先数据产品。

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

当前版本不提供在线 API、分享、周期报告或生产托管。

```bash
npm install
npm run dev
npm run build
npm run test:e2e
```

发布新的 serving 数据后必须重新执行 `npm run build`，再运行浏览器回归或部署；
`dist/` 是构建时快照，不会自动读取随后生成的 `public/data`。
