# moyu-fish

## 一句话说明

面向希望在终端浏览社区内容的用户，通过统一 TUI 聚合知乎、V2EX、虎扑、NGA 和 Linux.do，并提供快捷切换与伪装操作。

## 它解决什么问题

多个中文社区各有不同界面和登录路径，频繁从终端切到多个浏览器标签会打断键盘工作流。

## 谁会使用它

偏好终端和键盘交互、希望在一个入口浏览多个中文社区的用户和开发者。

## 产品如何解决问题

客户端把各平台统一为列表、详情和回复结构。V2EX 与虎扑可直接浏览；知乎、NGA 和 Linux.do 通过用户粘贴 Cookie 登录，并提供搜索、刷新、翻页和平台快捷命令。

## 核心能力

- 五个中文社区聚合
- 终端列表、详情和回复浏览
- 知乎关键词搜索
- 平台快捷切换
- npm 安装的 Rust TUI 客户端

## 与现有方式相比的差异

它用一个低干扰终端界面覆盖多个社区的公共浏览动作，而不是复刻每个平台的完整网页。

## 值得独立开发者借鉴的地方

- 先统一跨来源产品的核心交互模型
- 用 npm 分发预编译客户端，降低 Rust 工具的安装门槛
- 对凭据存储位置和格式给出明确说明

## 限制与未知信息

知乎、NGA 和 Linux.do Cookie 会以明文保存在本地配置文件，存在账户安全风险；平台接口变化也可能导致功能失效。终端界面不适合所有富媒体内容。

## 事实与推断

平台、交互和 Cookie 存储来自固定 README；Rust 与 npm 分发信息来自 Cargo.toml 和 npm/package.json。关于便利与安全权衡的描述属于编辑解释。

## 公开来源

- [固定版本 README](https://github.com/ItChinaW/Moyu-Cmd-Claude-Style/blob/348a65ac3ac87a340f03afd4fa96207215e858b6/README.md)
- [固定版本 Cargo.toml](https://github.com/ItChinaW/Moyu-Cmd-Claude-Style/blob/348a65ac3ac87a340f03afd4fa96207215e858b6/Cargo.toml)
- [固定版本 npm package](https://github.com/ItChinaW/Moyu-Cmd-Claude-Style/blob/348a65ac3ac87a340f03afd4fa96207215e858b6/npm/package.json)
