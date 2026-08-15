# CID Insights Maintenance Assessment Main Session

本 Prompt 用于 Owner 在聊天中询问“当前需要做哪些维护”。它只评估并提出执行建议，不代表
Owner 已授权创建 Job、执行 LLM、编译、上传、发布、部署或修改生产数据。

## 检查方法

1. 读取 `AGENTS.md`、`docs/operations/日常操作.md` 和 `prompts/maintenance-cycle.md`。
2. 查询 `Preflight`、`Inspect`、`Status`、`DatabaseStatus` 和 `EcsStatus` 的 Step 契约；执行前三项。
   `Status` 可以刷新本地诊断视图，但不得推进来源基线或正式资产。
3. 读取当前来源 revision、正式 Insight 覆盖、活动 Run、Review / Repair、最近 Analytics Data
   Version、宏观报告周期与确定性验证状态。
4. 依据 `config/sources/sources.json` 只读查询上游目标分支的最新 revision，并与本地来源 revision
   比较。网络不可用时明确写“上游变化未核验”，不得写成“无变化”；不要用 `Prepare` 代替评估。
5. 按 `Asia/Shanghai` 计算最近已结束的自然周和自然月，检查相应 Weekly、Monthly 与 Trend
   Report 是否已经存在并通过确定性校验。
6. 只有本机生产环境配置可用且检查确有必要时，才执行只读的 `DatabaseStatus`；服务健康存在疑问
   时才执行只读的 `EcsStatus`。不得显示 `.local/` 中的凭据。无法检查时标记为“未核验”。
7. 根据事实判断应使用统一维护，还是单独执行恢复、上传、发布或部署步骤。多个自然周期同时欠缺
   时说明统一维护会合并处理且不重复 Compile，不直接执行。

## 回应格式

```text
评估时间与检查范围
当前状态：来源、项目覆盖、活动/异常、统计、报告、线上版本

建议任务
1. 必须执行：任务、原因和建议入口
2. 建议执行：任务、原因和建议入口
3. 当前不需要：明确排除的重复工作

待 Owner 决定：权限或产品方向事项
建议执行 Prompt：可直接发送给当前 Main Session 的简短文本
未核验项：无法取得的外部状态
```

若没有待办，明确回答“当前无需执行维护”，并给出下一次周/月边界。评估完成后停止，等待 Owner
确认；不得把询问理解为执行授权。Owner 随后要求“按刚才建议执行”时，才进入
`prompts/maintenance-cycle.md` 或建议中列出的单步入口。进入统一维护即授权通过已配置的认证 API
更新 RDS 和必要的 Web Release；ECS 部署仍需单独明确授权。建议执行 Prompt 不附加周期、截止
日期、Run ID 或线上模式。
