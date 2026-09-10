# CID Web and API Deployment

本 Prompt 只用于 API、Web、数据库 Migration 或服务器配置发生变化时部署 ECS。普通数据更新
使用 `prompts/online-publication.md`，不得以部署替代数据发布。

## 执行

1. 读取 `AGENTS.md`、ADR 0014 与 `docs/operations/构建与部署.md`，查询 `EcsPreflight`、
   `EcsTlsConfigure`、`EcsBuild`、`Verify`、`EcsStage`、`EcsDeploy`、`EcsStatus` 和 `EcsSmoke` 契约。
2. 默认完整应用 Release 以 `-Target all` 上线；只从 `.local/production.cn.env`、
   `.local/production.global.env`（CN 可兼容 `.local/production.env`）读取区域隔离的 SSH、MySQL、
   Token 和域名配置，不显示任何凭据。仅证书或 CID 专属系统 Nginx vhost 变化时使用
   `EcsTlsConfigure`，它不构建镜像、不执行 Migration，也不重启应用。
3. 运行 `Verify`。失败时停止并修复，不部署未通过验证的 Release。
4. 仅 TLS/vhost 变化时执行 `EcsTlsConfigure -Target all`；仅本机构建时执行 `EcsBuild -Target all`；
   需要上传但不激活时执行 `EcsStage`；正式应用上线执行 `EcsDeploy -Target all`。本地构建固定为
   `linux/amd64` 的 API / Web 镜像并随不可变 Release 上传，ECS 不依赖运行时镜像仓库。
   Migration 由独立一次性容器幂等执行；不得把 `.local/`、`data/` 或临时构建物打入部署包。
   两地构建与暂存必须在任何 Migration/激活前完成；第二地失败时补偿已激活区域。两个区域的
   新 Release 全部健康并切换 `current` 后，只保留当前 CID Release 和镜像；失败回滚所需旧版本
   只在部署事务结束前暂存，不在 ECS 长期积累。构建工作站的临时镜像和失败 Stage 的目录、
   归档、镜像也必须由程序回收。
5. 执行 `EcsStatus -Target all` 与 `EcsSmoke -Target all`，以固定源站 IP、真实 Host/SNI 分别核对
   Docker Compose、Nginx、API、Web、数据版本、认证门禁和主要桌面/移动页面。GeoDNS 命中不能替代
   双源站验收。

不得删除服务器数据、旧 Release、Aiteni 备份或 RDS 内容；需要清理、回滚或扩大权限时必须有
Owner 明确授权。最终报告 Release ID、Migration、健康检查、冒烟结果、回滚点和剩余风险。
