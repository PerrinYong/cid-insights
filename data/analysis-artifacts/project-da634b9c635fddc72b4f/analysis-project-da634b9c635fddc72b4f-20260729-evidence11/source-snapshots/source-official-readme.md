# TomlJump

在 TOML 配置、项目文件与定义它们的源码之间快速跳转。

TomlJump 是面向 TOML 配置项目的开源导航扩展。它在 TOML table、key 与匹配的源码声明之间建立专注的双向链接，也支持从 TOML value 直接跳转到项目文件和 Python entry point。

TomlJump 优先保证可信度，而不是盲目扩大匹配范围。当关系存在语法错误、歧义或不受支持时，它会保持安静，不改变编辑器原有的导航行为。

## 支持哪些跳转

- **项目文件：** `./schemas/user.json` 会打开相对于当前 TOML 文件的目标文件。
- **配置代码：** `server` 和 `port` 会跳转到匹配的源码容器和字段；受支持的源码声明也可以反向跳回对应的 TOML table 或 key。
- **Python entry point：** 在 `pyproject.toml` 中，`tomljump.cli` 会解析到 Python module，`main` 则独立解析到顶层 `def` 或 `async def` callable。

存在多个可信目标时，TomlJump 会使用编辑器原生的目标选择器，而不是自行猜测。

## 支持的语言与 TOML 形式

配置匹配支持：

- Go
- Python
- Java
- TypeScript
- JavaScript

TomlJump 支持标准 table、array of tables、嵌套 table path、quoted key 与 dotted key。Owner-aware matching 会把同名字段限定在正确的配置容器中。

## TomlJump 不做什么

TomlJump 不提供 TOML 语法高亮、格式化、schema 校验、诊断、补全、Find Usages 或重命名。请搭配你常用的 TOML 语言工具使用。

## 隐私

TomlJump 不包含遥测，也不会通过网络发送项目文件或导航数据。仅在编辑器请求解析定义时，于本地完成匹配。

| 路径 | 用途 |
| --- | --- |
| `core/tomljump-core` | 与编辑器无关的 Kotlin 分类与匹配逻辑 |
| `plugins/jetbrains` | IntelliJ Platform 集成 |
| `plugins/vscode` | 面向 VS Code 兼容编辑器的 TypeScript 扩展 |
| `fixtures` | 测试使用的跨语言样例 |

## 许可证

TomlJump 使用 [MIT License](LICENSE) 发布。
