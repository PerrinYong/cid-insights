# Gmeek

## 一句话说明

面向希望低成本维护个人博客的 GitHub 用户，通过 Issues 写作、Actions 构建和 Pages 托管，把同一仓库变成内容管理与静态发布系统。

## 它解决什么问题

传统博客通常需要主机、数据库、后台和部署流程；静态站点生成器也常要求本地环境，而写作、分类、评论和发布可能分散在多个系统。

## 谁会使用它

熟悉 GitHub、希望快速建立个人博客且不想维护独立服务器或 CMS 的开发者和内容创作者。

## 产品如何解决问题

用户从模板创建仓库、启用 Pages，再把带 Label 的 Issue 当作文章；GitHub Actions 自动渲染并部署，utterances 提供评论。

## 核心能力

- 模板仓库快速初始化
- GitHub Issues 写作与 Label 分类
- GitHub Actions 自动构建
- GitHub Pages 静态托管
- utterances 评论与 Jinja2 模板

## 与现有方式相比的差异

它没有另建内容后台，而是把 GitHub 原生的 Issue、Label、Actions、Pages 和评论能力组合成博客工作流。

## 值得独立开发者借鉴的地方

- 复用用户已有账号和平台能力减少配置。
- 让内容管理和协作界面共享同一机制。
- 用静态发布降低运行时基础设施。

## 限制与未知信息

产品依赖 GitHub 权限、Actions 与 Pages 规则；Issue 写作对非 GitHub 用户不一定自然，复杂多人审批和非 GitHub 评论也不是核心能力。

## 事实与推断

安装、写作、构建、评论和模板机制来自官方 README；“缩小博客系统边界”是基于这些平台复用关系形成的编辑洞察。

## 公开来源

- 上游项目固定版本收录记录
- Gmeek 官方 GitHub README
