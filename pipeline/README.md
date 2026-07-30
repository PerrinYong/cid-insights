# CID Insights Pipeline

这里是 V1.1 的确定性数据生产程序。它负责固定上游 revision、解析四个来源板面、
稳定身份、变化检测、Analysis Job、Agent 结果审查、正式分析晋级、基础指标、
交叉矩阵、关联规则、相似度、洞察候选、不可变 serving bundle、浏览器数据发布和
JSON Schema 导出。Codex / ChatGPT 负责研究任务；程序将每个通过校验的 serving
版本同步持久化为可查询的 DuckDB catalog 与 Canonical / Enriched / Metrics Parquet。

```bash
uv sync --extra dev --locked
uv run python -m cid_insights export-schemas
uv run python -m cid_insights bootstrap-baseline
uv run python -m cid_insights inspect-production-readiness
uv run python -m cid_insights inspect-runs --active-only
uv run python -m cid_insights render-review-workspace
uv run python -m cid_insights inspect-coverage
uv run python -m cid_insights scaffold-run --run-id local-demo
uv run python -m cid_insights prepare-backfill --run-id backfill-local --limit 5
uv run python -m cid_insights begin-research-attempt --job-directory data/runs/local-demo/jobs/pending/<job-id>
uv run python -m cid_insights finish-research-attempt --job-directory data/runs/local-demo/jobs/pending/<job-id> --outcome success
uv run python -m cid_insights validate-bundle --directory tests/fixtures/analysis-bundle
uv run python -m cid_insights prepare-run --run-id local-demo
uv run python -m cid_insights process-run --run-directory data/runs/local-demo
uv run python -m cid_insights resume-review --run-directory data/runs/local-demo --job-id <job-id> --note "<review decision>"
uv run python -m cid_insights publish-run --run-directory data/runs/local-demo
uv run python -m cid_insights publish-approved --run-directory data/runs/backfill-local
uv run python -m cid_insights render-readme-summary
uv run python -m cid_insights render-owner-status
npm --prefix apps/web run capture:previews
```

`bootstrap-baseline` 只初始化增量比较起点；`inspect-coverage` 按当前模型来源策略
计算合格分析、失效正式资产、活动队列和未排队项目，并以正式 Agent Run 的观测耗时生成
当前额度和多周期容量情景；`prepare-backfill` 只从仍需正式 Insight 且未处于活动队列的
项目中生成有界任务。`resume-review` 保留首次分流原因、复核前后 Bundle
指纹、修正状态与人工说明，再把已编辑任务送回同一套 Schema、证据、taxonomy 和
置信度校验；多轮复核不会覆盖最初审计起点。

`inspect-production-readiness` 在任何无人值守写入前验证仓库根、完整 Git 工作区、来源
基线、关键配置、链接健康 / 身份审计状态兼容性，以及 Codex Desktop 实际
`automation.toml` 与版本化日程在模型、时间、状态、执行目录和 Prompt 等关键字段上的
一致性，并要求任务绑定具体 Codex 项目；失败时输出机器可读 `issues` 并非零退出，不会
修改任务或重建状态。

`inspect-runs` 输出机器可读 JSON，使用磁盘上的任务目录重新计算 pending、approved、
review required 和 rejected 数量，并分别选择日常来源运行与维护运行。Scheduled task
必须先读取该报告；它以 pending 状态决定恢复动作，并跨所有任务终态保留研究尝试、失败、
中断、发生重试的 Job 和 Owner 授权统计。去掉 `--active-only` 可以审计已完成运行，不会
因为 Job 已移动到 completed、review queue 或 rejected 而丢失尝试历史。
`operator_attention_required=true` 时不得自行越过人工复核或修复门槛。
`render-review-workspace` 只读取本地 review / rejected 队列并生成
`data/owner/review-workspace.html`；它不写回任务、不暴露 Evidence 摘录，也不进入 Git
或公开 Serving。Owner 修订任务文件后仍必须使用 `resume-review` 留痕并重新通过完整校验。

`begin-research-attempt` 为一个 Analysis Job 建立幂等、有上限的研究尝试；未超时的
active 尝试不会重复开始，超时尝试会记为 interrupted，重试前的部分输出会保存到
`attempt-history`。默认上限和超时来自 `config/schedules/daily.json`，当前为 3 次和
120 分钟。达到上限只能由 Owner 审阅后使用 `authorize-research-retry` 留痕增加次数。
`process-run` 在发现完整 Bundle 时会补记仍为 active 的尝试为成功，避免 Agent 在最后
一步中断后形成无法恢复的假 active 状态。通过校验的 `research-attempts.json` 会随正式
Analysis Artifact 持久化并参与 Bundle 指纹；契约上线前没有账本的历史资产保持兼容，但
其失败、超时和重试历史明确视为未知。

`publish-run` 在浏览器数据和来源基线推进前构建分析快照并执行 SQL 对账；分析快照
失败时运行保持 `aggregating`。已有 serving 可通过 `build-analytical` 独立重建，
输出位于 `data/analytical/{data_version}`。`publish-approved` 只用于仍有 pending 的
人工复核或历史回填运行：它晋级已批准资产并重建公开数据，但不关闭运行或推进来源基线。
两个 `render-*` 命令分别同步 README 与 Owner 当前状态中的受控生成区块。
