# ADR 0010：Web 前后端分离与线上数据提交

> 状态：已接受；数据库引擎与 Web Release 语义由 ADR 0011 修订
> 日期：2026-07-31

## 背景

Project Insight 与 Macro Insight 继续由本地 ChatGPT / Codex GPT-5.6 执行。线上 Web
需要独立读取 RDS 中的当前发布数据，同时允许本地生产系统安全、幂等地提交已校验结果。
上游 `1c7/chinese-independent-developer` 的原始资料也需要长期保存在 RDS。

## 决策

1. `apps/web` 是独立 Vue 前端；生产环境只访问公开只读 HTTP API，不连接 RDS。
2. `apps/api` 是独立 FastAPI 后端；数据库引擎和驱动由 ADR 0011 规定。
3. 本地 LLM 不获得数据库凭据。确定性上传客户端使用 HTTPS、Bearer Token、
   `Idempotency-Key`、稳定资源 ID 和内容哈希提交：
   - 单项目 Project Insight；
   - 程序统计结果、图表数据和轻量 Web Release；
   - 审核后的 Macro Insight。
4. 上游同步采用 ECS cron 或同一命令的人工执行：
   - 浅克隆上游指定分支；
   - 固定 Git revision；
   - 生成原始快照与规范化快照；
   - 先上传 `cid_raw`，再上传 `cid_core`。
5. 不把每日完整上游 Markdown 提交回生产仓库。仓库只保存来源清单、解析规则、Schema、
   ECS 调度脚本和测试；RDS 保存不可变原始内容及其 SHA-256。运行日志只用于排障，不是
   长期事实来源。
6. cron 在已经部署后端的 ECS 上运行 `scripts/cid-insights-sync-upstream.sh`。脚本读取仅限
   生产服务账号访问的环境文件，并持有非阻塞文件锁避免任务重叠。当前先由 Owner 手动执行
   同一脚本；流程验收后再安装 crontab。

## 理由

- 自动提交原始 Markdown 会造成仓库体积增长和提交噪声；
- 只在运行时直读上游又无法保证历史可重建；
- “不可变 RDS 原始快照 + Git revision + 文件哈希”兼顾长期审计、查询和幂等；
- 本地保留 LLM 生产可控制成本与审核，线上 API 只承担可信的数据交换和产品查询；
- ECS 已承担生产后端，使用同机 cron 可复用部署环境、日志和内网 API，并避免 GitHub
  Actions 账单消耗；
- 前后端可独立部署、扩容和发布，新数据上线不再要求重新构建前端。

## 后果

- API、RDS Migration、密钥轮换和上传失败恢复成为正式运维职责；
- ECS cron、服务账号、环境文件权限、日志轮转和失败告警成为生产运维职责；
- 写接口必须保持私有认证，公开接口只能读取通过发布门槛的当前投影；
- 原始、规范、Project Insight、Analytics、Report 与 Web Release 必须按依赖顺序上传；
- RDS 不是 LLM 工作目录，本地不可变分析资产仍用于审核、重建和故障恢复。
