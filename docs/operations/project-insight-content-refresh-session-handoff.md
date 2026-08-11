# Project Insight 内容质量刷新 Session 交接

> 更新时间：2026-08-11（Asia/Shanghai）
> 工作区：`E:\1-Projects\chinese-independent-developer-insights`
> 分支：`codex/docs-positioning-architecture`
> 已推送 HEAD：`e11bcdaa498f708e1a7ccda9b2e90c620e9f7d37`
> 安全停止边界：数据生命周期重构与本地瘦身已经完成；当前 40 项 Pilot 已完成、语义审计仍为
> `pending`；全量 Campaign 未启动。

## 1. 新 Session 的唯一目标

新 Main Session 只推进 Project Insight 内容质量刷新：

1. Main Agent 亲自完成当前 40 项 Pilot 的逐项和跨项目语义审计；
2. 审计通过后运行完整 `Verify`；
3. 只有审计与 Verify 都通过，才启动并监督全量 Campaign；
4. 全量完成后按既有 Prompt 处理最终检查、一次 Compile 和必要 Macro/Trend 刷新。

数据清理、存储架构改造、旧文件盘点和历史迁移均已由上一 Session 完成，不属于新 Session 的任务。
除非现行 Insight 流程出现直接阻塞，不要重新盘点磁盘、扩展清理范围或另起生命周期重构。

## 2. 当前 Pilot

精确运行定位符：

`content-quality-refresh-language-boundary-pilot-20260811-165341`

- Campaign：`data/owner/desktop-worker-campaigns/content-quality-refresh-language-boundary-pilot-20260811-165341.json`
- Supervisor：`data/owner/insight-refresh-supervisors/content-quality-refresh-language-boundary-pilot-20260811-165341.json`
- 专用进度：`docs/operations/项目 Insight 内容刷新进度.md`
- 结果：40/40 assigned，40/40 promoted，0 active，0 attention/review/failed；Supervisor `complete`
- 语义审计：`pending`
- 执行契约：Project Prompt `project-research-2.18`，内容策略 `content-quality-refresh-1.3`，Worker
  Prompt 1.6，`gpt-5.6-terra` / `medium` / Standard

这 40 个候选仍与 current Analysis 隔离，不会进入 Compile、Serving 或 Web。不要重跑、删除、手工
修补或提前放行这些结果。

## 3. Pilot 的来源

首个 Pilot `content-quality-refresh-pilot-v11-20260811-155642` 已在 Main Agent 语义审计中失败并留痕：

- `one_sentence` 的项目特异性和句法分布总体合格；
- 一个新 Bundle 含完整英文 Claim；
- 多个自由文本泄漏内部 `unknown`；
- 多个技术分类使用 snake_case 内部枚举；
- 根因是 Worker 未逐字段清理从 prior 保留的用户可读内容。

随后 Prompt 与内容策略加强了中文边界、具体 unknown 表达和内部枚举禁令，并生成当前第二个 Pilot。
新 Session 要验证的是这些修复在真实 40 项语料中是否成立，不能把格式 Finalize 当作内容通过。

## 4. 40 项语义审计要求

从 Campaign JSON 的 40 个 `assignments` 取得 `project_id`、`run_id` 和 Job 目录。Main Agent 必须亲自
阅读每项的：

- Job 中的 `source_record.description`；
- 稳定 prior Analysis 与候选新 Analysis；
- Evidence、Claims 和 unknown 边界；
- 全部业务、产品、商业和技术自由文本；
- `project-brief.md`；
- `content-quality-self-review.json`。

逐项确认：项目身份正确；至少保留上游已知定位与功能；用户任务、能力、输入输出、机制和结果具体；
不存在跨项目污染、虚假事实或不当确定性；prior 中仍受 Evidence 支持的信息未被删除或泛化；自由文本
没有 Taxonomy ID、snake_case、字段名、内部 `unknown` 或整句英文结论；Brief 与 Analysis 一致；中文
自然且能独立理解。

跨 40 项审计 `editorial.one_sentence` 的主要句法骨架和编辑角度。不能只看句首；必须识别
“面向—通过—帮助”“项目名 + 把/将能力 + 供/让用户”及同义变体是否形成批量模板。每句都应直接
呈现项目定位、真实能力或工作流，不能套用于无关项目。程序扫描只能辅助定位，不能代替语义判断。

## 5. 审计决策和后续步骤

审计失败时：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step InsightRefreshAudit
.\scripts\cid-insights.ps1 -Phase InsightRefreshAudit `
  -RunId content-quality-refresh-language-boundary-pilot-20260811-165341 `
  -Outcome failed -ProgressNote <具体系统性缺陷>
```

随后停止，不启动全量。更新当前 Prompt、程序或流程，完整 Verify 后以“用途 + 时间”新 ID 重做 40 项
Pilot；不要修补个别正式资产掩盖系统性缺陷。

审计通过时：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step InsightRefreshAudit
.\scripts\cid-insights.ps1 -Phase InsightRefreshAudit `
  -RunId content-quality-refresh-language-boundary-pilot-20260811-165341 `
  -Outcome success -ProgressNote <逐项与跨项目语义审计结论>
.\scripts\cid-insights.ps1 -Phase Verify
```

`InsightRefreshAudit -Outcome success` 会原子放行候选，并按 current-only 生命周期回收该 Pilot 已完成
Run 与被替换的 prior Bundle。若 Audit、语义回归或 Verify 失败，不得启动全量。

全部通过后先查询步骤契约，再启动：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step InsightRefresh
$campaign = 'content-quality-refresh-all-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
.\scripts\cid-insights.ps1 -Phase InsightRefresh -RunId $campaign -WorkerCount 20
```

Supervisor 在后台维护 20 槽并完成即补位。Main Agent 只监督专用进度、心跳、异常和每 200 项语义
样本，不逐项目调度，不在热循环中 Compile、构建 Web、上传、发布或部署。发现系统性问题时使用
`InsightRefreshStop`；冻结契约未变化才 `InsightRefreshResume`，契约变化则等待进程终止后
`InsightRefreshSupersede`，再用新 ID 建 Pilot。

## 6. 已完成的数据清理，不要重做

上一 Session 已实现并实际执行确定性 `DataCompact`：先验证 current 闭包和待审计 Pilot 保护集，
再迁移当前原始 Source 并删除旧副本。最终结果：

- 删除 4,533 个旧或重复对象，约 27.43 GB；
- 当前原始 Source 固定在 `data/current/source/`，含 manifest 与 4 个真实上游文件；
- 当前规范化 Source、2,788 个 current Analysis 与 40 个待审计候选均完整保留；
- `data/runs/` 只保留当前 Pilot 的 40 个已完成 Run，活动/异常为 0；
- Serving、Analytical 和浏览器投影各只保留 `data-b9873a1d2b0f31409f05`；
- Macro/Trend 只保留 3 个当前 validated 报告，`data/macro-runs/` 已清空；
- 压缩后 dry-run 为 0 个待删除对象；`Status` 为 2,788/2,788，`Inspect` 为 40 completed、0 active。

实现同时保证以后 Job 不再序列化整份 parsed catalog，Compile/报告晋级后回收旧派生目录，成功语义
审计后每项目只保留 current Bundle。控制面用法：

```powershell
.\scripts\cid-insights.ps1 -Phase Steps -Step DataCompact
.\scripts\cid-insights.ps1 -Phase DataCompact          # 只读预览
.\scripts\cid-insights.ps1 -Phase DataCompact -Apply   # 验证闭包后执行
```

新 Session 无需调用它；这里只记录已完成边界，防止重复设计。

## 7. 工作树、权限与验证

本次清理实现和交接文档仍是未提交工作树改动；必须保留，不得 reset、checkout 或覆盖。上一 Session 已
完成 86 项定向测试、真实 DataCompact dry-run/apply/归零复核、`Status` 和 `Inspect`。完整 `Verify`
最终通过：371 项 Python/API、17 项 Web 单测、50 项 Playwright 通过/14 项按线上条件跳过，Schema、
8/8 语义回归、格式、类型检查、产品预览与 Vite 构建均通过；只有既有 StarletteDeprecationWarning。
Verify 生成的缓存、构建和测试输出以及本次 current 重建安全备份已在验证后清除。

未经 Owner 新的明确授权，不 commit/push，不上传、发布、部署或写生产 RDS。新 Session 第一项动作
应直接开始第 4 节语义审计，而不是继续工程清理。
