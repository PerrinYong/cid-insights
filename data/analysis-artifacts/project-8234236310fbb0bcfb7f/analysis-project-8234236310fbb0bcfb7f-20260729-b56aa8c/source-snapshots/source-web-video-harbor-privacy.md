# WebVideoHarbor 隐私说明

WebVideoHarbor Community Edition 是完全在本机运行的开源工具。项目不运营后端服务，不上传视频、网页地址、下载记录或配对密钥。

## 我们不收集什么

- 扩展和本地助手不包含广告 SDK，也不包含分析、遥测或用户行为跟踪。
- 不读取 Cookie、Authorization 授权头、请求体或页面正文。
- 不访问用户账号，不导入登录信息，不同步 Chrome 中的配对密钥。
- 不向项目维护者发送崩溃报告、下载成功率或其他运行数据。

## 本机保存的数据

- Chrome 扩展的本地存储仅保存用户输入的配对密钥。
- 本地助手将配置、设置、PID 和有界日志保存在 `~/Library/Application Support/WebVideoHarbor/`。
- 下载结果默认保存在 `~/Downloads/WebVideoHarbor/`。
- 媒体候选只保留完成当前标签页识别所必需的 URL 和有界元数据。

## 网络请求

下载时，本地助手必须访问用户选择的媒体地址。用户主动开启实验性平台兼容并创建任务后，内置解析组件可能向相应公开页面发起请求。这些请求从用户电脑直接发出，不经过 WebVideoHarbor 服务器。
