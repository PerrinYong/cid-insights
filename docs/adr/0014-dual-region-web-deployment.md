# ADR 0014：中国大陆与海外双区域 Web 部署

- 状态：已被[阿里云单源站方案](../operations/构建与部署.md#411-单源站发布和独立域名切换)取代。本文保留历史决策，当前仅允许 `-Target cn`。
- 日期：2026-09-11
- 决策者：Owner / Codex

## 背景

`cidi.pystone.net` 需要由 DNS 按访问来源解析到中国大陆与海外两个源站。两个源站拥有独立的
Linux 主机、MySQL、运行配置和故障域，但必须展示同一套已验证的 CID Insights 产品数据与分析
结果。原控制面只读取 `.local/production.env` 并操作单个 ECS/RDS，无法明确选择源站，也没有
双目标发布的构建前门禁、定向验证和失败补偿。

## 决策

1. Web 产品仍是一个产品和一个公开域名；`cn`、`global` 是两个部署目标，不是两个代码分支。
2. 两地使用独立的 `.local/production.cn.env` 与 `.local/production.global.env`、SSH Host Key、
   API Token、MySQL 和 current Web Release。原 `.local/production.env` 继续作为 `cn` 兼容入口。
3. 所有产品控制步骤接受 `-Target cn|global|all`。数据提交账本以区域和 API URL 共同区分目标；
   `CID_API_CONNECT_IP` / `CID_WEB_ORIGIN_IP` 只改变连接地址，TLS SNI 与 HTTP Host 始终保持
   `cidi.pystone.net`。
4. 应用构建固定为 `linux/amd64`。每个目标产生包含区域、源码 revision、镜像 Tag、入口模式和
   SHA-256 的不可变 Release；区域没有前端功能差异时允许镜像内容相同，但 Manifest 和运行配置
   仍独立。
5. `EcsDeploy -Target all` 先对两个目标完成 Doctor、构建和暂存，再依次执行 Migration、激活与
   源站健康检查。前一目标保留 `previous` 补偿点；后一目标失败时自动恢复已激活目标。两地均
   成功后才清除补偿点和过期 CID Release。
6. 数据库 Migration 必须是 expand-contract 且向后兼容。应用回滚不回滚数据库；破坏性收缩只能
   在两个区域均稳定且旧应用不再需要旧结构后独立执行。
7. GeoDNS 只负责流量选择，不作为发布验证。验收必须分别直连两地源站，验证证书、SNI/Host、
   current Web Release、公开读取、未认证写入拒绝和非 CID Host 隔离。
8. GitHub Actions 只做无凭据 CI 和生产镜像/Compose 契约验证。生产 CD 保持 Owner 控制面执行，
   密钥只存在于 `.local/` 和各服务器 `/etc/cid-insights/`。

## 影响

- 中国大陆现有 `.local/production.env` 与单目标命令保持兼容。
- Ubuntu/Debian 与 dnf 系 Linux 共用同一 Bootstrap。
- `sslmode=require` 可不挂载 CA；`verify-ca` / `verify-full` 仍强制提供并挂载 CA。
- 两个数据库的内容一致性由 `SubmitCurrent -Target all` 与 `PublishOnline -Target all` 建立；应用
  Release 和 Web 数据 Release 仍相互独立。
- DNS 记录、证书签发与续期不由应用部署自动修改，避免把外部流量控制与应用事务错误耦合。

## 未解决问题

- DNS 服务商的 GeoDNS 规则和 TTL 需要在外部控制面单独配置、审计和演练。
- 同一证书可部署到两地，但续期机制与私钥分发方式需在证书到期前形成独立运行手册。
- 海外 MySQL 若提供可验证 CA，应从 `require` 升级到 `verify-full`。

## 替代方案

- 单源站加 CDN：不能满足两个独立数据库/应用故障域和源站直连要求。
- 两套代码分支：会制造不必要的产品漂移，拒绝采用。
- Kubernetes/服务网格：当前只有两个固定目标，复杂度没有收益，拒绝采用。
