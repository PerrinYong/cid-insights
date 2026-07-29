# Paste It

## 一句话说明

面向频繁复用文本、图片和截图的 macOS 用户，通过本地剪贴板时间线、OCR 搜索、Pinboard 和可选只读 MCP 接口，把短暂复制内容变成可检索的个人工作记忆。

## 它解决什么问题

系统剪贴板只保留当前内容，旧内容容易丢失；截图里的文字又无法被普通历史搜索发现。向 AI 工具开放剪贴板还会带来隐私与误操作风险。

## 谁会使用它

频繁复制文本、图片和文件的 macOS 用户，需要从截图中找回文字的知识工作者，以及希望让本地 AI 工具检索剪贴板上下文的开发者。

## 产品如何解决问题

应用在本地记录允许来源的剪贴板内容，通过时间线、OCR 索引和关键词检索帮助找回；用户可将内容固定到 Pinboard 或加入 Paste Stack。可选 MCP 服务只在本机提供只读查询。

## 核心能力

- 文本、图片和文件剪贴板时间线
- Apple Vision 本地 OCR 搜索
- Pinboard 收藏
- Paste Stack 顺序粘贴
- 应用排除和隐私控制
- 可选只读 MCP 服务

## 与现有方式相比的差异

它让图片与截图也能进入统一搜索，并把常用收藏和顺序粘贴拆成独立工作流。Agent 接口默认关闭、仅本机监听且不修改历史或设置。

## 值得独立开发者借鉴的地方

- 先做好独立用户价值，再将能力开放给 Agent
- 用默认关闭、回环地址和只读接口落实最小权限
- 将历史检索、收藏和连续粘贴按任务拆分

## 限制与未知信息

产品仅支持 macOS 14 及以上。当前源码只允许非商业使用，商业用途需要单独授权。MCP 虽然只读，仍可能读取用户主动保留的敏感内容。

## 事实与推断

本地存储、OCR、功能范围来自固定提交的 README；MCP 权限边界来自官方文档；许可范围来自 LICENSE。关于最小权限设计的意义属于编辑洞察。

## 公开来源

- [固定提交 README](https://github.com/yipeng-git/paste-it/blob/dba62f3c97362f5132c0e8e27904baa17fa5a66b/README.md)
- [MCP 文档](https://github.com/yipeng-git/paste-it/blob/dba62f3c97362f5132c0e8e27904baa17fa5a66b/docs/mcp.md)
- [许可证](https://github.com/yipeng-git/paste-it/blob/dba62f3c97362f5132c0e8e27904baa17fa5a66b/LICENSE)
- [Package.swift](https://github.com/yipeng-git/paste-it/blob/dba62f3c97362f5132c0e8e27904baa17fa5a66b/Package.swift)
