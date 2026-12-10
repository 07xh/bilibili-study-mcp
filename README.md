# B站学习助手 · 独立 MCP 原型 v0.8.0

独立 Python 项目，不覆盖现有私有 Site。仅在平台许可且用户有权访问的情况下读取字幕。已完成 dm-view 匿名原生字幕单样本链路验证，并在本分支接入 Python 适配器；Python 客户端真实端到端验收与现有 Worker 集成仍待完成。默认不自动 ASR、不规避访问限制。v0.8.0 增加只读账号模块：扫码登录、收藏夹与最近点赞视频读取；登录 Cookie 仅保存在当前 MCP 进程内存，不写入磁盘、不回传给模型。

## v0.8.0：只读账号模块

- 新增 B站 Web 扫码登录，二维码约 180 秒有效；扫码确认后通过账号导航接口校验 UID。
- 登录 Cookie 仅保存在当前 MCP 进程内存，退出或进程重启即清除；工具和日志不返回 Cookie。
- 新增账号身份、自己创建的收藏夹列表、收藏夹视频分页、最近点赞视频只读工具。
- 收藏夹视频每页最多 20 条；只允许读取当前账号自己创建的收藏夹。
- 点赞列表接口通常仅返回最近 20 条，不宣称可读取完整历史。
- 不提供点赞、投币、收藏修改、评论、关注等写操作。
- 目前为 Python MCP 本地进程功能；未部署到现有私有 Site Worker，也未完成真实账号扫码端到端验收。

## dm-view 审查进展

已完成一次匿名原生字幕链路验证，样本为一高数视频 P1，读到 1296 段字幕。本分支新增 Python dm-view 主路径：匿名请求、aid/cid 前缀与摘要格式校验、来源元数据保留；仅在 dm-view 成功但无轨道时才使用 player/v2。生产 Worker 仍为 v5，尚未部署 dm-view 适配器。归属校验、真实时间戳片段和验证范围见 [定向审查](docs/DM_VIEW_AUDIT.md)。

## v0.6.0 新增

字幕轨道列表提供字符串 `track_id`。读取字幕、搜索和生成学习笔记时可以用它指定轨道；同时提供语言时，两项都必须匹配。分页继续使用 `next_offset`。

现有私有 ChatGPT Site 使用独立的 Worker 构建。该站的字幕工具支持轨道选择和逐段分页，其部署与 Python 仓库的提交各自验证。

- **关键帧接口修正**：显式传入 index=1 请求时间索引；按真实字段 img_x_len/img_y_len 解析网格列行数，img_x_size/img_y_size 解析单帧尺寸；校验索引与拼图容量。
- **评论分页诊断**：缺失 cursor.is_end 时不再误报 has_more=false；保留兼容用的 cursor 对象和 cursor_next，异常评论 ID 会产生警告。
- **弹幕解析总预算**：增加 Protobuf 总字段数上限，限制单次分段解码工作量。
- **匿名真实接口验收命令**：新增 bilibili-study-smoke，由用户显式指定公开视频后，单次读取元数据、关键帧、一个弹幕分段和一页评论；不使用 Cookie、不重试、不输出评论/弹幕正文。
- **Gemini 可选摘要**：新增 summarize_subtitle_excerpt_with_gemini，通过 EveryInfra OpenAI-compatible API 调用 Gemini；只处理用户明确传入的字幕摘录，必须逐次设置 confirm_external_processing=true，不会自动上传 MCP 获取的字幕。

## v0.5.0 新增

- **关键帧只读读取**：调用视频 shots 元数据接口，返回所选分P的时间索引、拼图尺寸和经域名校验的 B站 CDN 图片地址；不下载视频。
- **弹幕 Protobuf 解码**：每次只读取一个分段，保留 `progress_ms` 毫秒时间戳；最多返回 2000 条，忽略并报告未知字段，不暴露发送者哈希。
- **公开视频评论分页**：每页最多 20 条，提供下一页游标；评论文本截断保护，标记为未经信任的用户生成内容；没有发布、点赞或删除功能。
- **旧版能力补齐**：原来缺失的关键帧、弹幕、评论三个只读工具已注册，工具总数从 10 项增加到 13 项。

- **Streamable HTTP 本机验收**：只监听 127.0.0.1，强制至少 24 位随机 Bearer Token；集成测试验证无令牌返回 401、授权客户端初始化、工具发现和本地字幕导入。
- **旧版工具兼容性审计**：当时核对原有 10 项工具，发现 4 项未移植；v0.5.0 已补齐其中 3 项，最新状态见兼容性审计。

## v0.3.0 新增

- **原生字幕 JSON 导入**：支持用户自行取得并提供的 B站字幕 JSON，解析 `body` 段落、毫秒时间戳和关键词；纯本地处理，不发起网络请求，输入上限 4MiB。

## v0.2.0 新增

- **短时进程内缓存**：视频元数据 60 秒、轨道 20 秒、字幕正文 90 秒；每个服务实例独立，默认最多 128/128/64 项；当前单实例单账号，不支持多租户。缓存状态工具只返回计数，不返回键、URL或账号信息。当前为单服务实例、单账号配置，不支持多租户；不要在同一进程中切换 SESSDATA，变更凭据后应重启服务并清空进程缓存。
- **双协议部分成功**：JSON 轨道成功而可选 Protobuf 查询受限时，保留 JSON 结果并明确标记 `partial` 与协议错误；若没有可用 JSON 轨道，则返回真实错误，不伪装成无字幕。主元数据 JSON 被拒绝时不切换接口规避。
- **SRT / WebVTT 双向处理**：支持用户提供 SRT、带 cue ID/设置及头部元数据的有限 WebVTT；新增 SRT、VTT 分页导出。
- **语言优先级**：简体中文优先，其次繁体中文和英文；同语言下优先人工轨道，明确指定语言不存在时返回错误。
- **额外边界检查**：拒绝零长度字幕段；限制网络超时范围；统一屏蔽未预期异常的内部细节。

## 已有能力

- BV 号和完整 B站 HTTPS 视频链接；显式 page 优先于 URL 的 p；校验 cid 和实际分P。
- JSON 字幕轨道解析；可选实验性 Protobuf 元数据解析（根据公开源码观察的字段形状独立实现）。
- 毫秒级时间戳、分页、时间范围筛选、关键词上下文、视频时间定位。
- HTTPS 精确域名白名单、禁止重定向、响应体限制、连接超时；下载字幕时不发送账号 Cookie；签名字幕 URL 不回传给模型。
- SRT / 有限 WebVTT / 用户提供的 B站原生 JSON 导入、分页 Markdown 素材、SRT / VTT 导出；无自动转写。

## 安装与测试

需要 Python 3.11+。核心只依赖标准库：

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

安装 MCP SDK：

```sh
python -m pip install -e '.[mcp]'
bilibili-study-mcp --transport stdio
```

本机 Streamable HTTP 开发模式仅监听 127.0.0.1，必须设置至少 24 位随机 ASCII Bearer Token。PowerShell 示例（令牌请在本机生成，不要粘贴到聊天或提交到 Git）：

```powershell
$env:MCP_BEARER_TOKEN = "本机生成的随机令牌"
$env:BILIBILI_MCP_PORT = "8765"
bilibili-study-mcp --transport streamable-http
```

默认 endpoint 为 `http://127.0.0.1:8765/mcp`。**禁止直接公开该 HTTP 服务**；当前没有公网监听、远程多租户或生产部署支持。

默认使用匿名允许访问的接口；如平台明确允许且本人已获授权，服务端可配置自己的 `BILIBILI_SESSDATA`（仅通过受保护的本地环境变量或站点密钥管理，不粘贴到聊天、代码或 GitHub）。`BILIBILI_ENABLE_PROTOBUF=1` 启用实验性新版元数据查询。HTTP 401/403/412/429 或相关业务拒绝状态均不自动重试或切换接口规避限制。字幕元数据优先使用匿名 `/x/v2/dm/view`；只有该请求成功但未返回轨道时才查询 `/x/player/v2`。上游拒绝时不切换接口、不重试。WBI 签名未实现。

## MCP 工具（14 项）

| 名称 | 能力 |
|---|---|
| get_video_info | 视频基本信息 |
| get_video_pages | 分P分页 |
| get_video_subtitle_tracks | 轨道列表及协议完整性状态 |
| get_video_transcript | 分页字幕、时间范围 |
| search_transcript | 搜索、上下文、定位 |
| get_video_storyboard | 关键帧拼图和时间索引 |
| get_video_danmaku | 单个弹幕 Protobuf 分段 |
| get_video_comments | 公开评论分页 |
| summarize_subtitle_excerpt_with_gemini | 用户授权后调用 Gemini 整理字幕摘录 |
| export_video_notes | 分段 Markdown 学习素材 |
| export_video_subtitles | 分页导出 SRT / WebVTT |
| import_timestamped_subtitles | 导入 SRT / WebVTT |
| import_native_subtitle_json | 导入用户提供的 B站原生字幕 JSON |
| get_subtitle_cache_status | 进程内缓存计数 |

与旧 Site 同名的工具**不是已验证的原位替换**：返回结构和分页参数可能不同，旧版视频搜索 `search_videos` 仍暂缓；其余三个缺失的只读模块已补齐。详细差异见 [旧版工具兼容性审计](docs/LEGACY-COMPATIBILITY.md)。禁止把原有10项工具兼容性标为通过。字幕内容仅用于合法学习场景，不用于未经授权的批量转载。

## 匿名真实接口验收

CI 不会访问 B 站。安装项目后，可由你自行选择一条公开视频运行：

```sh
bilibili-study-smoke --video BVxxxxxxxxxx --page 1 --segment-index 1
```

该命令固定匿名模式，最多读取视频元数据、一个关键帧索引响应、一个弹幕分段和一页评论；不读取字幕、不下载视频、不使用 Cookie、不自动重试。遇到 401/403/412/429 或业务拒绝立即停止。报告只输出计数和结构，不输出评论、弹幕文本或关键帧 URL。评论仍使用旧版 /x/v2/reply/main 接口，公开资料已标记该接口弃用；本项目不自动切换到 WBI 签名端点，若上游拒绝则如实停止。

## Gemini 外部摘要（可选）

本地配置 EVERYINFRA_API_KEY 环境变量后，才可使用 Gemini 摘要工具。每次调用必须显式传入 confirm_external_processing=true；这会将本次传入的字幕摘录发送给 EveryInfra 的 Gemini API。未授权时工具会在网络请求前拒绝；不会自动抓取或上传视频字幕。支持 gemini-3.6-flash 与 gemini-flash-lite。API Key 只能放在本机环境变量或受保护的站点 Secret 中，不要放入聊天、源码、日志或 Git。

## 已知限制

- 现有生产 Worker v5 仍未接入 dm-view。云环境已对一个公开视频完成匿名 dm-view 读取验收；Python 适配器当前以离线测试覆盖请求参数、匿名请求、URL 归属校验和拒绝时停止，仍需单独完成 Python 客户端真实端到端验收。
- MCP SDK 由 CI 安装；stdio 与本机 Streamable HTTP 均有真实 MCP 客户端集成测试；HTTP 测试覆盖无令牌 401、Bearer 授权握手、14 项工具发现和原生 JSON 本地导入；三个只读模块另有离线 fixture 单元测试。
- 未实现短链接、合集、跨视频索引、视频搜索、持久化缓存、Gemini 集成、自动登录或正式远程鉴权。关键帧、弹幕和评论目前通过模拟响应完成离线验收；bilibili-study-smoke 提供匿名单次真实接口验收入口，但必须由用户在本机对公开视频显式运行，当前尚无真实线上验收结果。原生 JSON 导入仅处理用户提供的文件，不代表已解决线上 HTTP 412。
- 完整性检查只能识别时间轴异常，不保证内容语义准确。缓存是单进程单实例设计，不适用于多租户部署；每个账号应使用独立服务实例；缓存键包含账号凭据的单向 SHA-256 命名空间，但切换凭据仍建议重启进程。平台访问被拒绝时，应使用其允许的授权方式或用户自行合法提供的字幕，不尝试绕过。

详见 [开发路线](docs/ROADMAP.md)、[旧版工具兼容性审计](docs/LEGACY-COMPATIBILITY.md)、[来源说明](docs/SOURCES.md)、[测试记录](docs/TEST-RESULTS.md)和[安全边界](docs/SECURITY.md)。
