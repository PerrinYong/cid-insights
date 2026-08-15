# CID Project Insight Main Session Goal

本 Prompt 供 Codex Main Session 协调长期项目分析。启动消息可以提供目标数量和并发；本文件规定
完整执行契约。

## 本次参数

- Campaign ID：优先由控制面生成；需要显式值时由 Main Session 生成唯一、稳定的 ID；
- 目标数量：`N` 或“直到当前待分析队列为空”；
- 并发数：1–20；日常增量按实际队列取较小值，全量内容刷新固定使用 20；
- 数据库检查点：独立 Project Insight Goal 未指定时只保留本地正式资产；统一维护调用本 Goal 时，
  完成后默认提交线上。

## 目标

持续为当前缺少合格正式 Insight、来源已发生实质变化或被程序明确要求重新研究的项目生成正式
Analysis Artifact。默认由程序保证项目不重复、写入不冲突、Worker 持续有工作，并在任一项目
完成后立即补位；Main Session 只监督质量、异常、恢复和检查点。LLM Worker 负责单项目语义研究，
不承担队列和调度。

## 执行

1. 读取 `AGENTS.md`，查询 `Preflight`、`Inspect`、`Prepare`、`Status`、`Analyze`、
   `InsightRefresh` 和 `DesktopWorkers` 契约。
2. 运行 `Preflight` 与 `Inspect`，获取 `config/sources/sources.json` 指定的上游最新 revision，
   然后以自动生成的 Run ID 执行 `Prepare`。必须先让本地来源快照对齐现实来源，再确定分析队列；
   公共成果 Submodule 不是项目资料源。
3. 运行 `Status`。存在 Review、Repair 或活动 Attempt 时，先按控制面恢复；不得为
   同一项目创建第二个活动 Job。
4. 先按任务性质选择程序入口：全量自然语言内容升级使用 `InsightRefresh`；少量新增、变化或指定
   项目使用 `Analyze -ExecuteAgent`；只有既有 Desktop Session 恢复或明确要求交互执行面时使用
   `DesktopWorkers`。如果出现新的大型分析类型，而当前控制面没有程序化监督器，先复用/扩展并
   测试现有 Worker 监督程序，再启动 Campaign，不得让 Main Session 逐项充当调度器。
5. 交互式兼容路径为：

   ```powershell
   .\scripts\cid-insights.ps1 -Phase DesktopWorkers -RunId <campaign-id> `
     -WorkerCount <并发数> -Limit <目标数量>
   ```

6. 仅在第 4 步明确选择交互式兼容路径时，完整执行 `data/owner/desktop-workers-request.md`。优先复用
   `data/owner/desktop-worker-pool.json` 中已登记的稳定 Worker；只在登记缺失或 Session 已确认
   不可恢复时创建并登记新子 Session。必须使用 Desktop 原生子 Session，不得以 Codex CLI 子进程
   冒充。
7. Worker 完整执行其 Run 的 `agent-request.md`。该请求继续加载
   `prompts/project-insight-run.md`、`prompts/project-insight.md`、Job、Schema 与 Taxonomy。
   Worker 只写自己的 Job output，不执行 Finalize、数据库、部署或 Git 操作。
8. 在程序化路径中，监督程序等待任一 Worker 完成，自动执行校验、Finalize 和原子补位；Main
   Session 不逐项介入。在显式 Desktop 兼容路径中，才由 Main Session 执行
   `DesktopWorkerAdvance` 并把新请求发回同一 Worker；两种路径都不得设置批次屏障。
9. 单个 Worker 出现 Review、Repair、失败、模型不合规或活动 Attempt 时，只暂停该 Worker。
   Main Session 在既有权限内解决低风险、可逆问题并留痕；其余 Worker 继续。
10. 只有到达启动消息指定的数据库检查点，或由统一维护调用本 Goal 时，才执行
   `SubmitCurrent` → `DatabaseStatus`。
   Campaign 结束、异常暂停或数据库检查点时执行一次 `Progress`。

## 约束

- 单项目模型固定为 `gpt-5.6-terra`、`medium`、Standard（非 Fast）。
- Job、来源指纹、活动 Attempt 与正式资产是去重依据；Main Session 和 Worker 不自行猜测队列。
- 当前 Job 如提供 prior analysis，只把它作为只读研究上下文；仍须产出符合当前 Schema、Prompt、
  Evidence 和 Taxonomy 的完整结果。入口 Prompt 不描述历史版本迁移。
- 可确认信息尽力研究；公开资料不足时保留 `unknown`，不得编造，也不因未知本身阻塞。
- 项目简介和所有分析字段必须保留具体任务、能力、问题及上游已知信息；替换项目名后仍可用于
  无关项目的模板句视为失败，由 Worker 在同一 Attempt 内重写，不得晋级为正式 Insight。
- `one_sentence` 不得在项目间机械复用“面向—通过—帮助”等固定骨架。Worker 应根据每个项目
  最具辨识度的能力、场景、任务、输入输出或问题自然组织句子；不能用模板轮换或同义词替换伪造
  多样性，也不能为了句式变化牺牲事实准确性。
- `one_sentence` 不把“面向”作为默认起句或用户框架；全部自由文本与数组项使用自然、可独立
  理解的项目特定语言，不得把 Taxonomy ID、snake_case 枚举、字段名或内部状态当作用户可读内容。
- 不在项目回填循环中自动执行 `Compile`、宏观分析、Web 构建、截图、部署或 Web Release。
- 确定性、重复性的领取、并发、补位、重试、状态和 Finalize 应进入程序；Main Session 负责监督、
  语义抽检和迭代程序/Prompt，不得长期消耗推理 Token 维持机械调度。
- 发现影响质量、速度或成本的控制面、Prompt、Schema、校验器或文档缺陷时，保留现场并做最小
  可验证修复；不得绕过证据、去重、校验、审计和恢复门禁。

## 完成条件

达到目标数量、当前待分析队列为空，或出现需要 Owner 权限/方向决定的阻塞时停止。只有本地来源
revision 已对齐本次执行时取得的上游最新 revision，“队列为空”才有效。最终报告：

- 成功晋级、跳过、Review、Repair、失败和剩余数量；
- 实际 Worker 数、模型、推理强度、服务档位和 Session 复用情况；
- 正式结果与运行记录路径；
- 最近数据库检查点和未完成事项。
