# 发布、批次与可观测性

## 1. 发布对象

一次公开发布至少包含：

- 发布 manifest；
- 项目列表和详情；
- 标签定义；
- 核心指标和趋势；
- 报告与更新日志；
- 方法、限制和新鲜度；
- 数据质量摘要。

## 2. 发布版本

发布版本与处理批次分离：

- 批次表示一次处理尝试；
- 发布表示通过质量门槛、可供用户消费的结果；
- 失败或部分批次不自动成为当前发布；
- 一个批次可以在审核后形成发布；
- 发布记录引用唯一批次和数据契约版本。
- 数据版本指纹必须包含 serving 生成器版本；任何会改变序列化内容、指标语义或
  展示元数据的生成逻辑修改都必须提升 `SERVING_GENERATOR_VERSION`。

## 3. 原子发布

建议流程：

1. 在新版本目录生成全部文件；
2. 验证 schema、引用、统计和校验和；
3. 生成 DuckDB / Parquet 分析快照并通过 SQL 对账；
4. 完成前端预览或契约验证；
5. 写发布 manifest；
6. 原子切换当前版本；
7. 保留上一稳定版本。

## 4. 回滚

回滚必须能够：

- 切回上一发布版本；
- 不删除失败批次；
- 记录原因、影响和后续修复；
- 避免旧前端读取不兼容的新契约。

## 5. 运行记录

每次批次记录：

- 时间和触发方式；
- 源 revision；
- 前一有效批次；
- 各步骤结果和耗时；
- 输入、输出、跳过和失败数；
- 缓存命中；
- 模型和 token；
- 质量摘要；
- 发布决定；
- 已知问题。

## 6. 告警

需要关注：

- 必需源获取失败；
- 上游路径或结构变化；
- 解析项目数异常下降或增加；
- 新增或删除异常；
- 核心字段完整率下降；
- 模型输出有效率下降；
- 统计对账失败；
- 发布超过预期延迟；
- 页面读取版本不一致。

告警阈值在取得真实运行基线后设置，框架文档不虚构数值。

## 7. 更新日志

面向用户的日志写：

- 数据更新到何时；
- 新增、修改和不可见项目数；
- 标签、方法和统计口径变化；
- 已知限制。

内部运行日志可以更详细，但不得包含凭据和不必要的个人信息。

## 8. GitHub Pages 网站发布

当前静态网站发布框架位于 `.github/workflows/quality.yml`：

1. 所有分支都会构建 Pages 子路径产物并运行 404 深链浏览器回归；
2. 只有 `main` 的 push、Python 与 Web 质量任务全部成功，才允许进入部署任务；
3. 部署包通过 `actions/upload-pages-artifact` 传递，不向 Git 分支提交 `dist`；
4. `github-pages` Environment 保存生产部署记录和最终 URL；
5. Pages 构建复制 `index.html` 为 `404.html`，使不支持 rewrite 的 GitHub Pages
   能从嵌套路由启动应用；`.nojekyll` 避免静态资源被 Jekyll 处理；
6. `VITE_BASE_PATH` 决定静态资源、Vue Router 和 serving data 的共同仓库子路径。

部署默认关闭，避免在仓库尚未选择生产托管方式时意外公开站点。首次启用需要仓库
管理员完成：

1. 在 **Settings → Pages → Build and deployment** 选择 **GitHub Actions**；
2. 创建 Repository variable `CID_INSIGHTS_PAGES_ENABLED=true`；
3. 为 `github-pages` Environment 限制只允许默认分支部署；
4. 将通过审核的变更合并到 `main`，观察 `Framework quality` 的
   `pages-package` 与 `pages-deploy`；
5. 首次发布后检查仓库 Pages URL，再决定是否设置 custom domain、canonical 与
   sitemap。

关闭自动部署时删除或改为 `false` 上述 Repository variable。现有线上版本不会因此
自动删除；需要在 GitHub Pages 设置中另行处理。回滚网站代码采用回退 `main` 提交并
重新通过相同质量门槛，数据回滚仍使用不可变 serving 指针。

## 9. 发布前检查

- [ ] 必需来源成功。
- [ ] 质量门槛通过。
- [ ] 发布契约通过验证。
- [ ] serving 生成语义发生变化时已提升生成器版本。
- [ ] Analytical Snapshot manifest、Parquet 校验和、关系行数和 SQL 对账通过。
- [ ] 核心指标与明细对账。
- [ ] 代表项目引用有效。
- [ ] 前端核心路径可用。
- [ ] Pages 仓库子路径、静态资源和 404 深链回归通过。
- [ ] 更新时间、样本和限制可见。
- [ ] 上一版本可回滚。
