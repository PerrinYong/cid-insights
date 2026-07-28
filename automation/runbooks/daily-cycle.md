# 每日内容生产运行手册

> 状态：prepare、确定性审核、晋级、聚合与前端数据发布可运行；正式 Scheduled
> task 尚未创建。

## 1. 运行边界

日常流程由两种执行者协作：

- 确定性程序：准备任务、校验、合并、统计、生成 serving bundle；
- Codex / ChatGPT 定时任务：研究任务清单中的新增或实质变化项目。

Agent 只能写入单个任务的 `output/` 目录。它不修改正式数据、不计算全局指标、不发布网站。

## 2. 推荐节奏

| 时间（Asia/Shanghai） | 阶段 | 执行者 | 失败处理 |
|---|---|---|---|
| 01:00 | prepare | 程序 | 保留最近成功来源版本 |
| 01:15 | research | Codex / ChatGPT Scheduled | 单项目失败隔离 |
| 02:00 | validate | 程序 | 失败项进入 review queue |
| 02:15 | aggregate | 程序 | 不合并未通过产物 |
| 02:30 | publication-ready | 程序 | 不影响当前公开版本 |
| 工作日白天 | review | 人工 | 只处理异常和重点案例 |

实际定时配置见 `config/schedules/daily.json`。

## 3. Codex / ChatGPT 定时任务

当前官方能力允许桌面端 Scheduled task 在本地项目目录或隔离 worktree 中运行。需要：

- 机器保持开机；
- ChatGPT 桌面应用保持运行；
- 项目路径在运行时仍可访问；
- 默认沙箱允许读取项目、访问必要的公开网页并写入工作区；
- 在正式启用前先手动测试提示词，并检查最初几次运行。

建议创建“独立 scheduled task”，而不是依赖长期聊天上下文。提示词使用
`automation/prompts/daily-project-research.md`，项目选择当前仓库，初期使用隔离 worktree。

参考：[OpenAI Scheduled tasks](https://learn.chatgpt.com/docs/automations.md)。

## 4. 本地框架命令

```powershell
$env:PYTHONPATH = "apps/pipeline/src"

python -m cid_insights export-schemas
python -m cid_insights scaffold-run --run-id 2026-07-29
python -m cid_insights prepare-run `
  --run-id 2026-07-29 `
  --sources config/sources/sources.json `
  --baseline data/current/source-snapshot.json
python -m cid_insights process-run `
  --run-directory data/runs/2026-07-29
python -m cid_insights publish-run `
  --run-directory data/runs/2026-07-29
python -m cid_insights validate-bundle --directory tests/fixtures/analysis-bundle
```

`scaffold-run` 只建立幂等目录和初始状态，不伪造来源变化或 Agent 结果。
`prepare-run` 固定上游 revision、保存原始文件、解析来源记录、输出质量问题与变化
事件，并创建幂等 Analysis Job。首次建立基线时省略 `--baseline`。
Agent 只写入任务输出目录；`process-run` 由程序执行跨文件关系、证据来源、
taxonomy、置信度与复核阈值检查，并将任务独立路由到 approved、review required、
rejected 或 pending。一个任务失败不会阻断其他已完成任务。
`publish-run` 晋级 approved 产物，构建不可变 serving，发布浏览器所需数据，并在
所有发布步骤成功后原子推进 `data/current/source-snapshot.json`。重复执行已完成
的运行会返回同一发布摘要。存在 pending、rejected 或 review-required 任务时不会
推进发布和来源基线，必须先解决或做出明确复核决定。

## 5. 运行目录

```text
data/runs/{run_id}/
├── run-state.json
├── input/source-snapshots/
├── parsed/source-snapshot.json
├── change-events/
├── jobs/
│   ├── pending/
│   ├── completed/
│   └── failed/
├── review-queue/
├── quality/parse-issues.json
├── validated/
├── metrics/
├── serving/
└── logs/
```

运行数据默认不进入 Git。`publish-run` 将通过审核的项目分析以不可变版本晋级到
`data/analysis-artifacts/`；同一 analysis ID 内容冲突时拒绝覆盖。

## 6. 人工复核

优先处理：

1. 官网与 README 冲突；
2. 项目身份或主入口不确定；
3. 首页重点和专题代表案例；
4. 技术或商业信息主要依赖推断；
5. Schema、证据或 taxonomy 校验失败；
6. Agent 主动标记 `needs_review`。

## 7. 安全与恢复

- Scheduled task 使用最窄可行权限；
- 凭据只来自环境或平台密钥，不写入任务产物；
- 同一 `job_id` 重试不得产生第二个逻辑结果；
- 发布失败不回滚已完成研究，也不替换当前公开版本；
- 发布失败不推进来源基线；修复后可从同一运行目录重试；
- 无新增项目时任务成功结束，不生成空洞报告；
- worktree 定期清理，重要运行结果通过正式合并流程保留。
