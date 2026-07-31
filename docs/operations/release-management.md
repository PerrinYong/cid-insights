# 发布、批次与可观测性

> 线上发布语义以 [ADR 0011](../adr/0011-rds-mysql-incremental-storage-and-web-release.md)为准：
> RDS 只保存增量领域资产、周期统计与报告，以及轻量 Web Release；完整 Serving Bundle
> 用于预览、部署、少量回滚和替换单份 current Web projection，不形成逐日历史副本。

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
7. 使用 `PublishOnline` 按 Analytics → Report → Web Release 幂等提交；
8. 保留上一稳定版本。

每个新 Serving 版本还生成 `version-history.json`。首次启用时从已校验历史版本建立
基线；后续从上一正式版本沿用紧凑快照并追加当前版本，避免每天重新读取全部历史
明细。该文件只比较数据生产和审核资产，不用作生态趋势数据源。

## 4. 回滚

回滚必须能够：

- 切回上一发布版本；
- 重新提交上一稳定版本的 Analytics / Report 引用与 Serving projection，并切换 current
  Web Release；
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

## 8. 公开 Web 发布

正式 Web 产品使用 Project Owner 个人博客子域名。私有仓库是构建源，部署物只包含
`apps/web/dist` 和经过发布策略筛选的公开 Web 数据；完整代码、Prompt、Analysis Artifact、
Evidence 和运行记录不得进入公开摘要仓库或部署包。

GitHub Pages 是当前候选静态托管方式，发布框架位于 `.github/workflows/quality.yml`：

1. 所有分支都会构建 Pages 子路径产物并运行 404 深链浏览器回归；
2. 只有 `main` 的 push、Python 与 Web 质量任务全部成功，才允许进入部署任务；
3. 部署包通过 `actions/upload-pages-artifact` 传递，不向 Git 分支提交 `dist`；
4. `github-pages` Environment 保存生产部署记录和最终 URL；
5. Pages 构建复制 `index.html` 为 `404.html`，使不支持 rewrite 的 GitHub Pages
   能从嵌套路由启动应用；`.nojekyll` 避免静态资源被 Jekyll 处理；
6. `VITE_BASE_PATH` 决定静态资源、Vue Router 和 serving data 的共同仓库子路径。

部署默认关闭，避免在个人博客子域名和公开数据边界完成前意外发布。选择 GitHub Pages
时由仓库管理员完成：

1. 在 **Settings → Pages → Build and deployment** 选择 **GitHub Actions**；
2. 创建 Repository variable `CID_INSIGHTS_PAGES_ENABLED=true`；
3. 为 `github-pages` Environment 限制只允许默认分支部署；
4. 将通过审核的变更合并到 `main`，观察 `Framework quality` 的
   `pages-package` 与 `pages-deploy`；
5. 配置个人博客子域名、根路径、HTTPS、canonical 与 sitemap；
6. 检查部署包不包含私有分析资产、Source Map、内部日志或未发布数据。

关闭自动部署时删除或改为 `false` 上述 Repository variable。现有线上版本不会因此自动
删除；需要在 GitHub Pages 设置中另行处理。回滚网站代码采用回退私有仓库 `main` 提交并
重新部署，数据回滚仍使用不可变 serving 指针。

## 9. 公开成果仓库更新

公开成果仓库以 `public/chinese-independent-developer-insights` submodule 接入。允许发布的
内容限于项目定位、经过审核的摘要、产品截图、更新说明和 Web 入口；禁止复制生产代码、
Prompt、Schema、原始数据、完整 Analysis Artifact、Evidence、内部日志或部署凭据。

首次拉取私有仓库后初始化：

```powershell
git submodule update --init --recursive
```

更新公开内容时，先在子模块中独立提交并推送，再更新私有仓库记录的 commit pointer：

```powershell
git -C public/chinese-independent-developer-insights add README.md assets
git -C public/chinese-independent-developer-insights commit -m "docs: update public insights"
git -C public/chinese-independent-developer-insights push
git add public/chinese-independent-developer-insights
```

提交前必须人工检查 `git -C public/chinese-independent-developer-insights status --short` 和
待发布文件清单。当前更新是人工受控流程；自动筛选与发布尚未实现。

## 10. 发布前检查

- [ ] 必需来源成功。
- [ ] 质量门槛通过。
- [ ] 发布契约通过验证。
- [ ] serving 生成语义发生变化时已提升生成器版本。
- [ ] Analytical Snapshot manifest、Parquet 校验和、关系行数和 SQL 对账通过。
- [ ] 生产环境 MySQL Migration 和增量同步成功，current Web Release 与已审核的项目、
      Analytics 和 Report 引用一致。
- [ ] 核心指标与明细对账。
- [ ] 代表项目引用有效。
- [ ] 前端核心路径可用。
- [ ] Pages 仓库子路径、静态资源和 404 深链回归通过。
- [ ] 部署包只包含公开 Web 数据，不包含私有生产资产。
- [ ] 个人博客子域名、HTTPS、canonical 和 sitemap 正确。
- [ ] 更新时间、样本和限制可见。
- [ ] 版本历史包含当前版本，且来源、Taxonomy 和质量策略兼容性被明确披露。
- [ ] 上一版本可回滚。
