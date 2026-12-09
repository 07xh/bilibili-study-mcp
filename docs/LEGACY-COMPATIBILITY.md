# 旧版 B站学习助手工具兼容性审计

审计依据：旧版 bilibili-learning-mcp 的 MCP server.py、client.py、protobuf.py 和原始集成任务；当前对照 07xh/bilibili-study-mcp v0.5.0 的 server.py、service.py、danmaku.py。相同工具名不自动代表完整响应兼容。

## 结论

**v0.5.0 已恢复旧版 3 项缺失的只读工具，当前共 13 项工具。** 旧版 10 项工具中，9 项已存在（其中 6 项原有工具、3 项新补齐），search_videos 继续暂缓。关键帧、弹幕、评论的参数语义基本对齐；部分返回字段为了资源限制和隐私保护做了收敛，因此仍不是旧 Site 的无缝替换。

## 旧版 10 项工具逐项核对

| 旧版工具 | 旧版主要参数 | v0.5.0 状态 | 兼容性说明 |
|---|---|---|---|
| get_video_info | video | 同名，部分兼容 | 当前主要返回 bvid/aid/cid/page/title/duration/page_count；旧版另有 description、cover、uploader、statistics、url。 |
| get_video_pages | video | 同名，部分兼容 | 当前增加 offset/limit 分页，字段为 title/duration；旧版提供 part/duration_seconds/first_frame，并包含 video 摘要。 |
| get_video_subtitle_tracks | video, page? | 同名，部分兼容 | 当前增加协议完整性和错误字段；顶层 video 对象不同于旧版 page 对象。 |
| get_video_transcript | video, page?, language?, max_segments=1500 | 同名，部分兼容 | 当前默认 max_segments=100，增加 offset 与时间范围参数，并返回 track/protocol 诊断；旧版默认 1500、上限 5000。 |
| search_transcript | video, query, page?, language?, max_results=30 | 同名，部分兼容 | 当前默认 max_results=20，增加 context，结果增加 track/protocol 诊断与时间定位字段。 |
| get_video_storyboard | video, page? | 已恢复，部分兼容 | 按选中分P的 cid 和 index=1 读取关键帧拼图、尺寸和时间索引；当前按真实字段映射列行数和单帧宽高，图片地址只接受 HTTPS 的 *.hdslb.com，video 元数据字段仍较旧版精简。 |
| get_video_danmaku | video, page?, segment_index=1, max_items=500 | 已恢复，部分兼容 | 参数默认值与旧版一致；单次仅请求一个分段，保留 progress_ms，最多返回 2000 条，忽略发送者哈希并提供未知字段诊断。 |
| get_video_comments | video, video_page?, page_size=20, cursor_next=0 | 已恢复，部分兼容 | 参数语义一致、每页最多 20 条；同时返回 cursor_next 和兼容用的规范化 cursor 对象，并对用户文本截断。仅公开只读。 |
| export_video_notes | video, page?, language? | 同名，部分兼容 | 当前增加 offset/max_segments，返回包含 markdown 和元数据的对象；旧版直接返回 Markdown 文本。 |
| search_videos | keyword, limit=10 | 暂缓 | 旧版依赖可选 yt-dlp 搜索适配器；当前项目未引入该依赖，也未核实可长期使用的公开搜索接口，不返回伪造结果。 |

## 当前新增工具（旧版没有）

- export_video_subtitles：按页导出 SRT / WebVTT。
- import_timestamped_subtitles：导入 SRT / WebVTT。
- import_native_subtitle_json：导入用户提供的 B站原生字幕 JSON。
- get_subtitle_cache_status：查看进程内缓存计数。

## 兼容策略

1. 保持旧版私有 Site 不变，不直接替换，不在旧 Site 上自动部署。
2. 新补齐的关键帧、弹幕、评论均为只读工具；没有评论发布、点赞、删除或批量弹幕抓取能力。
3. 对同名工具的响应差异采用显式文档说明；若后续要完全兼容旧客户端，应新增 legacy response adapter，不静默改变现有参数默认值或输出结构。
4. search_videos 继续暂缓，直到找到并验证符合项目约束的公开搜索方式。
5. 所有真实 B站验收均低频只读；遇到 401/403/412/429 或业务拒绝即停止，不重试规避。
6. 当前关键帧、弹幕和评论只完成离线模拟测试，不能宣称真实 B站接口已恢复。

## 验收状态

- 旧版 10 项工具的名称、主要参数和行为已逐项核对。
- 旧版关键帧、弹幕、评论 3 项已在独立仓库恢复。
- 旧版视频搜索 1 项仍暂缓。
- 9 项旧版工具已具备同名工具；同名工具尚未达到响应结构完全兼容。
- 当前 MCP 工具总数为 13 项。
- 旧 Site 未被修改、部署或替换。
