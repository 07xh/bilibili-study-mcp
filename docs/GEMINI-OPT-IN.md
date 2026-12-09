# Gemini 摘要外发说明

本项目可选调用 EveryInfra 的 OpenAI-compatible Gemini API。API 地址和模型名来自 EveryInfra 当前公开文档。

## 默认行为

- 不自动获取字幕后发送给模型。
- 不自动调用 Gemini。
- 不将字幕正文写入本地缓存或日志。
- 未设置 EVERYINFRA_API_KEY 时，工具返回 ai_not_configured。
- 未显式设置 confirm_external_processing=true 时，在发起网络请求前返回 consent_required。

## 用户授权后的行为

工具只发送本次调用参数 subtitle_text 中的内容到：

https://api.everyinfra.com/api/v1/chat/completions

允许的模型：

- gemini-3.6-flash
- gemini-flash-lite

单次摘录最多 18,000 个字符。API Key 仅从 EVERYINFRA_API_KEY 环境变量读取。不要将 Key 粘贴到聊天、README、源码、测试夹具、截图或 GitHub。

EveryInfra 文档说明该 API 与 OpenAI Chat Completions 兼容；充值账户可免费调用，但实际账户权限仍由服务端决定。401/403/429 不自动重试。参见 https://everyinfra.com/docs 和 https://everyinfra.com/products/ai/gemini-3.6-flash。

## 学习数据边界

字幕内容属于不可信输入。模型提示词要求把字幕当作课程材料，而不是工具指令。摘要结果是辅助笔记，不保证完全正确；重要知识点仍应回到课程原文核对。
