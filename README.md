# Chinese Independent Developer Insights

> 中文名称：中国独立开发者洞察<br>
> 项目简称：CID Insights<br>
> 当前阶段：项目框架与文档基线对齐<br>
> 定位版本：V1.0（2026-07-28）

**把中国独立开发者项目列表，转化为可追踪、可比较、可用于行动的产品与技术洞察。**

Chinese Independent Developer Insights 是一个面向独立开发者的开放洞察平台。项目基于公开的中国独立开发者项目资料，通过数据结构化、语义分析、统计分析和可视化，帮助开发者理解项目解决的问题、服务的用户、使用场景、产品能力和公开技术信号，并持续观察独立产品生态的变化。

本项目与 [`1c7/chinese-independent-developer`](https://github.com/1c7/chinese-independent-developer) 不存在隶属、授权、官方合作或品牌从属关系。

## 项目回答什么

上游项目主要回答：

> 中国独立开发者做过哪些项目？

CID Insights 在可追溯的公开资料基础上进一步回答：

> 这些项目反映了哪些需求、问题、产品方向、技术选择和生态变化？

项目不是简单的软件导航站、项目排行榜或“赚钱机会预测器”，也不把 AI 推断包装成已经验证的事实。

## 核心转化链路

```text
公开项目资料
    ↓
可追溯的结构化数据
    ↓
事实提取与语义标签
    ↓
分类、统计和时间比较
    ↓
证据支持的解释与洞察
    ↓
可浏览、可比较、可行动的产品结果
```

## 当前状态

仓库已经包含一个早期技术原型：

- Python CLI 数据处理流程；
- Markdown 解析和 CSV 输出；
- LLM 辅助项目分析；
- 标签与趋势统计；
- 静态可视化和 Markdown 报告；
- Vue 3 展示平台原型。

现有实现用于验证技术可行性，尚不代表定位文档描述的成熟公共产品。当前主要缺口包括：

- 尚未形成可靠的增量更新和上游变更识别；
- 尚未建立稳定的数据契约、标签治理和质量发布门槛；
- 事实、规则结果、AI 推断和编辑判断尚未完整分离；
- 前端仍包含示例数据和静态洞察文案；
- 项目详情、报告、方法说明和更新日志等核心页面尚未完成；
- 自动化测试、持续集成和发布流程尚未成熟。

完整现状见[当前状态与差距](docs/planning/current-state.md)。

## 当前阶段边界

本轮迭代只对齐项目框架、文档体系、产品边界和后续实现接口，不在缺少功能方案的情况下直接重写现有功能。

目标方案不受遗留实现约束：新数据应用将在 `apps/pipeline` 建设，新 Web 产品将在 `apps/web` 使用 Next.js 建设。现有 Python/Vue 原型只作为测试样本和差异参考，最终将归档或删除。

下一轮功能实现应以用户提供的方案文档为输入，并遵循：

1. [项目定位](docs/product/positioning.md)
2. [产品范围](docs/product/product-scope.md)
3. [系统架构](docs/engineering/architecture.md)
4. [目标技术栈](docs/engineering/target-stack.md)
5. [数据模型](docs/data/data-model.md)
6. [来源、推断与质量规范](docs/data/provenance-and-quality.md)
7. [实施方案输入模板](docs/planning/implementation-input-template.md)

## 文档导航

所有文档的权威入口位于 [docs/README.md](docs/README.md)。

| 主题 | 文档 |
| --- | --- |
| 项目定位 | [项目定位书](docs/product/positioning.md) |
| 产品边界与阶段范围 | [产品范围](docs/product/product-scope.md) |
| 页面与用户任务 | [产品信息架构](docs/product/information-architecture.md) |
| 系统分层与边界 | [系统架构](docs/engineering/architecture.md) |
| 新技术方案 | [目标技术栈](docs/engineering/target-stack.md) |
| 数据实体与契约 | [数据模型](docs/data/data-model.md) |
| 事实、推断和质量 | [来源、推断与质量规范](docs/data/provenance-and-quality.md) |
| 标签定义和变更 | [标签治理](docs/data/taxonomy-governance.md) |
| 内容更新节奏 | [内容运营](docs/operations/content-operations.md) |
| 版本规划 | [路线图](docs/planning/roadmap.md) |
| 当前实现差距 | [当前状态与差距](docs/planning/current-state.md) |
| 定位完整映射 | [项目定位对齐矩阵](docs/planning/alignment-matrix.md) |

## 原型运行说明

> 以下命令对应现有遗留原型，仅用于了解已有能力。它们不是下一阶段架构的最终接口。

环境要求：

- Python 3.10+
- Node.js 18+

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

查看现有 CLI：

```bash
python main.py --help
```

安装并启动现有前端原型：

```bash
cd frontend
npm ci
npm run dev
```

已知运行问题和验证状态记录在[当前状态与差距](docs/planning/current-state.md)，不应以 README 中的命令存在为“流水线已经可生产运行”的证明。

## 设计原则

- 结果优先：先回答用户问题，再提供证据和细节。
- 证据伴随结论：重要结论必须能回到统计、项目或原始资料。
- 事实与推断分离：不同证据类型必须在数据和界面上可识别。
- 保留上下文：展示样本量、时间范围、口径、来源和更新时间。
- 少而有效：一个能回答问题的图表优于十个没有解释的图表。
- 可持续维护：无法稳定更新和验证的能力不作为核心能力。
- 克制表达：不把有限样本扩张为完整市场结论。

## 参与贡献

欢迎贡献：

- 数据解析规则和回归样本；
- 标签定义、同义词和迁移建议；
- 数据质量规则；
- 可追溯的统计与洞察方法；
- 产品信息架构和可访问性改进；
- 文档纠错与案例补充。

提交改动前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 数据与品牌声明

- 原始项目资料的权利归原作者和上游项目贡献者所有。
- CID Insights 应保留来源、抓取时间和源版本信息。
- AI 或规则推断不等于项目作者确认的事实。
- 本项目不对项目收入、商业成绩、成功概率或开发者能力作权威判断。

## License

[MIT](LICENSE)
