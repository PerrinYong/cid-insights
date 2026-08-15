# CID Insights Desktop 独立 Worker 协调任务

工程根目录：`{{WORKSPACE_ROOT}}`

Campaign 为 `{{RUN_ID_PREFIX}}`，总预算 {{TOTAL_PROJECT_COUNT}} 个项目；程序已创建
{{WORKER_COUNT}} 个互不重复的初始单项目 Run。
Campaign 类型为 `{{CAMPAIGN_TYPE}}`。每个 Worker 还必须完整读取 `{{WORKER_PROMPT}}`；当类型为
`content_quality_refresh` 时，该文件是逐项目语义质量契约，不能用普通回填规则替代。
队列只包含程序判定当前需要正式 Insight 的项目。Worker 必须遵循 Job 的 `analysis_mode`；Job
提供 prior analysis 时，将其作为只读研究上下文，只为证据缺口、冲突或关键状态补充研究，并
输出符合当前完整契约的结果。
使用 ChatGPT/Codex Desktop 自带的独立子 Session 执行；不要用 CLI 子进程代替。
优先复用已登记的稳定 Worker Session，避免每轮创建新 Session。

## 分配表

| Worker | Project | Run | 请求文件 | Session 动作 | Thread ID |
| --- | --- | --- | --- | --- | --- |
{{WORKER_ASSIGNMENTS}}

## 协调步骤

1. 读取 `AGENTS.md`，并确认 `Inspect` 未报告既有 Review、Repair 或活动 Attempt。
2. 对 `Session 动作=reuse` 的 Worker，使用 Desktop follow-up 接口向已登记 Thread 发送本轮
   请求；不要创建新 Session。仅为 `create_and_register` 或已确认不可恢复的失效 Thread 创建
   同项目、同工作目录的新 Session，并执行 `DesktopWorkerPool -WorkerSession
   <worker-id>=<thread-id>` 更新登记。显式选择 `gpt-5.6-terra`、`medium`、Standard（关闭
   Fast），一个 Session 同时只接收一个 Run。
3. 向每个 Worker 发送：

   ```text
   请完整执行分配给你的 <请求文件>。先读取 AGENTS.md、`{{WORKER_PROMPT}}` 和请求引用的
   Prompt、Job、Schema；
   只处理该 Run，只写 Job 指定的 output。Attempt 必须由程序开始和结束，尽力检索后仍未知的
   信息保留 unknown 或不写入，不因此自动请求复核。完成 validate-bundle 后报告实际模型配置、
   Project ID、Run ID、结果和输出路径。应在任务契约内自主作出研究判断；确实无法决定时，向
   主协调 Session 报告证据、可选方案和风险，不直接等待人类。不要执行任何共享状态、数据库、
   部署或 Git 操作。项目简介、摘要和分析结论必须保留具体任务、产品能力、问题及上游已知
   信息；不得用可套用于无关项目的通用话术填充，也不得在不同项目间机械复用“面向—通过—
   帮助”等固定句法。完成程序校验前先执行专业 Prompt 规定的信息密度、具体性和句式自然度
   语义自检；程序校验本身只确认格式与关系。
   ```

4. 记录 Desktop follow-up 确认的实际模型、推理强度和服务档位。持续监听 Worker 完成事件；
   任一 Worker 完成后立即处理该 Worker，不等待其他 Worker，不建立整批屏障。
5. 对刚完成的 Worker 立即运行一个完成事件步骤：

   ```powershell
   .\scripts\cid-insights.ps1 -Phase DesktopWorkerAdvance `
     -RunId {{RUN_ID_PREFIX}} -WorkerId <刚完成的 worker-id>
   ```

   该步骤串行 Finalize 当前 Run，并在成功后原子领取下一项目。若返回新 assignment，立即向
   同一个 Worker Session 发送新 `request_path`；若预算耗尽则让该 Worker 空闲。出现 Review、
   Repair、活动 Attempt 或校验失败时不会补位。`DesktopWorkerNext` 仅用于当前 Run 已单独
   Finalize 后的恢复。Worker 不执行 Finalize，也不自行领取项目。控制面保证同一 Worker 只有
   一个活动 Run，活动 Run 和正式资产共同防止重复项目。
6. 单个 Run 出现 Review、Repair、失败、模型不合规或活动 Attempt 时，只暂停对应 Worker 并执行
   `Inspect`；其他 Worker 继续运行。主协调 Session 应在既有权限内自主解决低风险、可逆问题，并留下
   `review-resolution.json` 或运行记录；只有不可逆、越权、敏感或产品方向决策才请求 Owner。
7. Campaign 预算耗尽且所有 Worker 空闲后执行一次 `Status`。达到数据库检查点条件时，只执行 `SubmitCurrent`、
   `DatabaseStatus` 和 `Progress`。不要为项目回填自动执行 `Compile`、重建 Web、渲染 README、
   生成截图或切换 Web Release；这些动作只在周/月统计、宏观分析或显式发布边界执行。
8. 执行中若发现控制面、校验器、文档或 Prompt 缺陷，主协调 Session 先保留现场，再进行最小
   迭代、运行相关测试，并按 Owner 当前授权提交工程；修复不得改变分析事实或绕过质量门禁。

严禁 Worker 操作其他 Run、正式数据目录、MySQL、发布、部署、Taxonomy 或 Git。
