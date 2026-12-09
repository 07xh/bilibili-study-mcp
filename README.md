# B站学习助手 · 独立 MCP 原型 v0.1.0

独立 Python 项目，不覆盖现有 Site，也不依赖万有引擎。仅在平台许可且用户有权访问的情况下读取字幕。当前为**离线模拟验证版**，并非已接通 B 站的正式版本。默认不自动 ASR、不规避访问限制、不收集浏览器 Cookie。

## 已实现

- BV 号和完整 B站 HTTPS 链接；显式 page 优先于 URL 的 p；校验 cid 和实际分P。
- JSON 字幕轨道解析；可选实验性 Protobuf 元数据解析（根据公开源码观察的字段形状独立实现），即使 JSON 非空也能合并；遇访问限制直接停止。
- 明确语言选择、平台 AI 字幕标签、带毫秒时间戳的分页、时间范围筛选、关键词上下文、视频时间定位。
- HTTPS 精确域名白名单、禁止重定向、响应体限制、连接超时、下载字幕不发送账号 Cookie；签名字幕 URL 不回传给模型。
- SRT 导入、有限格式 WebVTT 导入、分段 Markdown 输出；无自动转写。

## 安装与测试

需要 Python 3.11+。核心只依赖标准库：

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

安装 MCP SDK（需有正常网络和可信依赖源）：

```sh
python -m pip install -e '.[mcp]'
bilibili-study-mcp --transport stdio
```

本机 HTTP 开发模式：`bilibili-study-mcp --transport streamable-http`，默认监听 127.0.0.1:8765。**禁止直接公开该 HTTP 服务**，正式远程部署前必须增加身份认证、授权隔离、总请求时限、限流和审计。

默认使用匿名允许访问的接口；如平台明确允许且本人已获授权，服务端可配置自己的 `BILIBILI_SESSDATA`（仅通过受保护的本地环境变量或站点密钥管理，不粘贴到聊天、代码或 GitHub）。`BILIBILI_ENABLE_PROTOBUF=1` 启用实验性新版元数据查询。HTTP 401/403/412/429 或相关业务拒绝状态均不自动重试或切换接口规避限制。JSON 请求目前使用 `/x/player/v2`，WBI 签名未实现。

## 工具（首版 7 项）

| 名称 | 能力 |
|---|---|
| get_video_info | 视频基本信息 |
| get_video_pages | 分P分页 |
| get_video_subtitle_tracks | 轨道列表 |
| get_video_transcript | 分页字幕、时间范围 |
| search_transcript | 搜索、上下文、定位 |
| export_video_notes | 分段 Markdown 素材 |
| import_timestamped_subtitles | 用户提供字幕解析 |

与旧 Site 同名，但**不是已验证的原位替换**：返回结构和分页参数有变化，旧版的关键帧、弹幕、评论 3 项未移植。禁止把原有10项工具兼容性标为通过。字幕内容仅用于合法学习场景，不用于未经授权的批量转载。

## 已知限制

- 目前真实线上旧站遇 HTTP 412；本独立项目未向真实 B站发起网络请求，未验证登录态、真实字幕轨道或 Protobuf 协议兼容性。
- MCP SDK 在本环境未安装，适配器已编写但实际 transport 握手未测试；CI 配置为待运行。
- 未实现短链接、合集、跨视频索引、缓存、Gemini 集成、SRT 导出、自动登录或正式远程鉴权。
- 完整性检查只能识别时间轴异常，不保证内容语义准确。当前不包含全局总请求时限或多租户权限隔离。平台访问被拒绝时，应使用其允许的授权方式或用户自行合法提供的字幕，不尝试绕过。

详见 [开发路线](docs/ROADMAP.md) 和 [来源说明](docs/SOURCES.md)。
