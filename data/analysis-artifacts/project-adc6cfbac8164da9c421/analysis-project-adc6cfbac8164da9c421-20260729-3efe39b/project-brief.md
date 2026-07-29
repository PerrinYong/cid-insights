# CrewBee

## 一句话说明

面向使用 OpenCode 完成复杂工程任务的开发者，通过可版本化 Agent Team 资产、职责边界与独立审查，提高多 Agent 工作流的复用和完成可信度。

## 它解决什么问题

随着 Agent 配置增多，提示词、角色、规则和审查清单容易散落在不同项目与宿主配置中，难以版本化、复用和改进；复杂任务也容易依赖单个 Agent 自行宣布完成。

## 谁会使用它

使用 OpenCode 开发软件，并希望固化复杂工程协作方式的开发者与小团队。

## 产品如何解决问题

CrewBee 把团队任务、Leader、成员、规则、工作流、工具策略、审查和完成门槛保存成 Team 资产，再投射进 OpenCode。内置 Coding Team 将探索、实现、独立审查和验证分开。

## 核心能力

- 文件化 Agent Team 定义；
- OpenCode 宿主投射；
- 职责和委派边界；
- 独立审查和完成门槛；
- 安装、更新和 doctor 检查。

## 与现有方式相比的差异

它不是提示词包或平铺 Agent 列表；一等对象是一整套可维护的团队工作方式。简单任务可以保持单路径，复杂任务才引入支持和审查角色。

## 值得独立开发者借鉴的地方

1. 把可复用流程设计成版本化资产；
2. 明确当前成熟能力与路线图能力；
3. 用任务复杂度而不是展示效果决定是否启用多 Agent。

## 限制与未知信息

当前正式宿主主要是 OpenCode。公开资料没有提供相较单 Agent 工作流的量化交付效果、生产使用规模或平均模型成本。

## 事实与推断

产品范围、工作流和技术事实来自固定 commit 的 README 与 package.json；关于“避免简单任务额外成本”是依据其任务分流原则形成的编辑判断。

## 公开来源

- https://github.com/CrewBeeLab/CrewBee
- https://github.com/CrewBeeLab/CrewBee/blob/3efe39b9e28ebb4da22f368366c0bc55d328dc82/README.md
- https://github.com/CrewBeeLab/CrewBee/blob/3efe39b9e28ebb4da22f368366c0bc55d328dc82/package.json
