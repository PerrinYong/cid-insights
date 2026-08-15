# Project Insight 内容质量刷新 Session 交接

> **历史运行交接（已完成）**：本文冻结 2026-08-12 当时的恢复现场，只用于审计，不再是启动指令。
> 当前 2,788/2,788 全量刷新已完成；不得按本文恢复、Resume 或重建其中任何旧 Campaign。
> 当前状态以[项目 Insight 内容刷新进度](项目%20Insight%20内容刷新进度.md)和
> [当前状态与差距](../planning/current-state.md)为准。

> 更新时间：2026-08-12 03:21（Asia/Shanghai）
> 工作区：`E:\1-Projects\chinese-independent-developer-insights`
> 分支：`codex/docs-positioning-architecture`
> HEAD：`07e8fffdfaa685a72744ed7a429ef2c3f07c01b8`
> 当前边界：旧全量 Campaign 已安全停止并取代；Worker 资源优化已实现，完整 Verify 与新 Pilot 待完成。

## 1. 下一 Session 的主任务

先完成 Worker 资源优化的新执行契约验证，再以 15 槽新 Pilot 验证内容质量和实际进程树；Pilot 通过
后从持久进度继续全量刷新。不得直接恢复旧 Campaign，也不得跳过完整 Verify 或新 Pilot。

最终目标不变：全部 Project Insight 具有真实、具体、证据边界清楚的业务与技术双视角内容；全量
完成、异常清零、每 300 项语义抽样通过后，只 Compile 一次并生成 Goal Prompt 要求的 Macro/Trend。

## 2. 当前权威进度与进程状态

- 全局刷新范围：2,788 项。
- 全局已完成：899 项；剩余：1,889 项。
- 持久进度：`data/owner/task-progress.json`；程序启动必须据此与 current 权威资产对账。
- 旧全量 Campaign：`content-quality-refresh-all-20260812-014326`。
- 旧 Campaign：278 项晋级，随后因本机卡顿执行 `InsightRefreshStop`；监督器已 `stopped`、0 活动。
- 执行契约变化后已执行 `InsightRefreshSupersede`：保留 278 个完成 Run，释放 11 个未完成预约；不删除
  Run 或产物。
- 当前没有内容刷新 Supervisor、Codex Worker 或旧 Campaign 子进程。
- 被中断的 Verify 曾残留 PID 35504 的 `uv → python → python` 树，已核验身份并终止；剩余 Verify
  进程为 0。
- 进度投影：`docs/operations/项目 Insight 内容刷新进度.md`，当前显示旧 Campaign stopped、全局
  899/2788、活动 0。

## 3. 卡顿诊断与已实现优化

诊断确认不存在旧 Worker、未登记 Worker、Owner PID 不匹配或失效 Campaign 泄漏。20 个合法 Worker
当时派生约 83 个正常子进程，整棵 Campaign 树约占 6.17 GB：每个 `codex exec` 默认加载
code-mode host、Plugins/MCP、Apps 等 Project Worker 不需要的宿主；Finalize 还为每个项目嵌套
`uv run python`，产生额外进程和共享 uv 缓存竞争。

当前工作树已实现：

1. 程序管理的单项目 Worker 使用 `--ignore-user-config`，禁用 Apps、Plugins/MCP、remote plugin、
   code-mode/code-mode host、多 Agent、Goals、Hooks、浏览器/Computer Use、多媒体、技能搜索、工作区
   依赖等非必要功能。
2. 保留内置文件/Shell、`workspace-write` 单 Run 隔离和 `web_search="live"`；模型、推理强度、Standard
   档、Prompt、Evidence、Schema、Taxonomy 与质量门禁不变。
3. 控制面的 Pipeline 子命令直接使用监督器当前 `sys.executable -m cid_insights`，不再嵌套
   `uv run`；Worker 通过 `CID_INSIGHTS_PYTHON` 使用同一解释器运行 `validate-bundle`。
4. `codex-process.json` 记录 `worker_surface=project_research_minimal` 和禁用功能清单；Windows Job
   Object 继续负责 Worker 结束或 Supervisor 退出时整树回收，控制面启动仍核验并回收可确认孤儿。

涉及文件：

- `scripts/cid_insights.py`
- `pipeline/tests/test_control_plane.py`
- `prompts/project-insight-content-refresh-worker.md`（v1.11）
- `prompts/project-insight-content-refresh-goal.md`
- `AGENTS.md`
- `docs/engineering/architecture.md`
- `docs/planning/project-insight-content-refresh.md`
- `docs/operations/日常操作.md`

工作树中还包含本任务此前的持久进度、恢复、抽样和 prior 语义锚点相关改动；全部属于当前任务，
不得丢弃或覆盖。未经 Owner 授权不执行 Git 操作。

## 4. 验证状态

已通过：

- `uv run ruff check scripts/cid_insights.py pipeline/tests/test_control_plane.py`
- `uv run pytest pipeline/tests/test_control_plane.py -q`：51 passed。
- Ruff format 已应用；`uv run ruff format --check scripts/cid_insights.py pipeline/tests/test_control_plane.py`
  显示 2 files already formatted。
- 第一次完整 Verify 的语义回归 8/8 与前置检查通过，仅因两处 Ruff format 检查失败而终止；两处已修复。

未完成：

- 第二次完整 `Verify` 在运行约 15 秒后因 Session 交接被中断；其进程树已清理。不能将它记为通过，
  下一 Session 必须从头重跑完整 Verify。
- 新精简执行面的真实 40 项 Pilot 尚未启动，进程数、内存和语义质量尚未以实际 Campaign 证明。

## 5. 下一 Session 的严格执行顺序

1. 完整读取 `AGENTS.md`、产品/架构/规划/进度文档及两个内容刷新 Prompt，执行 `git status --short`。
2. 查询 `Steps -Step Verify`，从头运行 `Verify`；任何失败先修复并重跑，禁止带失败状态启动 Pilot。
3. Verify 通过后查询 `Steps -Step InsightRefresh`，以新 ID 启动 40 项 Pilot，初始并发 15：

   ```powershell
   $pilot = 'content-quality-refresh-pilot-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
   .\scripts\cid-insights.ps1 -Phase InsightRefresh -RunId $pilot -WorkerCount 15 -Limit 40
   ```

4. Pilot 启动后早期核验进程树：登记 Worker 与 `codex.exe` 一一对应；不应再为每槽长期创建
   code-mode-host 或插件 Node；无未登记/旧 Campaign 进程。记录总进程数与工作集。若仍明显卡顿，
   优雅停止并以 10 槽新 Pilot 继续，不强杀正在写入的 Worker。
5. Pilot 40 项全部晋级后，读取程序冻结的 8 项样本，实际审阅上游、prior、新 Analysis、Evidence、
   Claims、Brief 和自检；确认内容真实性、具体性、prior 保留、自然中文、证据边界及跨项目句式分布。
6. Pilot 通过后执行 `InsightRefreshAudit -Outcome success`，再以新全量 ID、15 槽启动；若机器仍卡，
   使用 10 槽。程序会从全局 899 项进度继续，不会从零重做。
7. 每 300 项冻结样本时与 Worker 推进并行抽读；只有系统性问题才停止并迭代。

## 6. 当前生产契约与禁止事项

- Project Prompt：`project-research-2.18`
- 内容策略：`content-quality-refresh-1.4`
- Worker Prompt：1.11
- Project Analysis：2.2；Analysis Job：1.7
- 模型：`gpt-5.6-terra`、`medium`、Standard，禁止 Fast
- 执行面：`codex_cli`
- 并发：新 Pilot 先使用 15；资源仍紧张时使用 10

不要恢复或热修改旧 Campaign `content-quality-refresh-all-20260812-014326`。正常运行时不 Compile、
不构建 Web、不截图、不上传、不发布、不部署、不写生产 RDS，也不执行 Git 操作。
