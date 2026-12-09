# 旧版 B站学习助手工具兼容性审计

审计依据：旧版 bilibili-learning-mcp 的 MCP server.py / README 与原始集成任务文件；当前对照 07xh/bilibili-study-mcp v0.3.0 的 server.py、service.py。旧版工具清单与参数定义见原始项目文件，不能仅凭工具同名认定响应兼容。

## 结论

**当前 v0.3.0 不是旧版 Site 的原位替换，也不应直接替换现有 MCP Site。** 两边各有 10 项工具，但仅 6 个同名工具；4 项旧能力缺失，4 项新能力是额外工具。6 个同名工具也存在参数默认值或返回结构差异。

## 十项旧工具逐项核对

| 旧版工具 | 旧版主要参数 | v0.3.0 状态 | 兼容性说明 |
|---|---|---|---|
| get_video_info | video | 同名，部分兼容 | 当前主要返回 bvid/aid/cid/page/title/duration/page_count；旧版另有 description、cover、uploader、statistics、url。 |
| get_video_pages | video | 同名，部分兼容 | 当前增加 offset/limit 分页，字段为 title/duration；旧版提供 part/duration_seconds/first_frame，并包含 video 摘要。 |
| get_video_subtitle_tracks | video, page? | 同名，部分兼容 | 当前增加协议完整性和错误字段；顶层 video 对象不同于旧版 page 对象。 |
| get_video_transcript | video, page?, language?, max_segments=1500 | 同名，部分兼容 | 当前默认 max_segments=100，增加 offset 与时间范围参数，并返回 track/protocol 诊断；旧版默认 1500、上限 5000。 |
| search_transcript | video, query, page?, language?, max_results=30 | 同名，部分兼容 | 当前默认 max_results=20，增加 context，结果增加 track/protocol 诊断与时间定位字段。 |
| get_video_storyboard | video, page? | 未实现 | 旧版只读读取已有关键帧拼图及时间索引；适合后续按选中分P cid 补齐。 |
| get_video_danmaku | video, page?, segment_index=1, max_items=500 | 未实现 | 旧版每次读取单个 Protobuf 分段；必须先验证 cid 选择、响应上限、未知字段诊断和毫秒时间戳。 |
| get_video_comments | video, video_page?, page_size=20, cursor_next=0 | 未实现 | 旧版只读公开评论分页；必须限制每页最多 20 条，不能提供评论写操作。 |
| export_video_notes | video, page?, language? | 同名，部分兼容 | 当前增加 offset/max_segments，返回包含 markdown 和元数据的对象；旧版直接返回 Markdown 文本。 |
| search_videos | keyword, limit=10 | 暂缓 | 旧版依赖可选 yt-dlp 搜索适配器；当前项目没有引入该依赖，也没有核实可长期使用的公开搜索接口，不返回伪造结果。 |

## v0.3.0 新增工具（旧版没有）

- export_video_subtitles：按页导出 SRT / WebVTT。
- import_timestamped_subtitles：导入用户提供的 SRT / WebVTT。
- import_native_subtitle_json：导入用户提供的 B站原生字幕 JSON。
- get_subtitle_cache_status：查看进程内缓存计数。

## 兼容策略

1. 保持旧版私有 Site 不变，不直接替换，不在旧 Site 上自动部署。
2. 后续补齐 storyboard、danmaku、comments 时，采用新增工具，不覆盖现有字幕工具。
3. 如需完全兼容旧客户端，新增显式 legacy response adapter 或独立 legacy tool names；不要静默改变现有工具的参数默认值和输出结构。
4. search_videos 继续暂缓，直到找到并验证符合项目约束的公开搜索方式。
5. 所有真实 B站验收均只读、低频；遇到 401/403/412/429 或业务拒绝即停止，不重试规避。

## 验收状态

- 旧版工具定义已逐项核对。
- 旧版 10 项工具与当前 10 项工具的差异已文档化。
- 旧版 4 项缺失能力尚未移植。
- 同名工具尚未达到响应结构完全兼容。
- 旧 Site 未被修改、部署或替换。
