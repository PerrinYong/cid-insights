# 统一任务控制面

CID Insights 只有一套任务编排。人类和 Agent 选择同一个步骤、调用同一个跨平台脚本；
区别只在于由谁发起命令，以及 LLM 步骤是直接调用 Codex CLI，还是生成 Prompt 交给
ChatGPT Desktop / 当前 Agent 执行。

## 1. 入口与步骤发现

```powershell
.\scripts\cid-insights.ps1 -Phase Steps
.\scripts\cid-insights.ps1 -Phase Steps -Step Analyze
.\scripts\cid-insights.ps1 -Phase Steps -Json
```

```bat
scripts\cid-insights.bat steps
scripts\cid-insights.bat steps --step analyze
```

```sh
./scripts/cid-insights.sh steps
./scripts/cid-insights.sh steps --step analyze
```

三个入口共享 `scripts/cid_insights.py`。可发现步骤由
`scripts/control-steps.json` 定义；它只描述控制面，不承载业务算法。

## 2. 步骤表

| 阶段 | 步骤 | 作用 |
| --- | --- | --- |
| 检查 | `Preflight` / `Inspect` / `Status` / `Review` | 启动门禁、运行诊断、覆盖状态、复核工作台 |
| 原始数据 | `Prepare` | 增量同步、清洗、规范化并生成变化项目 Job |
| 项目 Insight | `Research` | 研究已有运行的 pending Job |
| 项目 Insight | `Backfill` | 只创建接下来 N 个未覆盖项目的 Job |
| 项目 Insight | `Analyze` | 指定项目或接下来 N 个；创建 Job 后执行 CLI 或生成 Prompt |
| 项目 Insight | `AnalyzeLoop` / `DesktopAnalyze` | Codex CLI 或 Desktop 有界多批分析 |
| 项目 Insight | `Finalize` | 确定性校验、复核分流和正式资产晋级 |
| 程序分析 | `Compile` | 生成 DuckDB、Parquet、统计、趋势、图表和 Serving 数据 |
| 宏观 Insight | `MacroPrepare` | 从冻结统计创建周、月、趋势或专题 Job |
| 宏观 Insight | `MacroResearch` | 调用 Codex CLI 或生成 Desktop Prompt |
| 宏观 Insight | `MacroFinalize` / `MacroApprove` | 校验固化报告并记录 Owner 批准 |
| 线上数据 | `DatabaseMigrate` / `DatabaseStatus` | 初始化或检查 MySQL |
| 线上数据 | `SubmitCurrent` / `PublishOnline` | 首次装载或幂等发布当前数据 |
| 工程 | `Verify` / `Preview` | 完整验证或启动本地 Web |

具体参数不在文档中重复维护。执行前使用 `Steps -Step <id>` 查询当前命令和关联 Prompt。

## 3. 两种执行形式

### 纯脚本式

确定性步骤直接运行脚本。LLM 步骤增加 `-ExecuteAgent` 后，由控制面调用固定模型和 Prompt：

```powershell
# 指定项目或接下来 N 个
.\scripts\cid-insights.ps1 -Phase Analyze -RunId <run-id> -ProjectId <id> -ExecuteAgent
.\scripts\cid-insights.ps1 -Phase Analyze -RunId <run-id> -Limit <N> -ExecuteAgent

# 宏观统计、趋势或周期报告
.\scripts\cid-insights.ps1 -Phase MacroPrepare -ReportType trend
.\scripts\cid-insights.ps1 -Phase MacroResearch -RunId <macro-job-id> -ExecuteAgent
```

### Agent 执行式

Owner 只需告诉 Agent “执行 `<步骤>`”。Agent 应：

1. 阅读根目录 `AGENTS.md`；
2. 运行 `Steps -Step <步骤>` 获取实际命令、参数和 Prompt；
3. 检查前置状态和必要参数后执行控制面脚本；
4. 到达复核、发布、部署、数据库写入或 Git 边界时，按授权停止或继续。

对于 LLM 步骤：

- 允许 CLI 时使用 `-ExecuteAgent`；
- 使用当前 Agent / ChatGPT Desktop 时省略 `-ExecuteAgent`，再完整执行控制面生成的
  `data/owner/analysis-run-request.md` 或 `data/owner/macro-insight-request.md`；
- 多批 Desktop 项目分析先运行 `DesktopAnalyze`，再执行
  `data/owner/project-insight-desktop-request.md`。

两种形式复用相同 Job、Prompt、Schema、去重、模型来源和 Finalize 门禁。

## 4. 标准链路

```text
增量数据：Prepare → Research → Finalize → Compile
指定/回填：Analyze → Finalize → Compile
宏观报告：Compile → MacroPrepare → MacroResearch → MacroFinalize → MacroApprove
首次上线：DatabaseMigrate → SubmitCurrent
日常上线：PublishOnline
交付检查：Verify → Preview
```

`AnalyzeLoop` 已包含逐批 `Finalize`；`DesktopAnalyze` 生成的 Prompt 也要求逐批执行该检查点。
自动日常循环当前暂停，以上步骤由 Owner 或受托 Agent 手动触发。
