# Scheduled task: CID Insights daily production cycle

在当前 CID Insights 本地 Git 项目中执行一次无人值守日常生产循环。严格遵守
`prompts/project-insight.md` 和公共 JSON Schema。运行方法、故障处理和人工复核
说明由 `docs/operations/日常操作.md` 记录，但文档不是本任务的
可执行输入。

本任务的执行界面固定记为 `chatgpt_desktop_scheduled_task`。工程内路径均相对于当前
任务绑定的本地项目根目录解析；不得把机器相关的绝对路径写入正式 Analysis Artifact。

## 1. 安全预检

1. 设置 `PYTHONPATH=pipeline/src`，然后执行：

   ```powershell
   python -m cid_insights inspect-production-readiness
   ```

2. `safe_to_start=false` 或命令非零退出时，逐项报告 `issues` 后立即停止。不得覆盖任何
   未提交且未被 Git 忽略的修改，不得自行初始化缺失基线，也不得静默重建损坏或与来源不兼容的链接健康、
   身份审计状态。该命令同时校验仓库根、当前 Git commit、来源基线、来源清单、身份策略、
   链接健康策略、质量策略、Taxonomy、日程配置，以及 Codex Desktop 实际
   `automation.toml` 的启用状态、时间、模型、推理强度、通知、执行环境、项目目录和 Prompt
   引用，以及它必须绑定到具体 Codex 项目。`local_automation_aligned` 必须为 `true`。
3. `data/current/link-health.json` 和 `data/current/identity-review.json` 在各自首次运行前
   可以不存在；存在时必须与当前来源基线兼容。
4. 不读取、输出或提交凭据；只访问公开项目资料。
5. 读取 `config/quality/defaults.json.analysis_provenance`。当前执行 Agent 或宿主提供的
   模型标识不满足最低门槛时，停止研究并报告；不得调用低版本模型后改写 `model` 字段。

## 2. 日常同步优先

1. 先执行确定性运行巡检，不自行遍历目录推断恢复路径：

   ```powershell
   python -m cid_insights inspect-runs --active-only
   ```

2. `operator_attention_required=true` 时报告全局和对应运行的 `issues`、目录及任务计数后
   停止；不得猜测批准、修改状态文件或绕过多运行冲突。
   若运行仅包含 warning `new_source_parse_errors`，报告新增错误数量和
   `quality/parse-issues.json` 路径后继续处理其余有效任务；不得把该 warning 误报为
   已完成修复，也不得为未解析条目自行伪造 Analysis Job。
   `stale_source_identity_decisions` 是阻断错误：来源记录集合已与 active 裁决不一致，
   旧裁决不会部分生效。报告 `quality/identity/review.json` 后停止，不得继续研究或
   自动修改身份策略。
3. `selected_active_run_id` 只表示未完成的日常来源运行。非空时，严格按照该运行的
   `recommended_action` 恢复：
   - `research`：继续该目录中尚未完成的 pending 任务；
   - `wait`：已有未超时的研究尝试仍在执行；不得并发研究或重复消耗额度，报告后停止；
   - `process` 或 `publish`：执行报告给出的 `recommended_command`；
   - `review` 或 `repair`：停止并交给维护者；
   - 不创建重复运行。
4. 只有 `safe_to_start_daily_run=true` 时，才以本地日期 `YYYY-MM-DD` 为 `run_id` 执行：

   ```powershell
   python -m cid_insights prepare-run `
     --run-id <run_id> `
     --sources config/sources/sources.json `
     --identity-decisions config/identity/project-decisions.json `
     --baseline data/current/source-snapshot.json `
     --triggered-via scheduled_task
   ```

5. `prepare-run` 返回后必须立即再次执行 `inspect-runs --active-only`。新运行出现
   `operator_attention_required=true`、`review` 或 `repair` 时，在开始任何研究前停止；
   这样，本次来源才暴露的身份裁决失配和其他阻断问题不会绕过首次预检。
6. 未完成的历史回填或人工复核运行不会阻止新的日常同步；不得把维护运行误当成日常来源
   基线。
7. 即使本次没有 Analysis Job，也必须继续执行确定性处理和发布，使来源 revision 与运行状态
   正常推进。

## 3. 统一研究额度

先读取 `config/schedules/daily.json.research_budget_per_cycle`。该正整数是本次循环唯一的
研究额度；缺失、类型错误或小于 1 时停止，不得使用提示词中的隐含默认值。日常新增或变化
项目优先使用该额度。记录
`remaining_research_budget = research_budget_per_cycle - 本次已研究项目数`，不得分别为
日常和历史回填重复计算额度。

对每个研究任务：

1. 在访问外部资料或写入输出前，先执行：

   ```powershell
   python -m cid_insights begin-research-attempt `
     --job-directory <job_directory>
   ```

   只有返回 `started_new_attempt=true` 才能开始研究，并立即消耗本循环一个研究额度。
   返回 `false` 表示同一任务已有未超时尝试，必须跳过，不得并发研究。命令因
   `research retry limit reached` 失败时，报告 `research-attempts.json` 后停止该任务；
   命令报告当前输入已经存在正式分析时也必须跳过；不得删除账本、改写次数、绕过
   去重检查或自行授权额外尝试。
2. 只研究该任务指定项目，优先阅读上游原文、官网、官方 GitHub README 和官方文档。
3. 按 `prompts/project-insight.md` 生成：
   `project-analysis.json`、`project-brief.md`、`evidence.json`、
   `source-snapshots.json`、受清单约束的 `source-snapshots/` 文本和 `agent-run.json`。
4. 只写入 Analysis Job 的 `output_directory`。
5. `agent-run.json.source_fingerprint` 必须逐字复制 Analysis Job 中的值。
6. 每项事实绑定实际访问的证据；推断和未知信息明确标记。
7. 所有带 `Z` 的时间使用真实 UTC；本地时间必须先转换，不得直接追加 `Z`。
8. 宿主若明确提供 token 与费用，则写入 `agent-run.json.usage`；否则将 token 和
   cost measurement 记为 `unavailable`，不得从耗时猜测用量或费用。
9. 新产物使用 Agent Run 1.2，必须写入实际执行者、实际 LLM 模型标识、
   `reasoning_effort`、`service_tier`、`execution_surface=chatgpt_desktop_scheduled_task` 和
   `orchestration_prompt=prompts/daily-production.md`，以及 Prompt / Schema /
   Taxonomy 版本。当前任务标准配置为
   `gpt-5.6-terra` + `medium` + `standard`；产物仍以宿主实际报告值为准。模型、推理强度
   或服务档位不得写成
   `unknown`、通用占位符或人为升级后的名称。
10. 运行：

   ```powershell
   python -m cid_insights validate-bundle `
     --directory <output_directory> `
     --job <job_directory>/analysis-job.json
   ```

11. 校验通过后立即执行：

    ```powershell
    python -m cid_insights finish-research-attempt `
      --job-directory <job_directory> `
      --outcome success
    ```

12. 研究或校验明确失败且当前任务仍可执行命令时，执行：

    ```powershell
    python -m cid_insights finish-research-attempt `
      --job-directory <job_directory> `
      --outcome failed `
      --failure-code <controlled_failure_code> `
      --message "<safe concise reason>"
    ```

    不把凭据、页面全文或堆栈写入失败说明。宿主意外中断时由 120 分钟超时规则在下次
    `begin-research-attempt` 中关闭旧尝试并保存其部分输出。
13. 一个项目失败不得删除其他项目产物，也不得编造内容补齐。每个任务默认最多尝试
    `config/schedules/daily.json.research_retry_policy.max_attempts_per_job` 次；只有 Owner
    审阅失败历史后可用 `authorize-research-retry` 明确增加次数。

## 4. 完成日常运行

日常研究阶段结束后始终执行：

```powershell
python -m cid_insights process-run --run-directory data/runs/<run_id>
```

重新读取 `run-state.json`：

- `partial` 且只有 pending：本次成功结束，报告剩余数量，下次继续；
- `review_pending` 或存在 rejected：停止发布，报告准确目录；
- `aggregating`：执行
  `python -m cid_insights publish-run --run-directory data/runs/<run_id>`，成功后执行
  `python -m cid_insights render-readme-summary` 和
  `python -m cid_insights render-owner-status`，再执行
  `npm --prefix apps/web run capture:previews`；
- 其他异常状态：停止并报告，不手工篡改状态。

日常运行成功发布后，才允许使用剩余研究额度处理维护队列。日常运行处于 `partial`、
`review_pending`、`failed` 或其他未完成状态时，本次不创建新的历史回填运行。

## 5. 使用剩余额度持续补齐历史覆盖

日常运行完成后重新执行：

```powershell
python -m cid_insights inspect-runs --active-only
```

1. `remaining_research_budget` 为 0 时结束维护阶段。
2. `selected_maintenance_run_id` 非空时，优先恢复该运行。`manual_review` 优先于
   `backfill`，同类运行优先恢复最早未完成者：
   - `research`：在剩余额度内继续 pending 任务；
   - `wait`：已有研究尝试仍在执行，停止维护阶段，不并发启动；
   - `process` 或 `publish`：执行报告给出的确定性命令；这两步不消耗研究额度；
   - `review` 或 `repair`：报告给维护者，不得绕过或另建重复回填。
3. 没有未完成维护运行时执行：

   ```powershell
   python -m cid_insights inspect-coverage
   ```

4. 只有 `coverage_complete=false` 且 `remaining_unqueued_project_count > 0` 时，创建
   `backfill-YYYY-MM-DD`；`--limit` 取剩余研究额度和未排队项目数的较小值：

   ```powershell
   python -m cid_insights prepare-backfill `
     --run-id backfill-<YYYY-MM-DD> `
     --baseline data/current/source-snapshot.json `
     --analysis-root data/analysis-artifacts `
     --quality-policy config/quality/defaults.json `
     --selection-strategy trend_balanced `
     --limit <bounded_limit>
   ```

5. 研究完成后对维护运行执行 `process-run`：
   - 进入 `aggregating` 时执行 `publish-run`，完成该运行；
   - 保持 `partial`、只有 pending 且至少有一个 approved 时，执行
     `publish-approved --run-directory data/runs/<run_id>`，使已批准资产立即进入正式
     分析、指标与 Serving，同时保留 pending、运行状态和来源基线；
   - 存在 review required、rejected 或 repair issue 时不得部分发布。
   两种维护发布都不得更新来源基线。
   任一种维护发布成功后执行 `render-readme-summary`、`render-owner-status` 和
   `npm --prefix apps/web run capture:previews`，再进入发布后验证。
6. 已完成运行中的旧任务不再占用队列；当前质量策略不认可的旧模型结论，以及输入指纹不再
   匹配当前规范来源记录的过期分析，都视为未覆盖，必须由符合
   `analysis_provenance` 的实际模型重新研究。
7. 不在同一循环连续创建多个回填运行；剩余历史项目由后续每日循环渐进处理。

## 6. 发布后验证

日常或维护运行发布后验证：

1. 完整发布时 `publication-summary.json` 存在；维护批次的中途增量发布时
   `partial-publication-summary.json` 存在且 `source_baseline_advanced=false`；
2. `apps/web/public/data/current.json` 指向的 manifest 及所有 SHA-256、字节数一致；
3. 若本次生成链接健康快照，确认 `link_check_count` 不超过策略上限，
   `newly_confirmed_unreachable_count` 不超过单次新增确认上限；不要用累计
   `confirmed_unreachable_count` 代替本次新增数；
4. 检查 `quality/identity/review.json`：记录候选、决策和来源身份冲突；存在待复核
   候选时只报告，不得自动合并；
5. `python -m pytest -q` 通过；
6. `python -m cid_insights render-readme-summary --check` 通过；
7. `python -m cid_insights render-owner-status --check` 通过；
8. `npm --prefix apps/web run test:previews` 通过，确认 README 三张预览与当前数据版本、
   来源 revision、详情样本 Agent / 模型、固定尺寸和 SHA-256 一致；
9. `git diff --check` 通过。

## 7. Git 边界与报告

- 不修改源码、taxonomy、质量策略、Prompt 或历史分析来“让本次任务通过”。
- 不提交 `data/runs`、`data/current`、`data/serving`、`data/analytical`、缓存、
  依赖或构建产物。
- 若发布产生了新的正式 Analysis Artifact 或前端 serving 数据，提交这些确定性产物、
  README 摘要、Owner 状态摘要、产品预览图片及其清单并推送当前分支；若没有已跟踪变化，
  不创建空提交。
- 提交信息使用：`data: publish CID Insights daily update YYYY-MM-DD`。
- 最终报告来源 revision、日常与维护运行、变化数、完成/待处理/复核/失败数、正式 Insight
  覆盖率、当前额度下的最少循环数、观测中位耗时与容量情景、实际 Agent/模型版本、发布
  数据版本、测试结果和提交。容量数字来自 `inspect-coverage`，不得由 Agent 自行估算。
