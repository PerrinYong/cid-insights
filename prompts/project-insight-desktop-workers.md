# CID Insights Desktop 独立 Worker 协调任务

工程根目录：`{{WORKSPACE_ROOT}}`

本轮前缀为 `{{RUN_ID_PREFIX}}`，程序已顺序创建 {{WORKER_COUNT}} 个互不重复的单项目 Run。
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
   请完整执行分配给你的 <请求文件>。先读取 AGENTS.md 和请求引用的 Prompt、Job、Schema；
   只处理该 Run，只写 Job 指定的 output。Attempt 必须由程序开始和结束，尽力检索后仍未知的
   信息保留 unknown 或不写入，不因此自动请求复核。完成 validate-bundle 后报告实际模型配置、
   Project ID、Run ID、结果和输出路径。应在任务契约内自主作出研究判断；确实无法决定时，向
   主协调 Session 报告证据、可选方案和风险，不直接等待人类。不要执行任何共享状态、数据库、
   部署或 Git 操作。
   ```

4. 记录 Desktop 创建或 follow-up 接口确认的实际模型、推理强度和服务档位。若宿主限制并发，保留
   独立 Session 并排队；不要把多个项目合并到一个 Session，也不要伪报并发数。
5. 等全部 Worker 进入终态后，由当前协调 Session 按分配表顺序逐个执行 `Finalize`。Worker
   不得执行 Finalize。
6. 任一 Run 出现 Review、Repair、失败、模型不合规或活动 Attempt 时，停止新一轮并执行
   `Inspect`。主协调 Session 应在既有权限内自主解决低风险、可逆问题，并留下
   `review-resolution.json` 或运行记录；只有不可逆、越权、敏感或产品方向决策才请求 Owner。
7. 全部晋级后执行 `Status`。达到数据库检查点条件时，只执行 `SubmitCurrent`、
   `DatabaseStatus` 和 `Progress`。不要为项目回填自动执行 `Compile`、重建 Web、渲染 README、
   生成截图或切换 Web Release；这些动作只在周/月统计、宏观分析或显式发布边界执行。
8. 执行中若发现控制面、校验器、文档或 Prompt 缺陷，主协调 Session 先保留现场，再进行最小
   迭代、运行相关测试，并按 Owner 当前授权提交工程；修复不得改变分析事实或绕过质量门禁。

严禁 Worker 操作其他 Run、正式数据目录、MySQL、发布、部署、Taxonomy 或 Git。
