# StockScope

一个面向股票研究、市场跟踪与投资机会发现的全栈项目。

基于 Next.js 和 Flask 构建，集成行情采集、AI 分析、交易记录管理、市场广度统计与定时简报能力。

## 功能

- AI 驱动的股票分析与投资机会发现
- 市场广度与行业维度的数据统计
- 交易记录导入、查询与收益汇总
- 定时抓取行情数据并生成市场简报
- 支持中英文双语言路由
- 提供本地开发与 Docker 部署方式

## 架构

前端使用 Next.js 15、React 19、TypeScript、Tailwind CSS 4 和 Supabase JS。

后端使用 Python、Flask、Gunicorn、Supabase、Futu API，以及 OpenAI 或 DeepSeek。

生产构建将 Next.js 静态导出，由 Flask / Gunicorn 在同一端口提供静态页面和 API。项目支持本地分开启动和 Docker 一体化部署。
