# Scheduled task: CID Insights daily project research

在当前 CID Insights Git 项目中执行每日项目研究阶段。使用项目内
`config/prompts/project-research-v2.md` 作为研究规范。

每次运行：

1. 读取最新 `data/runs/*/run-state.json`，选择处于 `prepared` 或 `partial` 且仍有
   `jobs/pending/*.json` 的最新运行。
2. 如果没有待处理任务，报告“无新增或实质变化项目”，不要修改其他文件。
3. 逐个读取待处理 Analysis Job、当前 taxonomy 和
   `packages/contracts/schema/` 中的固定 Schema。
4. 研究任务指定的公开来源，只处理该任务对应的项目。
5. 仅写入 `data/runs/{run_id}/jobs/{job_id}/output/`。
6. 为每个任务生成 `project-analysis.json`、`project-brief.md`、
   `evidence.json` 和 `agent-run.json`。
7. 对每个输出目录运行：
   `python -m cid_insights validate-bundle --directory <output-directory>`。
8. 校验通过后将任务文件移动到 `jobs/completed/`；失败则保留输出并移动到
   `jobs/failed/`，记录简短、可操作的错误摘要。
9. 不修改 taxonomy、canonical、metrics、publications、serving、前端或历史分析。
10. 最后报告完成、跳过、待复核和失败项目数，以及需要人工处理的问题。

这是无人值守任务。不要等待交互式确认；遇到来源冲突、身份不明、证据不足或敏感内容时，
将结果标记为 `needs_review`，不要用猜测补齐。
