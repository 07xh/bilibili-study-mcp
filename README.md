# B站学习助手 · 独立 MCP 原型 v0.5.0

独立 Python 项目，不覆盖现有私有 Site。仅在平台许可且用户有权访问的情况下读取字幕。当前已完成本机 MCP stdio / Streamable HTTP 协议验收，但尚未通过真实 B站端到端验收。默认不自动 ASR、不规避访问限制、不收集浏览器 Cookie。

## v0.5.0 新增

- **关键帧只读读取**：调用视频 shots 元数据接口，返回所选分P的时间索引、拼图尺寸和经域名校验的 B站 CDN 图片地址；不下载视频。
- **弹幕 Protobuf 解码**：每次只读取一个分段，保留 `progress_ms` 毫秒时间戳；最多返回 2000 条，忽略并报告未知字段，不暴露发送者哈希。
- **公开视频评论分页**：每页最多 20 条，提供下一页游标；评论文本截断保护，标记为未经信任的用户生成内容；没有发布、点赞或删除功能。
- **旧版能力补齐**：原来缺失的关键帧、弹幕、评论三个只读工具已注册，工具总数从 10 项增加到 13 项。

- **Streamable HTTP 本机验收**：只监听 127.0.0.1，强制至少 24 位随机 Bearer Token；集成测试验证无令牌返回 401、授权客户端初始化、工具发现和本地字幕导入。
- **旧版工具兼容性审计**：逐项核对原有 10 项工具，记录 4 项未移植、6 项同名但存在参数/响应差异；明确不作为旧 Site 的直接替换。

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

默认使用匿名允许访问的接口；如平台明确允许且本人已获授权，服务端可配置自己的 `BILIBILI_SESSDATA`（仅通过受保护的本地环境变量或站点密钥管理，不粘贴到聊天、代码或 GitHub）。`BILIBILI_ENABLE_PROTOBUF=1` 启用实验性新版元数据查询。HTTP 401/403/412/429 或相关业务拒绝状态均不自动重试或切换接口规避限制。JSON 请求目前使用 `/x/player/v2`，WBI 签名未实现。

## MCP 工具（13 项）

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
| export_video_notes | 分段 Markdown 学习素材 |
| export_video_subtitles | 分页导出 SRT / WebVTT |
| import_timestamped_subtitles | 导入 SRT / WebVTT |
| import_native_subtitle_json | 导入用户提供的 B站原生字幕 JSON |
| get_subtitle_cache_status | 进程内缓存计数 |

与旧 Site 同名的工具**不是已验证的原位替换**：返回结构和分页参数可能不同，旧版视频搜索 `search_videos` 仍暂缓；其余三个缺失的只读模块已补齐。详细差异见 [旧版工具兼容性审计](docs/LEGACY-COMPATIBILITY.md)。禁止把原有10项工具兼容性标为通过。字幕内容仅用于合法学习场景，不用于未经授权的批量转载。

## 已知限制

- 目前真实线上旧站遇 HTTP 412；本独立项目未向真实 B站发起网络请求，未验证登录态、真实字幕轨道或 Protobuf 协议兼容性。
- MCP SDK 由 CI 安装；stdio 与本机 Streamable HTTP 均有真实 MCP 客户端集成测试；HTTP 测试覆盖无令牌 401、Bearer 授权握手、13 项工具发现、原生 JSON 本地导入和三个只读模块的离线 fixture 测试。
- 未实现短链接、合集、跨视频索引、视频搜索、持久化缓存、Gemini 集成、自动登录或正式远程鉴权。关键帧、弹幕和评论目前通过模拟响应完成离线验收，尚未完成真实 B站接口验收。原生 JSON 导入仅处理用户提供的文件，不代表已解决线上 HTTP 412。
- 完整性检查只能识别时间轴异常，不保证内容语义准确。缓存是单进程单实例设计，不适用于多租户部署；每个账号应使用独立服务实例；缓存键包含账号凭据的单向 SHA-256 命名空间，但切换凭据仍建议重启进程。平台访问被拒绝时，应使用其允许的授权方式或用户自行合法提供的字幕，不尝试绕过。

详见 [开发路线](docs/ROADMAP.md)、[旧版工具兼容性审计](docs/LEGACY-COMPATIBILITY.md)、[来源说明](docs/SOURCES.md)、[测试记录](docs/TEST-RESULTS.md)和[安全边界](docs/SECURITY.md)。
