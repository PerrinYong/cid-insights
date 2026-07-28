# 目标仓库结构与替换原则

> 目标结构不继承遗留目录约束。本轮只完成框架文档，下一轮在新目录中实施。

## 1. 当前结构

```text
.
├── src/
│   ├── analysis/
│   ├── config/
│   ├── extraction/
│   ├── scripts/
│   ├── steps/
│   ├── utils/
│   └── visualization/
├── frontend/
├── tests/
└── docs/
```

当前结构体现了按处理步骤组织的原型，适合技术验证，但数据实体、应用流程、发布契约和基础设施边界混合。

## 2. 目标结构

```text
.
├── apps/
│   ├── pipeline/
│   │   ├── pyproject.toml
│   │   ├── src/cid_insights/
│   │   │   ├── domain/
│   │   │   ├── ingestion/
│   │   │   ├── parsing/
│   │   │   ├── identity/
│   │   │   ├── enrichment/
│   │   │   ├── quality/
│   │   │   ├── analytics/
│   │   │   ├── content/
│   │   │   └── publication/
│   │   └── tests/
│   └── web/
│       ├── app/
│       ├── components/
│       ├── features/
│       ├── lib/
│       ├── public/
│       └── tests/
├── packages/
│   └── contracts/
│       ├── schema/             # Pydantic-generated JSON Schema
│       └── generated/          # generated TypeScript types
├── config/
│   ├── taxonomy/
│   ├── quality/
│   └── prompts/
├── curation/
│   ├── project-aliases/
│   ├── overrides/
│   └── accepted-issues/
├── content/
│   ├── reports/
│   └── methodology/
├── data/                       # ignored runtime data
│   ├── snapshots/
│   ├── parquet/
│   ├── warehouse/
│   ├── cache/
│   ├── runs/
│   └── releases/
├── tests/
│   ├── fixtures/
│   ├── contract/
│   └── e2e/
├── docs/
├── legacy/                     # temporary, only during replacement
├── scripts/
├── package.json
├── pnpm-lock.yaml
├── pnpm-workspace.yaml
├── pyproject.toml
├── uv.lock
└── .github/workflows/
```

## 3. 替换原则

### 新实现从目标结构开始

不在现有 `src/steps`、中文 CSV 和 `frontend/src` 上继续叠加目标功能。下一轮在 `apps/pipeline` 和 `apps/web` 建设首个完整垂直切片。

### 遗留代码的角色

旧代码只用于：

- 提取真实解析样本；
- 识别已知边界和错误；
- 对比项目数量和字段；
- 复用经过新测试证明正确的纯逻辑。

旧命令、字段和输出路径默认不兼容。

### 新旧结果对比

在切换前，对相同输入比较：

- 项目总数；
- 解析失败；
- 重复识别；
- 关键字段；
- 标签和趋势差异。

差异必须解释。旧结果不是正确性的权威；发现旧错误时，以来源事实和新契约为准。

### 遗留代码处理

1. 新垂直切片不引用遗留运行模块；
2. 新流水线和 Web 达到阶段验收后，将旧实现移入 `legacy/2025-prototype`；
3. 保留一个发布周期用于差异审计；
4. 测试样本和有价值规则迁入新结构；
5. 确认没有用户和自动化依赖后删除遗留目录。

这是一项风险受控的替换，不是为了兼容而渐进改造旧设计。

## 4. 配置边界

- 环境变量：凭据、端点、运行环境；
- 版本化配置：标签、质量规则、提示词和统计定义；
- 运行参数：批次、强制重算、调试范围；
- 业务定义不得散落在视图组件或提示词字符串中。

## 5. 命名

- 代码和机器字段使用稳定英文；
- 用户界面和文档提供中文展示名；
- 文件名不依赖会变化的中文来源标题；
- “report”“statistics”“analysis”等名称需要具体说明层级，避免同一词指代步骤、文件和产品页面。
