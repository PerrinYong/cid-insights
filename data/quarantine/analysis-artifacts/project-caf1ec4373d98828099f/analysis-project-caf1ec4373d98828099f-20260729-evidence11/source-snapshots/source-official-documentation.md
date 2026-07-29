# Onrix AI API

一个与 OpenAI 兼容的 AI 网关。把任意 OpenAI SDK 的 Base URL 指向下面的地址，用你的 Onrix AI 密钥认证即可调用。

Base URL: `https://api.getarriveready.com/v1`

## 接口

Onrix AI 暴露标准的 OpenAI 风格接口：对话补全 `/chat/completions`、图像生成 `/images/generations`、图像编辑 `/images/edits`。请求与响应体与 OpenAI 官方一致，因此你可以直接复用官方 openai SDK，只改 `base_url` 和 `api_key`。

## 认证

在控制台创建 API 密钥，通过 Authorization 请求头以 Bearer 方式传入。密钥即用即计费，请妥善保管；泄露后请在控制台立即删除并重建。

## 模型与调用

文档列出对话模型和图像模型。对话接口支持 SSE 流式输出。图像生成接受文本提示词；图像编辑使用 multipart/form-data 上传原图和可选蒙版。

## 错误与限流

接口返回标准 HTTP 状态码和 OpenAI 风格错误体。文档列出 401 无效密钥、402 额度不足、429 速率限制和 400 参数错误。额度、用量与账单在控制台查看与管理。
