# 项目定位对齐矩阵

> 目的：确认 V1.1 定位与实施设计都有明确承载，并区分“框架已建立”和“业务功能已实现”。

## 状态说明

- **已对齐**：已有权威框架文档；
- **框架已实现**：工程入口、契约或视觉骨架可运行；
- **待实现**：目标清楚，但当前代码未达到；
- **历史验证**：已删除原型曾验证过部分能力，可从 Git 历史追溯。

| 定位章节 | 仓库承载 | 框架状态 | 功能状态 |
| --- | --- | --- | --- |
| 1. 文档目的 | [文档中心](../README.md)、[ADR 0001](../adr/0001-positioning-as-decision-baseline.md) | 已对齐 | 不适用 |
| 2. 项目背景 | [项目定位](../product/positioning.md#2-背景与上游关系) | 已对齐 | 不适用 |
| 3. 项目定位 | [项目定位](../product/positioning.md#3-核心定位)、根 README | 已对齐 | 真实纵向闭环已运行，覆盖率仍在扩大 |
| 4. 使命与愿景 | [项目定位](../product/positioning.md#4-使命愿景与价值观) | 已对齐 | 长期 |
| 5. 核心问题 | [产品范围](../product/product-scope.md)、[信息架构](../product/information-architecture.md) | 已对齐 | 搜索、结构化分析、比较和证据下钻已实现；长期趋势仍受样本限制 |
| 6. 目标用户 | [项目定位](../product/positioning.md#5-目标用户) | 已对齐 | 待用户研究验证 |
| 7. 核心用户任务 | [项目定位](../product/positioning.md#6-核心用户任务)、[信息架构](../product/information-architecture.md) | 已对齐 | 观察与探索可用；聚合洞察按样本门槛渐进发布 |
| 8. 价值主张 | [项目定位](../product/positioning.md#7-核心价值主张) | 已对齐 | 待验证 |
| 9. 产品边界 | [产品范围](../product/product-scope.md) | 已对齐 | 现有文案待后续清理 |
| 10. 数据范围与关系 | [数据模型](../data/data-model.md)、[分析快照](../data/analytical-snapshot.md)、[系统架构](../engineering/architecture.md) | 已对齐 | 四板面真实数据、身份复核和持久分析层已运行 |
| 11. 分析维度 | [标签治理](../data/taxonomy-governance.md)、[数据模型](../data/data-model.md) | 已对齐 | 受控词表与复核机制已运行，仍需扩大样本和治理覆盖 |
| 12. 目标产品形态 | [系统架构](../engineering/architecture.md)、[V1.1 设计](../design/data-aggregation-analysis-presentation.md) | 已对齐 | 框架已实现 |
| 13. 核心产品模块 | [信息架构](../product/information-architecture.md)、[视觉框架](../design/frontend-visual-framework.md) | 已对齐 | 8 个核心路由已接入真实数据并完成浏览器回归 |
| 14. 当前实现基础 | [当前状态与差距](current-state.md) | 已对齐 | 框架已实现 |
| 15. 下一阶段方向 | [路线图](roadmap.md) | 已对齐 | 持续真实回填、周期报告与生产托管激活 |
| 16. 日常内容维护 | [内容运营](../operations/content-operations.md)、[运行手册](../operations/daily-production-runbook.md) | 已对齐 | 本地定时任务、恢复门禁、复核和原子发布已运行 |
| 17. 结果呈现升级 | [V1.1 设计](../design/data-aggregation-analysis-presentation.md)、[视觉框架](../design/frontend-visual-framework.md) | 已对齐 | 真实数据页面、图表、下钻和报告样本已实现 |
| 18. 产品设计原则 | [项目定位](../product/positioning.md#15-产品设计原则)、根 README | 已对齐 | 核心页面已完成桌面、移动端、无障碍与载荷回归 |
| 19. 差异化定位 | [项目定位](../product/positioning.md#2-背景与上游关系)、[产品范围](../product/product-scope.md#4-明确非目标) | 已对齐 | 待产品验证 |
| 20. 内容质量标准 | [来源、推断与质量](../data/provenance-and-quality.md)、[内容运营](../operations/content-operations.md) | 已对齐 | Schema、证据、来源快照、taxonomy 与人工复核门槛已运行 |
| 21. 成功指标 | [项目定位](../product/positioning.md#17-成功指标) | 已对齐 | 待埋点方案 |
| 22. 阶段规划 | [路线图](roadmap.md) | 已对齐 | 阶段 0 完成，阶段 1 持续扩大覆盖和运营稳定性 |
| 23. 当前优先级 | [产品范围](../product/product-scope.md)、[路线图](roadmap.md) | 已对齐 | P0 主链路与公开成果仓库已建立；个人博客子域名和受控摘要更新待实现 |
| 24. 品牌与表达 | [项目定位](../product/positioning.md#20-品牌与表达)、[视觉框架](../design/frontend-visual-framework.md) | 已对齐 | 视觉框架已实现 |
| 25. 对外介绍 | 根 [README](../../README.md)、[项目定位](../product/positioning.md#21-对外表达) | 已对齐 | 已用于文档 |
| 26. 定位总结 | [项目定位](../product/positioning.md#22-定位总结)、[ADR 0001](../adr/0001-positioning-as-decision-baseline.md) | 已对齐 | 长期 |

## 横向规范

| 横向问题 | 权威文档 |
| --- | --- |
| 事实、推断和编辑判断 | [ADR 0002](../adr/0002-separate-facts-and-inferences.md)、[质量规范](../data/provenance-and-quality.md) |
| 数据实体和版本 | [数据模型](../data/data-model.md)、[分析快照](../data/analytical-snapshot.md) |
| 项目身份、别名与去重复核 | [数据模型](../data/data-model.md#61-projectidentitydecision)、[质量规范](../data/provenance-and-quality.md) |
| 标签定义与迁移 | [标签治理](../data/taxonomy-governance.md) |
| 模块和数据流 | [系统架构](../engineering/architecture.md) |
| 目标技术选型 | [目标技术栈](../engineering/target-stack.md)、[ADR 0004](../adr/0004-static-first-data-product.md) |
| 私有生产与公开成果边界 | [ADR 0007](../adr/0007-private-production-public-publication.md) |
| 目录边界 | [目标仓库结构](../engineering/repository-structure.md) |
| 自动化验证 | [测试策略](../engineering/testing.md) |
| 批次、发布和回滚 | [发布管理](../operations/release-management.md) |
| 下一轮方案 | [实施方案输入模板](implementation-input-template.md) |
| Agent 研究与程序分析 | [ADR 0005](../adr/0005-agent-research-deterministic-analytics.md) |
| Web 与可视化 | [ADR 0006](../adr/0006-vue-vite-echarts-web-framework.md) |

## 结论

定位 V1.0 与实施设计 V1.1 已形成闭环，真实数据、Agent 研究、确定性分析、持久分析
快照和核心产品页面已经打通。Pages 发布框架已通过子路径与深链回归，但尚未启用
生产站点；分析覆盖率、周期报告与生产托管激活仍以
[当前状态与差距](current-state.md)为准；多次真实运行不等于长期内容积累已经完成。
