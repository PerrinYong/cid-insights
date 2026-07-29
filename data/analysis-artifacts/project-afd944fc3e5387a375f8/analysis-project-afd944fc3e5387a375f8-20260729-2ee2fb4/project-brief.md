# PilotDeck

## 一句话说明

面向个人开发者和内部团队，通过项目、运行、事件、审计时间线与 token 成本统计，集中查看和维护 AI Agent 协作过程。

## 它解决什么问题

Agent 的执行过程、项目状态和模型使用成本常分散在终端日志、聊天和人工笔记中，难以回答谁做了什么、项目为何变化以及成本花在哪里。

## 谁会使用它

运行 AI Agent 工作流、需要轻量项目推进和审计记录的个人开发者与小团队。

## 产品如何解决问题

PilotDeck 用 projects、runs、events 和 actions 组织数据。Agent 或集成方上报运行、动作和 usage，控制台将状态、追加式时间线及 token/cost 统计集中呈现。

## 核心能力

- 项目和运行状态管理；
- 追加式审计时间线；
- token 与成本聚合；
- 幂等语义化 Agent Action；
- SQLite 备份与恢复。

## 与现有方式相比的差异

它把项目推进与 AgentOps 结合在一个轻量自托管控制台中，而不是只做通用任务看板或只保存模型调用日志。

## 值得独立开发者借鉴的地方

1. 让状态变更自动产生审计事件；
2. 用乐观并发避免后台 Agent 静默覆盖较新状态；
3. 以 SQLite 单文件部署匹配个人和内部团队规模。

## 限制与未知信息

公开资料没有确认许可证、商业模式、支持的 Agent 平台范围或生产规模。系统也依赖调用方主动上报运行和 usage 数据。

## 事实与推断

功能、并发语义和技术栈来自固定 commit 的官方 README；关于减少状态与审计漂移的表述属于编辑判断。

## 公开来源

- https://github.com/PilotDeckAgentLabs/PilotDeck
- https://github.com/PilotDeckAgentLabs/PilotDeck/blob/2ee2fb4ce76525df7943ca4bfe06081b11f2a651/README.md
