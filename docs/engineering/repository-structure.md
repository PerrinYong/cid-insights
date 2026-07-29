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
│   ├── identity/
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
- `apps/web/src/data`：版本化 serving 协议的读取、缓存、标签映射和展示适配；
- `apps/web/src/types`：展示层共享类型，不充当后端公共协议；
- `packages/contracts`：机器可验证共享契约；
- `config`：版本化业务定义，包括可撤销项目身份决策；
- `automation`：Agent Prompt 和运行手册；
- `tests/fixtures`：合成、可审计样本；
- `data/analysis-artifacts`：通过审查的不可变分析资产，进入版本控制；
- `data/quarantine`：已作废的只读审计资产，进入版本控制但永不参与聚合或展示；
- `data` 其余目录：本地与 CI 可重建运行产物，默认不进入版本控制；
- 旧原型不保留在当前工作树中；需要审计时使用 Git 历史。

## 3. 数据目标结构

```text
data/
├── raw/
├── source-snapshots/
├── change-events/
├── analysis-jobs/
├── analysis-artifacts/
├── quarantine/
├── review-queue/
├── analytical/
│   └── {data_version}/
│       ├── canonical/
│       ├── enriched/
│       ├── metrics/
│       └── catalog.duckdb
├── insights/
├── publications/
├── serving/
└── runs/
```

当前已使用 `analysis-artifacts/`、`quarantine/`、`analytical/`、`serving/`、`current/` 与
`runs/`。`analytical/{data_version}` 以一个原子版本目录同时保存 Canonical、
Enriched 与 Metrics Parquet、可查询 DuckDB catalog 和对账 manifest，避免三个顶层
目录分别切换造成跨层版本不一致。该目录可由正式资产与 serving 重建，不进入 Git。

## 4. 依赖原则

1. CLI 和文件系统适配可以依赖契约与工作流，契约不得反向依赖 CLI；
2. 工作流只依赖契约和标准库，不依赖 Web 或未来存储实现；
3. Web 组件依赖展示类型，不直接依赖 Python 内部模型；
4. 图表注册只负责 ECharts 模块装配，不包含业务指标；
5. 浏览器只读取已校验 serving 数据；样本不足必须显示限制而不是生成演示结论；
6. 未出现第二个真实实现前，不引入抽象仓储、插件或通用 service 层；
7. 不兼容旧 CLI、中文 CSV、DeepSeek 缓存和批次符号链接；
8. 旧结果不是正确性权威，差异以来源事实和新契约解释。

## 5. 配置边界

- 环境变量：凭据、端点、运行环境；
- 版本化配置：来源、项目身份、taxonomy、质量规则、Prompt、日程和统计定义；
- 运行参数：run ID、阶段、调试范围；
- 业务定义不得散落在视图组件或 Scheduled task 临时文本中。
