# Changelog

本项目使用清晰、可审计的变更记录。尚未发布的改动放在 `Unreleased`。

## Unreleased

### Framework

- 将 V1.1 数据聚合、Agent 分析与结果呈现设计设为实施基线。
- 建立 `apps/pipeline`，包含 Analysis Job、Project Analysis 2.0、Evidence、Agent Run 和 Bundle 校验。
- 建立每日运行状态机、幂等运行目录、版本化来源、taxonomy、质量、Prompt 与日程配置。
- 建立 Codex / ChatGPT Scheduled task 持久提示词和每日运行手册。
- 建立 `packages/contracts/schema` 作为生成的公共 JSON Schema。
- 建立合成分析夹具、Pytest 和 GitHub Actions 质量门槛。
- 实现固定 Git revision 的四板面来源快照、文件 SHA-256 校验和和路径边界检查。
- 实现上游 Markdown 记录解析、URL 规范化、稳定身份与显式解析质量问题。
- 实现新增、描述、状态、链接、移动、移除和纯格式变化检测。
- 实现增量 Analysis Job 生成；相同来源 revision 再运行不产生重复研究任务。
- 使用真实上游 revision `72ffe85d` 验证 2,755 条项目项中的 2,752 条结构化保留。

### Web

- 建立 Vue 3 + TypeScript + Vite + Apache ECharts 新应用。
- 实现 Overview、Discover、Projects、Project、Trends、Landscape、Reports 与 Methodology 视觉框架。
- 建立现代编辑型数据产品令牌、SVG 图表、ARIA 基础、响应式与状态语义。
- 对所有合成指标和项目显示明确的框架演示数据提示。

### Architecture

- 正式以“Agent 负责理解，程序负责计算”替代 DeepSeek 逐项目批量标签。
- 从当前工作树移除旧 Python / DeepSeek / CSV / Chart.js / Express 原型，历史仍可通过 Git 追溯。
- 用 Vue 3、Vite 与 ECharts 替代文档阶段暂定的 Next.js 与 Observable Plot。
- 保持静态优先、DuckDB + Parquet、Pydantic 与版本化 serving bundle 方向。
- 将契约模型与契约文件操作收敛到 `cid_insights.contracts`，移除含糊且无独立实现的 `services` 层。
- 明确前端图表注册、分析状态、演示数据和展示类型的模块名称与归属。

### Maintenance

- 修正过宽的 `lib/` 忽略规则，确保前端必要源码进入版本控制。
- 删除重复字体、占位编辑器规则以及旧原型操作说明。
- 清理可重建的依赖目录、构建输出和 Python/测试缓存。

### Documentation

- 新增 V1.1 数据聚合、分析与结果呈现设计。
- 新增前端视觉框架、ADR-0005 和 ADR-0006。
- 对齐系统架构、技术栈、数据模型、内容运营、路线图、当前状态与文档导航。

### Not included

- 尚未创建正式 Scheduled task 或运行真实项目研究。
- 尚未实现 DuckDB 指标、serving bundle、真实前端数据和生产部署。
