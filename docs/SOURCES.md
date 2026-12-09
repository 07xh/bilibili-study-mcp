# 公开参考项目

本仓库为独立实现，未整段复制第三方项目源码。以下为设计审查参考；许可证声明属于各自上游，若以后复制或修改其代码须遵守原许可证和相应通知义务。

- https://github.com/ccBilly-aipm/bilibili-ai-subtitle （MIT）：`src/bilibili_ai_subtitle/extractor.py`、`protobuf.py`；字幕元数据的字段形状与协议参考。
- https://github.com/XZXZZX-Ai/bilibili-mcp （Apache-2.0）：`src/bilibili/video-api.ts`、`subtitle.ts`、`subtitle-integrity.ts`；输入、域名限制、资源上限和字幕完整性诊断参考。
- https://github.com/W-reverse/bilibili-mcp （MIT）：`bilibili_video_info_mcp/server.py`、`bilibili_api.py`；分P处理及凭据隔离参考。
- https://github.com/lululu811/bilibili-subtitle-downloader ：许可证未核实，不直接复制。

非官方接口随时可能变化。对参考源码的阅读不等于平台许可或真实在线验证。
