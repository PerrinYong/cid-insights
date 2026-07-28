# CID Insights 前端原型

当前目录是 2025 年形成的 Vue 3 展示原型，用于验证首页、项目、标签、趋势和 Chart.js 图表。

## 当前状态

- 首页部分图表读取统计 JSON；
- 首页关键指标仍为静态值；
- 项目页面使用硬编码示例数据；
- 趋势洞察文案为静态内容；
- 尚无项目详情、洞察报告、方法和更新日志页面；
- 当前数据读取方式不是目标发布契约。

它不能被视为已经与最新项目定位对齐的公共产品。

## 启动遗留原型

```bash
npm ci
npm run dev
```

## 下一轮实现基线

该目录不会作为目标前端继续扩展。下一轮在 `apps/web` 创建 Next.js 产品；本目录只作为遗留参考，后续归档或删除。

新前端应遵循：

- [产品信息架构](../docs/product/information-architecture.md)
- [产品范围](../docs/product/product-scope.md)
- [数据模型](../docs/data/data-model.md)
- [来源、推断与质量规范](../docs/data/provenance-and-quality.md)
- [系统架构](../docs/engineering/architecture.md)
- [目标技术栈](../docs/engineering/target-stack.md)
- [测试策略](../docs/engineering/testing.md)

在发布契约完成前，不应继续向组件中增加新的硬编码指标或洞察结论。
