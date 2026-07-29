# ADR-0006：Vue 3、Vite 与 ECharts 作为 Web 框架

- 状态：Accepted
- 日期：2026-07-29
- 更新：ADR-0004 中关于 Next.js / Observable Plot 的暂定选择

## 背景

V1.1 明确产品首阶段为静态数据产品，需要成熟的交互式图表、分析型数据表、URL 筛选和现代视觉框架。项目已有 Vue 经验，最新实施方案明确 Vue 3、Vite 与 ECharts。

## 决策

使用：

- Vue 3 Composition API；
- TypeScript 严格模式；
- Vite 静态构建；
- Apache ECharts 模块化加载、SVG Renderer 与 ARIA；
- CSS 变量实现产品级视觉令牌；
- 版本化 serving bundle 作为唯一数据入口。

首阶段不建设 Express、SSR 或在线 API。

## 后果

正面：

- 与最新实施方案一致；
- 图表类型和交互能力覆盖趋势、构成、矩阵和局部关系；
- 静态构建部署简单；
- 现有团队技术迁移成本较低。

约束：

- 搜索引擎可发现性需要静态生成或预渲染策略补充；
- ECharts 必须显式启用 ARIA，并提供 HTML 文字替代；
- 指标计算不能进入前端图表组件；
- 大型依赖必须模块化导入并持续检查 bundle。
