<div align="center">

# B站学习助手 · bilibili-study-mcp

**只读 B 站学习辅助 MCP 服务端原型（v0.6.0）**

[![Core tests](https://github.com/07xh/bilibili-study-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/07xh/bilibili-study-mcp/actions/workflows/test.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-14%20Tools-0F766E)

[项目简介](#项目简介) · [核心特性](#核心特性) · [MCP 工具列表](#mcp-工具列表14-项) · [快速开始](#快速开始) · [隐私与安全边界](#隐私与安全边界) · [相关文档](#相关文档)

</div>

---

## 项目简介

`bilibili-study-mcp` 是一个独立的 Python MCP（Model Context Protocol）服务端原型，面向合法学习场景提供只读的 B 站视频信息、字幕、关键帧、弹幕与公开评论读取，以及本地字幕导入/导出能力。

- **零外部核心依赖**：核心解析与服务逻辑仅依赖 Python 3.11+ 标准库，MCP 传输层通过可选依赖 `.[mcp]` 安装。
- **严格只读与合规边界**：仅在平台许可且用户有权访问的前提下读取内容；默认不自动 ASR、不规避访问限制、不收集浏览器 Cookie。
- **验收状态透明**：当前已完成本机 MCP `stdio` 与 `Streamable HTTP` 协议集成测试及离线单元测试，**尚未通过真实 B 站端到端线上验收**。

## 核心特性

### 1. 视频元数据与字幕处理
- **视频与分 P 识别**：支持 BV 号与完整 B 站 HTTPS 视频链接；显式 `page` 参数优先于 URL 中的 `p`，校验 `cid` 与实际分 P。
- **双协议字幕轨道**：支持 JSON 字幕轨道解析与可选实验性 Protobuf 元数据解析（根据公开源码观察的字段形状独立实现）。JSON 成功而可选 Protobuf 受限时保留 JSON 结果并标记 `partial` 与协议错误；无可用 JSON 轨道时如实返回错误。
- **语言与人工轨道优先**：默认简体中文优先，其次繁体中文与英文；同语言下优先人工轨道，明确指定不存在的语言时返回错误。
- **精细检索与导出**：支持毫秒级时间戳、分页、时间范围筛选、关键词上下文定位，以及分页 Markdown 学习素材、SRT / WebVTT 导出。
- **纯本地字幕导入**：支持导入用户自行提供的 SRT、有限 WebVTT（支持 cue ID/设置与头部元数据）及 B 站原生字幕 JSON（解析 `body` 段落、毫秒时间戳与关键词，不发起网络请求，输入上限 4 MiB）。

### 2. 只读扩展模块（v0.5.0 / v0.6.0）
- **关键帧拼图（Storyboard）**：调用视频 `shots` 元数据接口（显式传入 `index=1`），按 `img_x_len`/`img_y_len` 与 `img_x_size`/`img_y_size` 解析网格与单帧尺寸，返回经域名校验的 B 站 CDN 图片地址，不下载视频。
- **弹幕 Protobuf 解码**：单次仅读取一个分段，保留 `progress_ms` 毫秒时间戳，最多返回 2000 条；内置 Protobuf 总字段数解码预算，忽略并报告未知字段，不暴露发送者哈希。
- **公开评论分页**：每页最多 20 条并返回下一页游标（保留兼容 `cursor` 对象与 `cursor_next`）；缺失 `cursor.is_end` 时不误报 `has_more=false`，对评论文本执行截断保护并标记为未受信任 UGC；无发布、点赞或删除功能。

### 3. 进程内缓存与可选外部摘要
- **短时进程内缓存**：单实例独立内存缓存（视频元数据 60s / 128 项、轨道 20s / 128 项、字幕正文 90s / 64 项）；状态工具仅返回计数，不泄露键、URL 或账号信息。
- **Gemini 可选摘要**：通过 EveryInfra OpenAI-compatible API 调用 `gemini-3.6-flash` 或 `gemini-flash-lite` 整理用户显式传入的字幕摘录；逐次强制确认 `confirm_external_processing=true`，绝不自动上传 MCP 获取的字幕。
- **匿名真实接口冒烟命令**：提供 `bilibili-study-smoke`，由用户手动指定公开视频单次验证元数据、关键帧、弹幕分段与评论接口结构。

## MCP 工具列表（14 项）

| 工具名称 | 功能说明 |
|---|---|
| `get_video_info` | 获取视频基本信息 |
| `get_video_pages` | 获取视频分 P 列表（分页） |
| `get_video_subtitle_tracks` | 获取字幕轨道列表及协议完整性状态 |
| `get_video_transcript` | 分页获取字幕正文，支持时间范围筛选 |
| `search_transcript` | 字幕关键词搜索、上下文提取与时间定位 |
| `get_video_storyboard` | 获取关键帧拼图与时间索引 |
| `get_video_danmaku` | 解码单个弹幕 Protobuf 分段 |
| `get_video_comments` | 分页获取公开视频评论 |
| `summarize_subtitle_excerpt_with_gemini` | 用户显式授权后调用 Gemini 整理字幕摘录 |
| `export_video_notes` | 导出分段 Markdown 学习素材 |
| `export_video_subtitles` | 分页导出 SRT / WebVTT 字幕 |
| `import_timestamped_subtitles` | 本地导入 SRT / WebVTT 字幕 |
| `import_native_subtitle_json` | 本地导入用户提供的 B 站原生字幕 JSON |
| `get_subtitle_cache_status` | 查看进程内缓存计数 |

> [!NOTE]
> 与旧 Site 同名的工具**不是已验证的原位替换**：返回结构和分页参数可能存在差异，旧版视频搜索 `search_videos` 仍暂缓。详细差异请见 [旧版工具兼容性审计](docs/LEGACY-COMPATIBILITY.md)。

## 技术架构与目录结构

```mermaid
flowchart LR
    Client["MCP Client (stdio / Streamable HTTP)"] --> Server["server.py (MCP 路由与鉴权)"]
    Server --> Service["service.py (业务编排与工具实现)"]
    Service --> Core["core.py (解析 / 检索 / 导入导出)"]
    Service --> Cache["cache.py (进程内短时缓存)"]
    Service --> Decoders["protobuf.py / danmaku.py (有界解码)"]
    Service --> Http["client.py (白名单 HTTPS / 禁重定向)"]
    Service --> Gemini["gemini.py (显式授权外部摘要)"]
```

```text
bilibili-study-mcp/
├── src/bilibili_study_mcp/
│   ├── server.py          # MCP 服务端入口（stdio / Streamable HTTP + Bearer 校验）
│   ├── service.py         # 14 项只读工具的业务编排层
│   ├── core.py            # URL/BV 解析、字幕语言选择、SRT/VTT/原生 JSON 导入导出
│   ├── client.py          # 精确域名白名单 HTTPS 客户端（禁重定向、响应体与超时限制）
│   ├── cache.py           # 单进程 TTL/容量受限缓存
│   ├── protobuf.py        # 实验性字幕元数据 Protobuf 有界解码
│   ├── danmaku.py         # 弹幕 Protobuf 分段有界解码
│   ├── gemini.py          # EveryInfra Gemini 可选摘要客户端
│   └── smoke.py           # bilibili-study-smoke 匿名真实接口验收命令
├── tests/                 # 单元测试、只读模块 fixture 测试、MCP 传输集成测试、Gemini/Smoke 测试
├── docs/                  # 路线图、安全边界、兼容性审计、测试记录与变更日志
└── pyproject.toml         # 项目元数据与 CLI 入口定义
```

## 快速开始

### 环境要求

- Python `>= 3.11`

### 安装与运行测试

核心模块仅依赖标准库：

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

### 启动 MCP 服务

安装 MCP SDK 可选依赖后，可通过 `stdio` 或本机 `Streamable HTTP` 启动：

```sh
python -m pip install -e '.[mcp]'

# 1. stdio 模式
bilibili-study-mcp --transport stdio
```

本机 `Streamable HTTP` 开发模式**仅监听 `127.0.0.1`**，且强制要求设置至少 24 位随机 ASCII Bearer Token（PowerShell 示例，令牌请在本机生成，切勿粘贴到聊天或提交至 Git）：

```powershell
$env:MCP_BEARER_TOKEN = "本机生成的至少24位随机ASCII令牌"
$env:BILIBILI_MCP_PORT = "8765"
bilibili-study-mcp --transport streamable-http
```

默认端点为 `http://127.0.0.1:8765/mcp`。**禁止直接对外公开该 HTTP 服务**；本项目不支持公网监听、远程多租户或生产部署。

### 环境变量说明

| 环境变量 | 必填 | 说明 |
|---|---|---|
| `MCP_BEARER_TOKEN` | HTTP 模式必填 | 本机 Streamable HTTP 鉴权令牌，长度不少于 24 位随机 ASCII |
| `BILIBILI_MCP_PORT` | 否 | Streamable HTTP 监听端口（示例：`8765`） |
| `BILIBILI_SESSDATA` | 否 | 默认使用匿名接口；仅在平台允许且本人获授权时通过受保护的本机环境变量配置 |
| `BILIBILI_ENABLE_PROTOBUF` | 否 | 设为 `1` 启用实验性新版 Protobuf 元数据查询 |
| `EVERYINFRA_API_KEY` | Gemini 工具必填 | 调用 `summarize_subtitle_excerpt_with_gemini` 时所需的 EveryInfra API Key |

### 匿名真实接口冒烟验证（可选）

CI 不会主动访问 B 站。安装后可由用户自行指定一条公开视频执行单次匿名验收：

```sh
bilibili-study-smoke --video BVxxxxxxxxxx --page 1 --segment-index 1
```

该命令固定匿名模式，最多读取视频元数据、1 个关键帧索引响应、1 个弹幕分段与 1 页评论；不读取字幕、不下载视频、不使用 Cookie、不自动重试；遇到 HTTP 401/403/412/429 或业务拒绝立即停止，且仅输出计数与结构，不输出评论、弹幕正文或关键帧 URL。

### Gemini 外部摘要（可选）

配置 `EVERYINFRA_API_KEY` 后，调用 `summarize_subtitle_excerpt_with_gemini` 时每次均须显式传入 `confirm_external_processing=true`，方会将当次传入的字幕摘录发送至 EveryInfra Gemini API（支持 `gemini-3.6-flash` 与 `gemini-flash-lite`）。未显式确认前会在发起网络请求前拒绝。

## 隐私与安全边界

- **网络与凭据安全**：强制 HTTPS 精确域名白名单、禁止重定向、限制响应体大小与连接超时；下载字幕正文时不发送账号 Cookie，签名字幕 URL 不回传给模型。
- **不规避平台限制**：JSON 轨道请求使用 `/x/player/v2`（未实现 WBI 签名），评论使用 `/x/v2/reply/main`（公开资料已标记弃用）。遇到 HTTP 401/403/412/429 或业务拒绝时如实停止，不自动重试、不切换接口规避。
- **单实例单账号模型**：进程内缓存为单实例单账号设计，不支持多租户。虽然缓存键包含凭据的单向 SHA-256 命名空间，但切勿在同一进程中切换 `BILIBILI_SESSDATA`；变更凭据后请重启服务。
- **已知限制**：
  - 真实线上旧站存在 HTTP 412，本项目尚未完成真实 B 站线上登录态、字幕轨道与 Protobuf 协议的端到端验收；原生 JSON 导入仅处理用户自备文件，不代表已解决线上 412。
  - 尚未实现短链接、合集、跨视频索引、视频搜索、持久化缓存、自动登录与正式远程鉴权。
  - 完整性检查仅识别时间轴异常，不保证内容语义准确；字幕内容仅限合法学习使用，不得用于未经授权的批量转载。

## 相关文档

- [变更日志 (CHANGELOG)](docs/CHANGELOG.md)
- [开发路线 (ROADMAP)](docs/ROADMAP.md)
- [安全边界 (SECURITY)](docs/SECURITY.md)
- [旧版工具兼容性审计 (LEGACY-COMPATIBILITY)](docs/LEGACY-COMPATIBILITY.md)
- [Gemini 可选摘要说明 (GEMINI-OPT-IN)](docs/GEMINI-OPT-IN.md)
- [真实接口验收说明 (REAL-API-VALIDATION)](docs/REAL-API-VALIDATION.md)
- [测试记录 (TEST-RESULTS)](docs/TEST-RESULTS.md)
- [来源说明 (SOURCES)](docs/SOURCES.md)
