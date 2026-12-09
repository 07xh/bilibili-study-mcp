# 公开参考项目

本仓库为独立实现，未整段复制第三方项目源码。以下为设计审查参考；许可证声明属于各自上游，若以后复制或修改其代码须遵守原许可证和相应通知义务。

- https://github.com/ccBilly-aipm/bilibili-ai-subtitle （MIT）：`src/bilibili_ai_subtitle/extractor.py`、`protobuf.py`；字幕元数据的字段形状与协议参考。
- https://github.com/XZXZZX-Ai/bilibili-mcp （Apache-2.0）：`src/bilibili/video-api.ts`、`subtitle.ts`、`subtitle-integrity.ts`；输入、域名限制、资源上限和字幕完整性诊断参考。
- https://github.com/W-reverse/bilibili-mcp （MIT）：`bilibili_video_info_mcp/server.py`、`bilibili_api.py`；分P处理及凭据隔离参考。
- https://github.com/lululu811/bilibili-subtitle-downloader ：许可证未核实，不直接复制。

## v0.5.0 新增只读接口参考

- `GET https://api.bilibili.com/x/player/videoshot`：按视频 `bvid` 和选中分P `cid` 读取现有关键帧拼图元数据；请求 `index=1` 获取时间索引。`img_x_len/img_y_len` 为图集列/行数，`img_x_size/img_y_size` 为单帧宽/高。
- `GET https://api.bilibili.com/x/v2/dm/web/seg.so`：按 `oid=cid` 和 `segment_index` 读取单个 Protobuf 弹幕分段；只解析必要字段，忽略发送者哈希。
- `GET https://api.bilibili.com/x/v2/reply/main`：按 `oid=aid`、`type=1`、`ps`、`next` 读取公开视频评论分页。公开接口资料已将该旧端点标记为弃用；本项目不自动切换到 WBI 签名端点。
- EveryInfra Gemini API：`POST https://api.everyinfra.com/api/v1/chat/completions`；仅在用户显式授权外发时处理传入字幕摘录。
- 字段映射与行为同时对照用户此前保存的旧版只读 MCP 参考实现；当前仓库为独立实现，并新增离线测试，没有直接复制第三方实现。

非官方接口随时可能变化。对参考源码的阅读不等于平台许可或真实在线验证。
