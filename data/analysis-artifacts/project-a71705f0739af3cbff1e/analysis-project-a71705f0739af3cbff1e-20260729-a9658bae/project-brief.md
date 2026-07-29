# moyu-fish

## 一句话说明

面向习惯终端操作并想低干扰查看社区内容和股票自选的用户，通过 Claude Code 风格的统一列表与详情界面聚合多个站点，减少在浏览器标签和行情页面之间切换。

## 它解决什么问题

社区内容和股票行情分散在多个网站，导航方式不一致，浏览器标签又会增加工作场景切换。部分社区还需要登录态，而第三方接口和页面变化会持续增加维护成本。

## 谁会使用它

习惯在终端中工作和阅读信息的开发者、希望低干扰浏览社区内容的命令行用户，以及想快速查看 A 股或美股自选行情的用户。

## 产品如何解决问题

用户通过 npx、全局 npm 包或源码启动，在终端列表中选择社区或股票模块，用方向键浏览列表与详情、搜索或翻页。需要登录的站点会要求粘贴 Cookie；股票模块允许添加自选并定时刷新行情。

## 核心能力

- 多社区内容聚合
- 统一列表与详情浏览
- 键盘导航和搜索
- A 股与美股自选行情
- 本地 Cookie 配置
- Claude Code 风格终端界面

## 与现有方式相比的差异

它将社区阅读和股票自选统一到开发者熟悉的终端交互中，减少浏览器和图形客户端之间的上下文切换，但仍依赖各第三方平台接口。

## 值得独立开发者借鉴的地方

- 一致的列表—详情模型可以降低多来源聚合产品的学习成本。
- 贴近用户既有工作界面能够减少上下文切换。
- 登录态聚合工具必须优先解决凭据安全和撤销机制。
- npm 发布元数据与源码文档的平台范围需要分别、准确说明。

## 限制与未知信息

部分站点 Cookie 以明文保存在本地配置中；npm 0.2.10 只声明 macOS 和 Windows，而源码 README 同时提到 Linux，因此 Linux 的 npm 安装支持未确认。“Claude Code 风格”只是界面，不表示使用 AI。股票数据来源、延迟与准确性也没有充分公开说明。

## 事实与推断

支持来源、股票功能、安装方式、Cookie 存储和技术实现来自官方 README 与 npm registry；“统一终端导航减少交互成本”属于编辑解释。

## 公开来源

- https://github.com/1c7/chinese-independent-developer/blob/a9658bae599b93af5429bd8dc9506755c23c56f8/pages/README-Programmer-Edition.md#L53
- https://www.npmjs.com/package/moyu-fish
- https://registry.npmjs.org/moyu-fish
- https://github.com/ItChinaW/Moyu-Cmd-Claude-Style
- https://raw.githubusercontent.com/ItChinaW/Moyu-Cmd-Claude-Style/main/README.md
