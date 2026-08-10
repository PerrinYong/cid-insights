# 项目定位对齐矩阵

> 目的：确认 V1.5 定位与当前实现都有明确承载，并区分“已实现”“运营中”和“规划”。

## 状态说明

- **已对齐**：已有权威框架文档；
- **框架已实现**：工程入口、契约或视觉骨架可运行；
- **待实现**：目标清楚，但当前代码未达到；
- **历史验证**：已删除原型曾验证过部分能力，可从 Git 历史追溯。

| 定位章节 | 仓库承载 | 框架状态 | 功能状态 |
| --- | --- | --- | --- |
| 1. 文档目的 | [文档中心](../README.md)、[ADR 0001](../adr/0001-positioning-as-decision-baseline.md) | 已对齐 | 不适用 |
| 2. 项目背景 | [项目定位](../product/positioning.md#2-背景与上游关系) | 已对齐 | 不适用 |
| 3. 项目定位 | [项目定位](../product/positioning.md#3-核心定位)、根 README | 已对齐 | 真实纵向闭环已运行，初始 2,725 个项目已全覆盖 |
| 4. 使命与愿景 | [项目定位](../product/positioning.md#4-使命愿景与价值观) | 已对齐 | 长期 |
| 5. 核心问题 | [产品范围](../product/product-scope.md)、[信息架构](../product/information-architecture.md) | 已对齐 | 搜索、结构化分析、比较和证据下钻已实现；长期趋势仍受样本限制 |
| 6. 目标用户 | [项目定位](../product/positioning.md#5-目标用户) | 已对齐 | 待用户研究验证 |
| 7. 核心用户任务 | [项目定位](../product/positioning.md#6-核心用户任务)、[信息架构](../product/information-architecture.md) | 已对齐 | 观察与探索可用；聚合洞察按样本门槛渐进发布 |
| 8. 价值主张 | [项目定位](../product/positioning.md#7-核心价值主张) | 已对齐 | 待验证 |
| 9. 产品边界 | [产品范围](../product/product-scope.md) | 已对齐 | 现有文案待后续清理 |
| 10. 数据范围与关系 | [数据模型](../data/data-model.md)、[分析快照](../data/analytical-snapshot.md)、[系统架构](../engineering/architecture.md) | 已对齐 | 四板面真实数据、身份复核和持久分析层已运行 |
| 11. 分析维度 | [标签治理](../data/taxonomy-governance.md)、[数据模型](../data/data-model.md) | 已对齐 | Project Analysis 2.2 / Taxonomy 2026.2 双视角已覆盖初始全量，治理持续进行 |
| 12. 目标产品形态 | [系统架构](../engineering/architecture.md)、[V1.1 设计](../design/data-aggregation-analysis-presentation.md) | 已对齐 | 框架已实现 |
| 13. 核心产品模块 | [信息架构](../product/information-architecture.md)、[视觉框架](../design/frontend-visual-framework.md) | 已对齐 | 8 个核心路由已接入真实数据并完成浏览器回归 |
| 14. 当前实现基础 | [当前状态与差距](current-state.md) | 已对齐 | 框架已实现 |
| 15. 下一阶段方向 | [路线图](roadmap.md) | 已对齐 | 增量维护、首份当前契约宏观报告验证、周期内容与最新 Web Release 发布 |
| 16. 日常内容维护 | [日常操作](../operations/日常操作.md) | 已对齐 | 手动控制面、恢复门禁、复核和原子发布已运行 |
| 17. 结果呈现升级 | [V1.1 设计](../design/data-aggregation-analysis-presentation.md)、[视觉框架](../design/frontend-visual-framework.md) | 已对齐 | 真实数据页面、图表、下钻和报告样本已实现 |
| 18. 产品设计原则 | [项目定位](../product/positioning.md#15-产品设计原则)、根 README | 已对齐 | 核心页面已完成桌面、移动端、无障碍与载荷回归 |
| 19. 差异化定位 | [项目定位](../product/positioning.md#2-背景与上游关系)、[产品范围](../product/product-scope.md#4-明确非目标) | 已对齐 | 待产品验证 |
| 20. 内容质量标准 | [来源、推断与质量](../data/provenance-and-quality.md)、[运行与质量参考](../operations/运行质量与恢复参考.md) | 已对齐 | Schema、证据、来源快照、taxonomy 与人工复核门槛已运行 |
| 21. 成功指标 | [项目定位](../product/positioning.md#17-成功指标) | 已对齐 | 待埋点方案 |
| 22. 阶段规划 | [路线图](roadmap.md) | 已对齐 | 数据基础和初始全量覆盖完成；稳定内容运营仍在推进 |
| 23. 当前优先级 | [产品范围](../product/product-scope.md)、[路线图](roadmap.md) | 已对齐 | ECS/RDS/Web Beta 已建立；最新数据发布、周期报告和受控摘要更新待完成 |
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
| 批次、发布和回滚 | [运行与质量参考](../operations/运行质量与恢复参考.md)、[构建与部署](../operations/构建与部署.md) |
| 下一轮方案 | [实施方案输入模板](implementation-input-template.md) |
| Agent 研究与程序分析 | [ADR 0005](../adr/0005-agent-research-deterministic-analytics.md) |
| Web 与可视化 | [ADR 0006](../adr/0006-vue-vite-echarts-web-framework.md) |

## 结论

定位 V1.5 与当前实现已经形成闭环：真实数据、2,725 个双视角项目 Insight、确定性分析、
RDS 持久化、FastAPI、Vue Web 和个人博客子域名均已打通。线上 current Web Release 仍落后于
本地最新全覆盖版本，首份当前契约 Macro Insight 仍待生成和确定性验证，稳定周/月内容节奏和生产恢复能力
尚未完成。准确状态以[当前状态与差距](current-state.md)和
[执行进度](../operations/执行进度.md)为准。
