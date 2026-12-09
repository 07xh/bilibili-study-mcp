# 旧版 B站学习助手工具兼容性审计（v0.6.0）

审计依据：旧版 bilibili-learning-mcp 的 MCP server.py、client.py、protobuf.py 和原始集成任务；当前对照 07xh/bilibili-study-mcp v0.6.0 的 server.py、service.py、danmaku.py。相同工具名不自动代表完整响应兼容。

## 结论

**v0.6.0 已恢复旧版 3 项缺失的只读工具，当前共 14 项 MCP 工具。** 旧版 10 项工具中，9 项已有同名工具；search_videos 仍暂缓。关键帧、弹幕、评论参数语义基本对齐，但部分返回字段经过资源限制和隐私保护收敛，因此仍不是旧 Site 的无缝替换。

## 旧版 10 项工具逐项核对

| 旧版工具 | 旧版主要参数 | v0.6.0 状态 | 兼容性说明 |
|---|---|---|---|
| get_video_info | video | 同名，部分兼容 | 当前返回 bvid/aid/cid/page/title/duration/page_count；旧版另有 description、cover、uploader、statistics、url。 |
| get_video_pages | video | 同名，部分兼容 | 当前增加 offset/limit 分页，字段为 title/duration；旧版提供 part/duration_seconds/first_frame，并包含 video 摘要。 |
| get_video_subtitle_tracks | video, page? | 同名，部分兼容 | 当前增加协议完整性和错误字段；顶层 video 对象不同于旧版 page 对象。 |
| get_video_transcript | video, page?, language?, max_segments=1500 | 同名，部分兼容 | 当前默认 max_segments=100，增加 offset 与时间范围参数，并返回 track/protocol 诊断；旧版默认 1500、上限 5000。 |
| search_transcript | video, query, page?, language?, max_results=30 | 同名，部分兼容 | 当前默认 max_results=20，增加 context，结果增加 track/protocol 诊断与时间定位字段。 |
| get_video_storyboard | video, page? | 已恢复，部分兼容 | 使用选中分P cid，显式请求 index=1；按 img_x_len/img_y_len 和 img_x_size/img_y_size 解析图集列行数及单帧尺寸；返回字段比旧版更严格。 |
| get_video_danmaku | video, page?, segment_index=1, max_items=500 | 已恢复，部分兼容 | 参数默认值与旧版一致；单次仅请求一个分段，保留 progress_ms，最多返回 2000 条，忽略发送者哈希并提供未知字段诊断。 |
| get_video_comments | video, video_page?, page_size=20, cursor_next=0 | 已恢复，部分兼容 | 每页最多 20 条，返回规范化 cursor 和 cursor_next；允许数字游标增减，仅相同游标视为停滞。旧版 /x/v2/reply/main 已被公开接口资料标记为弃用；本项目不自动切换到 WBI 签名端点，真实可用性待验收。 |
| export_video_notes | video, page?, language? | 同名，部分兼容 | 当前增加 offset/max_segments，返回包含 markdown 和元数据的对象；旧版直接返回 Markdown 文本。 |
| search_videos | keyword, limit=10 | 暂缓 | 旧版依赖可选 yt-dlp 搜索适配器；当前项目未引入该依赖，也未核实可长期使用的公开搜索接口，不返回伪造结果。 |

## 当前新增工具（旧版没有）

- export_video_subtitles：按页导出 SRT / WebVTT。
- import_timestamped_subtitles：导入 SRT / WebVTT。
- import_native_subtitle_json：导入用户提供的 B站原生字幕 JSON。
- get_subtitle_cache_status：查看进程内缓存计数。
- summarize_subtitle_excerpt_with_gemini：仅对用户明确传入的字幕摘录进行外部摘要；每次调用需显式确认外发。

## 兼容策略

1. 保持旧版私有 Site 不变，不直接替换，不在旧 Site 上自动部署。
2. 关键帧、弹幕、评论均为只读工具；没有评论发布、点赞、删除或批量弹幕抓取能力。
3. 对同名工具的响应差异采用显式文档说明；如需完全兼容旧客户端，应新增 legacy response adapter，不静默改变现有参数默认值和输出结构。
4. search_videos 继续暂缓，直到找到并验证符合项目约束的公开搜索方式。
5. 旧版评论端点已弃用；不在访问拒绝后自动切换接口、签名方式或身份。
6. 所有真实 B站验收均低频只读；遇到 401/403/412/429 或业务拒绝即停止，不重试规避。
7. 当前关键帧、弹幕和评论仍需用户运行匿名 smoke 命令完成真实线上验收；离线 fixture 不等于真实接口验收。

## 验收状态

- 旧版 10 项工具的名称、主要参数和行为已逐项核对。
- 旧版关键帧、弹幕、评论 3 项已在独立仓库恢复。
- 旧版视频搜索 1 项仍暂缓。
- 9 项旧版工具已有同名工具；同名工具尚未达到响应结构完全兼容。
- 当前 MCP 工具总数为 14 项。
- 旧 Site 未被修改、部署或替换。
- 真实 B站关键帧、弹幕、评论端到端验收仍待用户在本机执行。
