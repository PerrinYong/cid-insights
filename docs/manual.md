# 遗留原型操作说明

本文件只描述当前仓库中的早期原型。目标架构、最终 CLI 和部署方式将在功能方案确认后实施。

## 环境准备

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

## 现有命令

```bash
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

- 当前完整流水线存在已知接线问题，不能视为生产可用。
- 当前抓取路径可能落后于上游仓库结构。
- 当前分析缓存没有形成跨批次、版本化的复用机制。
- 当前测试目录不构成正式自动化测试套件。
- 前端项目列表和部分洞察文案仍为示例数据。

执行前请先阅读[当前状态与差距](planning/current-state.md)。
