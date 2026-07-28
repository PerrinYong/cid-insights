# 仓库结构与模块边界

> 状态：V1.1 框架已落地

## 1. 当前结构

```text
.
├── apps/
│   ├── pipeline/
│   │   ├── src/cid_insights/
│   │   │   ├── contracts/
│   │   │   └── workflows/
│   │   └── tests/
│   └── web/
│       ├── public/
│       └── src/
│           ├── charts/
│           ├── components/
│           ├── data/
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
├── pyproject.toml
├── package.json
└── .github/workflows/
```

## 2. 边界

- `apps/pipeline/src/cid_insights/contracts`：外部数据契约、跨文件一致性与契约文件读写；
- `apps/pipeline/src/cid_insights/workflows`：每日运行生命周期和状态流转；
- `apps/pipeline/src/cid_insights/cli.py`：命令行适配，不承载领域规则；
- `apps/web`：只消费 serving bundle 的产品界面；
- `apps/web/src/charts`：图表库注册和图表级适配；
- `apps/web/src/components`：可复用展示组件及其紧邻状态定义；
- `apps/web/src/data`：当前明确标识的框架演示数据，未来由 serving 适配替换；
- `apps/web/src/types`：展示层共享类型，不充当后端公共协议；
- `packages/contracts`：机器可验证共享契约；
- `config`：版本化业务定义；
- `automation`：Agent Prompt 和运行手册；
- `tests/fixtures`：合成、可审计样本；
- `data`：本地与 CI 运行产物，不作为源代码；
- 旧原型不保留在当前工作树中；需要审计时使用 Git 历史。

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

## 4. 依赖原则

1. CLI 和文件系统适配可以依赖契约与工作流，契约不得反向依赖 CLI；
2. 工作流只依赖契约和标准库，不依赖 Web 或未来存储实现；
3. Web 组件依赖展示类型，不直接依赖 Python 内部模型；
4. 图表注册只负责 ECharts 模块装配，不包含业务指标；
5. 演示数据必须通过模块名和界面提示明确标识；
6. 未出现第二个真实实现前，不引入抽象仓储、插件或通用 service 层；
7. 不兼容旧 CLI、中文 CSV、DeepSeek 缓存和批次符号链接；
8. 旧结果不是正确性权威，差异以来源事实和新契约解释。

## 5. 配置边界

- 环境变量：凭据、端点、运行环境；
- 版本化配置：来源、taxonomy、质量规则、Prompt、日程和统计定义；
- 运行参数：run ID、阶段、调试范围；
- 业务定义不得散落在视图组件或 Scheduled task 临时文本中。
