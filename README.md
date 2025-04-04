# Chinese Independent Developer Insights

Chinese Independent Developer Insights 是一个基于开源项目[chinese-independent-developer](https://github.com/1c7/chinese-independent-developer) 的分析工具，旨在通过 AI 技术对独立开发者的项目进行深入分析，了解他们的需求来源、实现的功能、解决的问题和可能采用的技术栈等。该项目为开发者提供了一站式的分析平台，帮助他们跟进前沿技术、洞察市场需求，并为创新创造提供启发。（声明：本产品与 chinese-independent-developer 项目无隶属关系）

目标(Private)：
- 为独立开发者提供启发，拓展项目视野
- 提供数据分析服务，推动独立开发者生态的繁荣

## Features
-  数据标准化为结构化 CSV/JSON 
-  AI 多维度自动分析 
-  标签化分类
-  统计数据生成
-  LLM 自动生成深度分析报告
-  基于统计数据的可视化图表

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 配置LLM API

1. 复制配置文件模板

```bash
cp config.json.example config.json
```

2. 编辑`config.json`文件，填入您的API密钥

### 运行完整流程

```bash
# 基础数据处理流程
python main.py pipeline

# 包含报告生成和可视化的完整流程
python main.py pipeline --include-reports
```

以上命令将自动执行以下步骤：
1. 从GitHub获取最新数据
2. 解析数据为结构化格式
3. 使用AI进行项目分析
4. 生成统计数据和分析报告 (需要使用 --include-reports 参数)
5. 基于统计数据生成可视化图表 (使用 --no-visualization 可跳过此步骤)

您也可以单独执行各个步骤：

```bash
# 数据获取
python main.py fetch

# 数据解析
python main.py parse

# 项目分析
python main.py analyze

# 生成报告和统计数据
python main.py report

# 基于统计数据生成可视化图表
python main.py visualize
```

### 新的处理流程

本项目最新版本改进了处理流程，现在采用以下顺序：
1. 首先通过`step4_report`生成数据统计分析结果，并将它们保存到数据文件中
2. 同时，调用LLM API根据统计结果生成深度分析报告
3. 然后通过`step5_visualize`将统计数据进行可视化处理，生成饼图、趋势图等图表

这种流程确保可视化是基于统计数据进行的，使系统更加模块化和高效。

### 快速体验：生成演示报告

如果您想在没有实际数据的情况下快速体验报告生成功能，可以运行以下命令：

```bash
# 生成综合演示报告
python -m src.scripts.generate_demo_report

# 仅生成标签分析演示报告
python -m src.scripts.generate_demo_report --type tag

# 仅生成趋势分析演示报告
python -m src.scripts.generate_demo_report --type trend
```

演示报告基于模拟数据生成，可以帮助您了解报告的格式和内容，无需完成完整的数据分析流程。

### 查看生成的报告

```bash
python main.py list
```

找到最新批次ID，然后查看:
- 统计数据：`data/batches/[批次ID]/stats`目录
- 分析报告：`data/batches/[批次ID]/reports`目录
- 可视化图表：`data/batches/[批次ID]/visualization`目录

## 使用方法

### 主要命令

- `python main.py list`：列出所有可用批次
- `python main.py fetch`：从GitHub获取源数据
- `python main.py parse`：解析README数据为结构化CSV
- `python main.py analyze`：分析项目数据
- `python main.py statistics`：生成统计数据和分析报告
- `python main.py llmreport`：生成统计数据和分析报告
- `python main.py visualize`：基于统计数据生成可视化图表
- `python main.py pipeline`：运行完整数据处理流程

### 报告生成

```bash
# 生成所有报告
python main.py report --all

# 仅生成标签分析报告
python main.py report --tag

# 仅生成趋势分析报告
python main.py report --trend
```

生成的报告采用Markdown格式，包含以下内容：
- 项目标签分析：领域分布、目标用户、使用场景、功能类型、技术栈等
- 项目时间趋势分析：月度趋势、AI项目增长、技术栈演变、领域变化等
- 综合洞察与结论：整合分析结果，提供深度洞察和建议

### Pipeline 流程选项

```bash
# 强制创建新批次
python main.py pipeline --force-new

# 不执行可视化分析
python main.py pipeline --no-visualization

# 包含报告生成和可视化
python main.py pipeline --include-reports

# 启用系统代理
python main.py pipeline --use-proxy

# 调试模式（仅处理部分数据）
python main.py pipeline --debug
```

## 如何参与 
- 提交改进数据清洗规则的 PR 
- 提供更好的 AI 分析提问模板（prompts） 
- 共建可视化仪表盘
- 贡献LLM报告生成的模板

## License
Distributed under the MIT License. See LICENSE for more information.