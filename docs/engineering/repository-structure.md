# 仓库结构与替换原则

> 状态：V1.1 框架已落地

## 1. 当前结构

```text
.
├── apps/
│   ├── pipeline/
│   │   ├── src/cid_insights/
│   │   │   ├── contracts/
│   │   │   ├── services/
│   │   │   └── workflows/
│   │   └── tests/
│   └── web/
│       ├── public/
│       └── src/
│           ├── components/
│           ├── data/
│           ├── lib/
│           ├── router/
│           ├── styles/
│           ├── types/
│           └── views/
├── automation/
│   ├── prompts/
│   └── runbooks/
├── config/
│   ├── prompts/
│   ├── quality/
│   ├── schedules/
│   ├── sources/
│   └── taxonomy/
├── packages/contracts/
│   └── schema/
├── tests/fixtures/
├── data/                       # 运行数据，默认忽略
├── docs/
├── legacy/2025-prototype/      # 旧 Python / DeepSeek / Vue 原型
├── pyproject.toml
├── package.json
└── .github/workflows/
```

## 2. 边界

- `apps/pipeline`：确定性领域逻辑、契约和应用工作流；
- `apps/web`：只消费 serving bundle 的产品界面；
- `packages/contracts`：机器可验证共享契约；
- `config`：版本化业务定义；
- `automation`：Agent Prompt 和运行手册；
- `tests/fixtures`：合成、可审计样本；
- `data`：本地与 CI 运行产物，不作为源代码；
- `legacy`：只用于样本和差异审计，不被新应用导入。

## 3. 数据目标结构

```text
data/
├── raw/
├── source-snapshots/
├── change-events/
├── analysis-jobs/
├── analysis-artifacts/
├── review-queue/
├── canonical/
├── enriched/
├── metrics/
├── insights/
├── publications/
├── serving/
└── runs/
```

框架当前只建立 `runs/` 的幂等目录。其余目录在对应垂直切片具备数据契约后创建。

## 4. 替换原则

1. 新功能只在 `apps/` 和新契约中实现；
2. 不兼容旧 CLI、中文 CSV、DeepSeek 缓存和批次符号链接；
3. 需要复用的遗留纯逻辑必须先迁移并通过新测试；
4. 对同一真实输入比较项目数、失败、身份和关键字段；
5. 旧结果不是正确性权威，差异以来源事实和新契约解释；
6. 在新垂直切片达到发布门槛前保留 `legacy/`。

## 5. 配置边界

- 环境变量：凭据、端点、运行环境；
- 版本化配置：来源、taxonomy、质量规则、Prompt、日程和统计定义；
- 运行参数：run ID、阶段、调试范围；
- 业务定义不得散落在视图组件或 Scheduled task 临时文本中。
