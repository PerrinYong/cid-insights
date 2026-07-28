# Waggle

## 一句话说明

面向开发者和小型团队，通过运行级权限边界、工具代理、工作区保护与审计证据，治理自托管 AI Agent 的执行过程。

## 它解决什么问题

Agent 获得工具和工作区访问能力后，调用权限容易过宽，确认流程可能分散在应用代码中，最终业务写入与执行证据也难以统一追溯。Waggle 把这些约束组织为项目和运行级治理边界。

## 谁会使用它

需要自行部署 Agent 工作流、控制工具访问并保留审计证据的开发者和小型工程团队。

## 产品如何解决问题

使用方先配置项目与策略，再启动受治理的运行。工具调用通过 Tool Proxy，工作区访问由 Workspace Guard 约束；需要确认的动作进入产品控制的确认流程，最终业务写入也由产品边界提交。运行事件和证据被持续保存，供后续复核。

## 核心能力

- 项目和运行级权限边界；
- 工具代理与工作区访问保护；
- 产品控制的确认流程和最终业务写入；
- 持久化运行事件与审计证据；
- CLI、HTTP API 与 TypeScript SDK；
- SQLite 本地配置及 PostgreSQL 自托管配置。

## 与现有方式相比的差异

Waggle 的重点不是只记录 Agent 做过什么，而是在工具调用和业务写入发生之前执行治理策略。接入方需要围绕它提供的运行模型组织 Agent 执行，因此会增加部署与策略配置工作。

## 值得独立开发者借鉴的地方

1. 把权限生命周期缩小到一次运行，降低长期凭据或全局信任的影响范围。
2. 让确认、工具策略和最终写入成为产品能力，而不是散落在 Prompt 或集成代码中。
3. 使用同一事件与证据模型连接运行状态、审计和故障排查。

## 限制与未知信息

- 未找到可确认的开源许可证；
- 未披露生产环境规模或性能基准；
- 未列出所有已验证的模型与 Agent 框架组合；
- 未找到明确的商业定价信息。

## 事实与推断

已验证事实包括治理边界、Tool Proxy、Workspace Guard、确认流程、运行事件与证据、CLI、HTTP API、TypeScript SDK，以及 TypeScript、Node.js、SQLite、PostgreSQL 和 Docker Compose 技术配置。关于“减少事后审计控制空档”的表述属于基于这些机制形成的编辑洞察。

## 公开来源

- [Waggle README（固定版本）](https://github.com/CrewBeeLab/Waggle/blob/db9e3d3aed66714d665fd1c5c40d66534bf44ed7/README.md)
- [Waggle package.json（固定版本）](https://github.com/CrewBeeLab/Waggle/blob/db9e3d3aed66714d665fd1c5c40d66534bf44ed7/package.json)
