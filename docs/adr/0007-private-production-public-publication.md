# ADR 0007：私有生产系统与公开成果分发

- 状态：Accepted
- 日期：2026-07-30
- 决策者：Project Owner

## 背景

CID Insights 的工程框架、Prompt、分析流程和完整 Analysis Artifact 共同构成长期生产
资产。Agent 研究存在持续成本，完整数据和实现不应通过公开仓库被无成本复制。同时，产品
仍需要公开网站和内容渠道触达独立开发者。

## 决策

1. `PerrinYong/cid-insights` 是私有生产仓库，保存完整代码、Prompt、配置、运行记录、
   Analysis Artifact、Evidence、聚合数据和未来后端实现。
2. `PerrinYong/chinese-independent-developer-insights` 是独立公开仓库，只发布项目定位、
   成果摘要、产品截图、更新记录和网站入口，不保存完整生产流程或完整数据。它以
   `public/chinese-independent-developer-insights` 子模块接入私有仓库，保持独立 Git
   历史、权限和发布节奏。
3. Web 产品在 Project Owner 个人博客的独立子域名公开。部署只包含前端构建和经发布策略
   筛选的 Web 数据，不公开生产仓库。
4. CID Insights 周报、公众号和其他自媒体内容作为公开传播与业务化渠道，均从已审核的正式
   数据版本生成。
5. 公开来源、引用和方法边界继续透明；公开可核验不等于开放生产代码和完整分析资产。

## 影响

- 私有生产仓库是实现和完整数据的唯一权威来源；
- 公开仓库不是生产数据库、发布镜像或可复刻工程；
- Web 中实际发送给浏览器的内容视为公开内容；
- 发布编译必须明确区分私有资产与公开 Web 投影；
- CI 日志、构建 Artifact、Source Map 和错误信息不得泄露私有实现或未发布分析；
- 生产持久化由 [ADR 0011](0011-rds-mysql-incremental-storage-and-web-release.md)确定为
  阿里云 RDS MySQL、增量数据资产与轻量 Web Release；[ADR 0010](0010-separate-web-api-and-online-submission.md)
  确定独立 Web API 与受认证上传边界，仍不改变私有生产、公开呈现的资产边界。

## 后续实施

- 将本地 Git remote 更新为 `PerrinYong/cid-insights`；
- 校准私有仓库许可证和访问边界；
- 定义 Web 公开字段与不公开字段；
- 配置个人博客子域名、部署方式、SEO 和统计；
- 已建立公开成果仓库及子模块边界；后续增加受控的摘要更新流程；
- 建立周报和自媒体内容模板。

## 替代方案

### 完整工程和数据全部开源

传播和协作成本较低，但无法保护持续投入形成的生产流程和完整分析资产，不采用。

### 所有结果仅私有使用

资产保护最强，但无法形成公共产品、个人品牌和内容业务，不采用。
