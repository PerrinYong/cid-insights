# CID Insights 接入 Jenkins

根目录 [Jenkinsfile](../../Jenkinsfile) 使用同一条流水线构建和按需部署 CN 应用。
默认只验证、构建和归档。批准后会在共享 ECS 上更新 CID 服务、执行 Migration、安装 CID 证书和
vhost、重载 Nginx 并验证其他站点。流水线不执行分析、数据上传或 Web 数据版本切换。

## 创建任务

1. 创建一个受信任的 Pipeline from SCM 任务。选择私有仓库的只读 Git 凭据，分支固定为
   `*/main`，保留远端引用 `refs/remotes/origin/main`，脚本路径为 `Jenkinsfile`。
   关闭子模块自动更新。启用 Pipeline、Declarative、Git、Credentials Binding 和 Input Step。
2. 仅向受信任任务开放发布节点与生产凭据。限制任务配置、Replay、构建权限和制品下载权限。
   不要让 PR 或可任意指定分支的任务使用此文件夹、凭据或节点。GitHub Actions 继续执行 PR 检查。
3. 准备两个干净的 Linux 工作区，使用相同的 Git 换行设置和文件内容。建议使用一次性节点，
   禁止并行任务共享发布工作区。两端均需 Git、Python 3.12、uv 0.10.2、Node.js 24、npm 和 sha256sum。
   流水线用锁文件安装依赖。构建节点无需生产配置，发布节点无需本地 Docker。

| 节点标签 | 额外要求 |
| --- | --- |
| `cid-build` | Docker Engine / BuildKit 能构建并导出 linux/amd64，能访问基础镜像和依赖源 |
| `cid-deploy-cn` | 独占执行器、OpenSSH、scp、OpenSSL、Chromium 系统依赖、符号链接权限、可访问 ECS 和源站 HTTPS |

4. 在 Jenkins 安全域配置审批组 `cid-release-managers`，或在受审查的 Jenkinsfile 修改组名。
   首次手动运行保持 `DEPLOY_CN=false`。稳定后可在任务侧配置 main 推送触发构建。
   仅指定一个生产发布任务，避免其他任务在暂存与激活之间插入发布。

## 生产凭据

按 [生产环境模板](../../deploy/production.target.env.example) 准备 **Secret file**。
生产文件里的路径按下表设置，勿填 Jenkins 临时绝对路径。核对域名、源站 IP、API URL、备案号、
CA 目标路径和 [公开构建参数](../../deploy/build.cn.env)。构建参数里的备案号默认空，发布前要对齐。
Jenkins 任务不使用本机的 `.local/build.cn.env`。

| Jenkins ID | 内容或生产配置中的对应值 |
| --- | --- |
| `cid-cn-production-env` | 完整 CN 环境文件，映射到 `.local/production.cn.env` |
| `cid-cn-ssh-key` | `CID_DEPLOY_SSH_KEY=.local/cid-insights-ecs-ed25519` |
| `cid-cn-known-hosts` | `CID_DEPLOY_KNOWN_HOSTS=.local/known_hosts`，预先核实 ECS 主机指纹 |
| `cid-cn-tls-chain` | `CID_DEPLOY_TLS_CERTIFICATE_FILE=.local/cidinsight.cn.pem` |
| `cid-cn-tls-key` | `CID_DEPLOY_TLS_PRIVATE_KEY_FILE=.local/cidinsight.cn.key` |
| `cid-cn-rds-ca` | `CID_DEPLOY_RDS_CA_FILE=.local/aliyun-rds-ca.pem` |

将 `CID_MYSQL_SSLROOTCERT` 和 `CID_DEPLOY_RDS_CA_DESTINATION` 同时设为
`/etc/cid-insights/aliyun-rds-ca.pem`。设置 `CID_WEB_ORIGIN_IP` 为阿里云源站 IP。
此接入配置使用 RDS CA。发布脚本只在 `--jenkins` 模式下为六个文件创建临时链接，
发现同名文件会停止。正常结束或脚本报错会移除本次链接。节点断电或被强杀后使用新工作区。
不要归档凭据、工作区、环境文件或整个 `.local`。

## 首次验收和恢复

1. 默认任务执行 `verify-ci.py → build.py → check.py`。核对提交号、日志的 SHA-256 和归档
   `.local/releases/jenkins-<构建号>-<提交前12位>-cn.tar.gz`。保留最近 20 次记录和 5 次制品。
   干净检出不含私有 Serving 数据。发布前仍须在有该数据的工作站对相同版本完成全量
   `Verify`，包括分析、预览与浏览器回归。审批人核对该结果和数据兼容性。
2. 勾选 `DEPLOY_CN` 会构建新候选，等待审批最多 30 分钟。审批不占用节点。确认页面所示
   Release ID、提交和摘要。发布节点重新检出同一提交，恢复本次归档并校验摘要，之后才绑定凭据。
   如果 main 已变化或归档不匹配，停止并检查。整条流水线限时 120 分钟。
3. `deploy.py` 对同一个 ID 执行 `check → stage → activate → status → smoke`。
   确认日志的 `verified_release`、`smoke=healthy` 和 Playwright 结果。禁止仅凭 Jenkins 绿色状态判断数据已更新。
4. 中断时先用 [分步操作](构建与部署.md#分步构建与部署) 的 `status` 核实服务器。
   暂存完成后可在可信工作站检出对应提交，下载原包到同一路径并核对 SHA-256，
   再按原 ID 单独执行 `activate status smoke`。若 current 已切换，只执行
   `status smoke --release-id <原ID>`。冒烟失败不会自动撤销已经完成的切换或回退数据库。
   不确定服务器状态时不要盲目重试。
