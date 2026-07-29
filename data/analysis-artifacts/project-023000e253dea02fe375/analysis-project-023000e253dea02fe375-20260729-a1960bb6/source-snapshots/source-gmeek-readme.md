# Gmeek

一个博客框架，超轻量级个人博客模板。完全基于 Github Pages、Github Issues 和 Github Actions。不需要本地部署，从搭建到写作，只需要 18 秒，2 步搭建好博客，第 3 步就是写作。

## 安装

1. 通过模板创建仓库，建议仓库名称为 XXX.github.io。
2. 在仓库 Settings 中启用 Pages，并选择 Github Actions。
3. 打开一篇 issue 开始写作，添加至少一个 Label，保存 issue 后会自动创建博客内容。
4. 修改 config.json 或出现问题时，可手动执行 build Gmeek workflow 全局生成。

## 特性

- UI 界面和 Github 同源，只引入 Github 原生 CSS。
- 博客写作在 Issues 中完成后，自动触发 Actions 执行部署任务。
- 评论系统引入 utteranc.es。
- 使用 jinja2 对 HTML 进行渲染，可通过模板自定义 UI 主题。

License: MIT license.
