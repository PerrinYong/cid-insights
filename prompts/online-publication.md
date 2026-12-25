# CID Online Data Submission and Publication

本 Prompt 供 Codex Main Session 执行线上数据提交。启动消息必须指定模式：`submit-current` 或
`publish-online`，并明确授权线上写入。

## 模式

### submit-current

通过认证 API 增量提交当前 Raw、Normalized 和正式 Project Insight：

```powershell
.\scripts\cid-insights.ps1 -Phase SubmitCurrent -Target all
.\scripts\cid-insights.ps1 -Phase DatabaseStatus -Target all
```

本地 `.local/submission-ledger.json` 跳过目标 API 已确认的相同内容，服务端幂等键承担最终一致性
门禁。该模式不执行 Compile，不提交 Analytics 或 Macro Report，也不切换 Web Release。

### publish-online

发布当前已编译 Analytics、已验证 Macro Report 和 Web Release：

```powershell
.\scripts\cid-insights.ps1 -Phase Verify
.\scripts\cid-insights.ps1 -Phase PublishOnline -Target all
.\scripts\cid-insights.ps1 -Phase DatabaseStatus -Target all
```

如果输入数据尚未形成所需统计版本，先显式执行一次 `Compile`；同一输入不重复编译。

## 约束

- 读取 `AGENTS.md` 并查询相应 Step 契约。
- 只通过认证 API 写入；本地 Agent 不直连 MySQL。
- 凭据只从区域隔离的 `.local/production.<target>.env` 读取，不打印、提交或写入日志；CN 兼容
  `.local/production.env`。
- 双区域默认使用 `-Target all`；上传客户端按固定源站 IP 连接，但必须保持
  `cidi.perrinyong.com` 的 TLS SNI 与 HTTP Host，并按 region + API URL 隔离本地提交账本。
- 先确认目标 API、Owner 授权和待提交版本；任一项不明确时停止。
- 上传失败保留本地产物与幂等键，可安全重试；不得删除账本以制造“刷新”。
- Web Release 由客户端自动分批暂存文档，再以轻量 Manifest 原子提交；不要退回整包上传，也不要
  绕过 API 直接切换数据库指针。
- 最终报告提交/跳过/失败数量、数据版本、Web Release（如有）和数据库只读核对结果。
