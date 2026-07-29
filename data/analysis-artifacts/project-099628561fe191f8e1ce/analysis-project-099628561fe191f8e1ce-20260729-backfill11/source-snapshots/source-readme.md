# trans 官方 README 研究摘录

Terminal AI translation tool powered by OpenAI-compatible APIs.

Pipe-friendly, zero-friction translation at your fingertips.

官方 README 展示：

- 可通过命令参数或 stdin 管道输入文本；
- 可选择目标语言、模型、对照输出、流式或批量输出；
- 默认在交互终端流式输出，在管道中批量输出；
- 配置优先级为 CLI 参数、环境变量、配置文件、默认值；
- 可通过 `base_url` 和 `model` 使用 OpenAI、DeepSeek、Groq、OpenRouter 等兼容服务；
- 通过 Homebrew、`go install` 或源码安装；
- Go 项目，MIT License。

Design Principles:

Pipe-first: stdout is clean text, errors go to stderr

Auto streaming: streams to terminal, batches for pipes.
