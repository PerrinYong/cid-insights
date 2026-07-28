# 项目定位对齐矩阵

> 目的：确认 V1.0 定位书的每个主题在仓库中都有明确承载，并区分“文档已对齐”和“功能已实现”。

## 状态说明

- **已对齐**：已有权威框架文档；
- **待方案**：需要下一轮功能方案确定技术和交互；
- **待实现**：目标清楚，但当前代码未达到；
- **原型**：现有代码验证过部分能力。

| 定位章节 | 仓库承载 | 框架状态 | 功能状态 |
| --- | --- | --- | --- |
| 1. 文档目的 | [文档中心](../README.md)、[ADR 0001](../adr/0001-positioning-as-decision-baseline.md) | 已对齐 | 不适用 |
| 2. 项目背景 | [项目定位](../product/positioning.md#2-背景与上游关系) | 已对齐 | 不适用 |
| 3. 项目定位 | [项目定位](../product/positioning.md#3-核心定位)、根 README | 已对齐 | 待实现 |
| 4. 使命与愿景 | [项目定位](../product/positioning.md#4-使命愿景与价值观) | 已对齐 | 长期 |
| 5. 核心问题 | [产品范围](../product/product-scope.md)、[信息架构](../product/information-architecture.md) | 已对齐 | 待实现 |
| 6. 目标用户 | [项目定位](../product/positioning.md#5-目标用户) | 已对齐 | 待用户研究验证 |
| 7. 核心用户任务 | [项目定位](../product/positioning.md#6-核心用户任务)、[信息架构](../product/information-architecture.md) | 已对齐 | 待实现 |
| 8. 价值主张 | [项目定位](../product/positioning.md#7-核心价值主张) | 已对齐 | 待验证 |
| 9. 产品边界 | [产品范围](../product/product-scope.md) | 已对齐 | 现有文案待后续清理 |
| 10. 数据范围与关系 | [数据模型](../data/data-model.md)、[系统架构](../engineering/architecture.md) | 已对齐 | 原型 |
| 11. 分析维度 | [标签治理](../data/taxonomy-governance.md)、[数据模型](../data/data-model.md) | 已对齐 | 原型，待治理 |
| 12. 目标产品形态 | [系统架构](../engineering/architecture.md) | 已对齐 | 待实现 |
| 13. 核心产品模块 | [信息架构](../product/information-architecture.md) | 已对齐 | 部分界面原型 |
| 14. 当前实现基础 | [当前状态与差距](current-state.md)、[遗留操作说明](../manual.md) | 已对齐 | 原型 |
| 15. 下一阶段方向 | [路线图](roadmap.md) | 已对齐 | 待方案 |
| 16. 日常内容维护 | [内容运营](../operations/content-operations.md)、[发布管理](../operations/release-management.md) | 已对齐 | 待实现 |
| 17. 结果呈现升级 | [信息架构](../product/information-architecture.md)、[产品范围](../product/product-scope.md) | 已对齐 | 待实现 |
| 18. 产品设计原则 | [项目定位](../product/positioning.md#14-产品设计原则)、根 README | 已对齐 | 待逐页验收 |
| 19. 差异化定位 | [项目定位](../product/positioning.md#2-背景与上游关系)、[产品范围](../product/product-scope.md#4-明确非目标) | 已对齐 | 待产品验证 |
| 20. 内容质量标准 | [来源、推断与质量](../data/provenance-and-quality.md)、[内容运营](../operations/content-operations.md) | 已对齐 | 待实现 |
| 21. 成功指标 | [项目定位](../product/positioning.md#16-成功指标) | 已对齐 | 待埋点方案 |
| 22. 阶段规划 | [路线图](roadmap.md) | 已对齐 | 阶段 0 |
| 23. 当前优先级 | [产品范围](../product/product-scope.md)、[路线图](roadmap.md) | 已对齐 | 待方案 |
| 24. 品牌与表达 | [项目定位](../product/positioning.md#19-品牌与表达)、[信息架构](../product/information-architecture.md) | 已对齐 | 待视觉方案 |
| 25. 对外介绍 | 根 [README](../../README.md)、[项目定位](../product/positioning.md#20-对外表达) | 已对齐 | 已用于文档 |
| 26. 定位总结 | [项目定位](../product/positioning.md#21-定位总结)、[ADR 0001](../adr/0001-positioning-as-decision-baseline.md) | 已对齐 | 长期 |

## 横向规范

| 横向问题 | 权威文档 |
| --- | --- |
| 事实、推断和编辑判断 | [ADR 0002](../adr/0002-separate-facts-and-inferences.md)、[质量规范](../data/provenance-and-quality.md) |
| 数据实体和版本 | [数据模型](../data/data-model.md) |
| 标签定义与迁移 | [标签治理](../data/taxonomy-governance.md) |
| 模块和数据流 | [系统架构](../engineering/architecture.md) |
| 目标技术选型 | [目标技术栈](../engineering/target-stack.md)、[ADR 0004](../adr/0004-static-first-data-product.md) |
| 目录迁移 | [目标仓库结构](../engineering/repository-structure.md) |
| 自动化验证 | [测试策略](../engineering/testing.md) |
| 批次、发布和回滚 | [发布管理](../operations/release-management.md) |
| 下一轮方案 | [实施方案输入模板](implementation-input-template.md) |

## 结论

定位 V1.0 的产品框架已经在仓库文档中形成闭环。功能状态仍以[当前状态与差距](current-state.md)为准；本矩阵不能被解释为目标功能已经实现。
