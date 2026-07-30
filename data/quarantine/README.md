# 数据隔离区

此目录保留已从正式数据层移出的分析资产，仅用于审计和问题追踪。

隔离内容不会被 `build-serving`、确定性指标、README 数据摘要或网页读取，不能作为正式项目分析引用。

## 2026-07-29：错误 UTC 时间

以下分析版本把 Asia/Shanghai 本地时间直接写成了带 `Z` 的 UTC 时间，导致完成时间晚于真实当前时间。由于原始执行时间无法可靠还原，维护者没有静默改写历史元数据，而是：

1. 将原版本移入 `analysis-artifacts/` 隔离目录；
2. 在质量规则中增加“分析时间位于 Agent 运行区间”和“Agent 完成时间不得在未来”检查；
3. 通过 `Analyze --project-id`（底层为 `prepare-projects`）创建指定项目增量任务；
4. 待新版本完成研究、证据快照和校验后，再进入正式数据层。

受影响的项目：

- `project-4ed91ce77a11a51b7e39`（agent-xiaohongshu-workbench）
- `project-65043dbbf0d97433f3d8`（shex）
- `project-65b98821058b694917c1`（Invoice-Downloader）
- `project-a4942d7b64ba63b8ff02`（Fin-Agent）
- `project-a71705f0739af3cbff1e`（moyu-fish）

隔离目录是只读审计记录。修复应生成新的 Analysis Artifact，不得把隔离文件直接移回正式目录。

## 2026-07-29：旧模型分析失效

项目 Owner 要求所有正式项目 Insight 至少由 GPT-5.6 级别或后续模型执行。质量策略 `1.2` 因此规定：

- Agent 必须是 `codex` 或 `chatgpt`；
- `agent-run.json.model` 必须是可验证的 GPT-5.6 或后续模型标识；
- DeepSeek、GPT-5、模型未知或缺少运行证明的结论一律不进入正式聚合与展示；
- 原有结论只保留为审计历史，不得改名或改元数据冒充新模型结果；
- 项目必须重新生成 Analysis Job，由符合门槛的模型完成证据约束研究。

本轮另有 42 份 GPT-5 分析版本从正式目录移入隔离区。仓库当前未发现仍作为正式 Analysis Artifact 使用的 DeepSeek 结果；即使未来导入历史文件，程序化发布门槛也会拒绝它们。
