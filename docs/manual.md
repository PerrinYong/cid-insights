# 遗留原型操作说明

本文件只描述已经冻结的 2025 年原型。原型保存在
`legacy/2025-prototype/`，仅用于历史回溯，不再作为当前产品的数据源或执行入口。

当前 Agent 驱动框架的开发与验证命令请阅读
[开发说明](engineering/development.md)和[每日运行手册](../automation/runbooks/daily-cycle.md)。

## 环境准备

```bash
cd legacy/2025-prototype/pipeline
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 现有命令

```text
python main.py --help
python main.py list
python main.py fetch
python main.py parse
python main.py analyze
python main.py statistics
python main.py visualize
python main.py llmreport
python main.py pipeline
```

## 重要限制

- 遗留流水线存在已知接线问题，不能视为生产可用。
- 遗留抓取路径可能落后于上游仓库结构。
- 遗留分析仍依赖批量 DeepSeek 调用，不符合当前架构决策。
- 遗留缓存没有形成跨批次、版本化的复用机制。
- 遗留测试目录不构成正式自动化测试套件。
- 遗留前端使用旧技术栈，页面内容包含历史示例数据。

执行前请先阅读[当前状态与差距](planning/current-state.md)。
