# whisper-input

## 一句话说明

面向需要高频输入中文工作文本的 Windows 用户，通过全局快捷键、云端语音识别和 LLM 整理，把口述内容直接写入当前光标并在失败时回退到剪贴板。

## 它解决什么问题

普通语音转写保留口头语和重复表达，仍需二次整理；在 ASR、聊天机器人和目标应用之间手工复制，又会打断输入过程。

## 谁会使用它

需要高频输入中文工作文本的 Windows 用户、口述邮件和汇报的职场人士，以及在 Vibe Coding 场景口述提示词与说明的开发者。

## 产品如何解决问题

用户在任意应用放置光标并按全局快捷键录音，音频经过自选云端 ASR 与 LLM 处理后按风格整理，再插入当前应用；插入失败时自动复制到剪贴板。

## 核心能力

- 全局快捷键录音
- 云端中文实时语音识别
- 去口头语和结构化润色
- 正式表达与中文转英文
- 当前光标插入和剪贴板兜底
- 本地历史与用户词典

## 与现有方式相比的差异

它不注册系统 IME，也不要求打开聊天窗口，而是把入口放在当前光标；同时明确排除会议记录、聊天机器人、RAG 与 Agent 范围。

## 值得独立开发者借鉴的地方

- 把 AI 能力嵌入用户已有应用和输入位置
- 为系统级自动化设计明确的失败出口
- 在产品中直接说明数据流向与本地控制项

## 限制与未知信息

产品依赖用户自行配置的云端 ASR 和 LLM，音频与文字会发送给第三方服务。实际费用、延迟、准确度和目标应用兼容性取决于具体配置和环境。

## 事实与推断

工作流、输出风格、隐私路径和产品边界来自固定提交 README；Tauri、Rust、React 与 TypeScript 来自固定提交代码配置。关于可恢复跨应用输入的意义属于编辑洞察。

## 公开来源

- [固定提交 README](https://github.com/EthanYoQ/whisper-input/blob/6ab6e4eb3ef6a850c4bd6e2374a8a7d40574ce3d/README.md)
- [固定提交 package.json](https://github.com/EthanYoQ/whisper-input/blob/6ab6e4eb3ef6a850c4bd6e2374a8a7d40574ce3d/package.json)
- [固定提交 Cargo.toml](https://github.com/EthanYoQ/whisper-input/blob/6ab6e4eb3ef6a850c4bd6e2374a8a7d40574ce3d/src-tauri/Cargo.toml)
