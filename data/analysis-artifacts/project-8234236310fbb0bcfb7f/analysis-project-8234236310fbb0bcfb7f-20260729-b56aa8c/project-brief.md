# 网页视频港 WebVideoHarbor

## 一句话说明

面向需要保存已获授权网页媒体的 macOS 用户，通过 Chrome 扩展识别媒体并由本地助手下载和合并非加密视频，减少手工寻找资源地址与处理 HLS 分片的成本。

## 它解决什么问题

普通用户难以直接定位网页公开暴露的媒体地址，非加密 HLS 还需要下载和合并多个分片；远程服务也可能接触网页地址和下载记录。

## 谁会使用它

需要保存自有、已获授权或法律允许保存网页媒体的 macOS 用户，以及研究网页媒体识别和 HLS 处理的开发者。

## 产品如何解决问题

Chrome 扩展识别当前页面的媒体请求，macOS 本地助手通过随机配对密钥接收任务，在本机完成下载、HLS 合并、进度管理和文件保存。

## 核心能力

- 识别网页 MP4 与 WebM
- 下载并合并非加密 HLS/M3U8
- 下载进度、取消和重试
- Finder 文件定位
- 本地配对与处理

## 与现有方式相比的差异

它把浏览器页面侧识别和本地文件处理拆开，不依赖远程中转服务，并明确限制登录、付费、私有、加密和 DRM 内容。

## 值得独立开发者借鉴的地方

- 按运行环境能力拆分扩展与本地助手职责。
- 本地优先产品仍应公开网络请求、本地数据和密钥边界。
- 对高风险能力主动说明授权责任和不支持范围。

## 限制与未知信息

当前安装路径只覆盖 macOS，HLS 合并依赖 FFmpeg，不支持登录、会员、付费、私有、加密或 DRM 内容；实际用户规模和大任务性能尚未知。

## 事实与推断

功能、隐私声明、许可证和技术栈来自固定提交的 README、隐私文档和代码配置；对扩展与助手职责拆分的价值属于编辑解释。

## 公开来源

- https://raw.githubusercontent.com/PHPfrank/web-video-harbor/b56aa8c5bcef66bbec9e8d143c49e50797ad17b5/README.md
- https://raw.githubusercontent.com/PHPfrank/web-video-harbor/b56aa8c5bcef66bbec9e8d143c49e50797ad17b5/PRIVACY.md
- https://raw.githubusercontent.com/PHPfrank/web-video-harbor/b56aa8c5bcef66bbec9e8d143c49e50797ad17b5/helper/go.mod
- https://raw.githubusercontent.com/PHPfrank/web-video-harbor/b56aa8c5bcef66bbec9e8d143c49e50797ad17b5/extension/manifest.json
