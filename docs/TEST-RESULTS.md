# v0.6.0 测试结果

GitHub Actions：commit `caa15fa69bc0e5caad1696f7e7bbd5ac7e6732e9`；run 48322957962

- Python 3.11：83 项测试通过。
- Python 3.12：83 项测试通过。
- Python 3.13：83 项测试通过。
- MCP SDK：安装成功，FastMCP 服务构造通过。
- stdio 集成：客户端初始化、发现 14 项工具、字幕本地导入通过。
- Streamable HTTP 集成：未携带 Bearer Token 返回 401；携带测试令牌后初始化握手、发现 14 项工具、原生 JSON 本地导入通过。
- 关键帧：验证 index=1 参数、真实字段名映射、默认 HTTPS 端口、CDN 域名白名单、空响应和容量不匹配诊断。
- 弹幕：验证 Protobuf 字段解码、毫秒时间戳、未知字段诊断、sender midHash 不输出、响应大小/元素/字段预算。
- 评论：验证 aid 参数、递增与递减数值游标、相同游标停滞检测、缺失 is_end 的未知状态、文本截断及旧接口弃用标记。
- 匿名 smoke：验证单次调用顺序、结果脱敏、命令参数预校验；CI 不发起真实 B站请求。
- Gemini：验证逐次外发确认、未配置 API Key、模型白名单、输入/输出上限和 429 不重试；CI 使用模拟响应，不调用真实 Gemini API。

## 明确未验证

- 尚未由操作者在本机运行 bilibili-study-smoke；关键帧、弹幕、评论真实接口仍未完成端到端验收。
- 旧版 /x/v2/reply/main 已被公开接口资料标记为弃用；本项目不自动切换到 WBI 签名接口。真实可用性待用户选定公开视频后低频验证。
- 未对真实 EveryInfra Gemini API 发起请求；需要用户自行配置 EVERYINFRA_API_KEY，且每次调用必须明确授权外发。
- 未完成旧版 Site 原位兼容；search_videos 仍暂缓，其他同名工具也存在响应结构差异。
- 未测试公网部署、多租户、并发/压力、TLS 反向代理或远程身份认证。
- HTTP 测试使用本机随机端口和仅用于测试的令牌，不包含真实账号凭据。

---

# v0.5.0 测试结果

GitHub Actions：commit `2b888f21e4a31b87736339b83cb7c91984122641`

- Python 3.11：70 项测试通过。
- Python 3.12：70 项测试通过。
- Python 3.13：70 项测试通过。
- MCP SDK：安装成功，FastMCP 服务构造通过。
- stdio 集成：客户端初始化、发现 13 项工具、字幕本地导入通过。
- Streamable HTTP 集成：未携带 Bearer Token 返回 401；携带测试令牌后初始化握手、发现 13 项工具、原生 JSON 本地导入通过。
- 关键帧 fixture：选中 P2 时使用对应 cid；图片域名和时间索引异常均被拒绝。
- 弹幕 fixture：Protobuf 字段解码、毫秒时间戳、未知字段诊断、sender midHash 不输出、截断和响应大小上限通过。
- 评论 fixture：使用 aid 查询、分页游标前进检查、每页上限和用户文本截断通过。

## 明确未验证

- 未向真实 B站发起网络请求；关键帧、弹幕、评论的 API 响应仍是离线模拟数据。
- 未验证真实视频关键帧图片地址、弹幕 Protobuf 字段版本、评论游标或线上权限状态。
- 未完成旧版 Site 原位兼容；旧版 search_videos 仍暂缓，其他同名工具也存在响应结构差异。
- 未测试公网部署、多租户、并发/压力、TLS 反向代理或远程身份认证。
- HTTP 测试使用本机随机端口和仅用于测试的令牌，不包含真实账号凭据。

---

# v0.4.0 测试结果

GitHub Actions：commit `dba23712c8164637850dbddbeb5d67eee84b3b72`

- Python 3.11：57 项测试通过。
- Python 3.12：57 项测试通过。
- Python 3.13：57 项测试通过。
- MCP SDK：安装成功，FastMCP 服务构造通过。
- stdio 集成：客户端初始化、工具发现和字幕本地导入通过。
- Streamable HTTP 集成：本机子进程启动成功；未携带 Bearer Token 返回 401；携带测试令牌后初始化握手、10 项工具发现及原生 JSON 本地导入通过。
- 安全边界：HTTP 服务固定绑定 127.0.0.1；生产/公网部署未启用。

## 明确未验证

- 未向真实 B站发起网络请求；未验证真实视频元数据、字幕轨道、字幕下载或 HTTP 412 是否改善。
- 未完成旧版工具原位兼容；详见 LEGACY-COMPATIBILITY.md。
- 未测试公网部署、多租户、并发/压力、TLS 反向代理或远程身份认证。
- HTTP 测试使用本机随机端口和仅用于测试的令牌，不包含任何真实账号凭据。

---

# v0.3.0 测试结果

GitHub Actions：commit `5690b74bff769cbb92fb094aca8237b85bdcf0a3`

- Python 3.11：56 项测试通过。
- Python 3.12：56 项测试通过。
- Python 3.13：56 项测试通过。
- MCP SDK：安装成功，FastMCP 服务构造通过。
- MCP stdio 集成：客户端初始化握手、发现10项工具、调用 SRT 导入及原生 B站 JSON 导入均通过。
- 新增边界覆盖：原生 JSON 的 UTF-8 分块大小统计、超限输入、非法编码代理项、深层嵌套、NaN/Infinity、布尔时间戳和关键词筛选。

## 明确未验证

- 未对真实 B站发起网络请求；未验证登录态、真实字幕轨道、真实 Protobuf 数据或线上 HTTP 412 是否改善。
- 原生 JSON 导入只解析用户自行取得并提供的文件，不代表线上字幕抓取已恢复。
- 未测试 Streamable HTTP 客户端握手、远程部署、多租户、并发/压力或旧 Site 的10项工具兼容验收。

---

# v0.2.0 测试结果

GitHub Actions：commit `7c68d8578a3aa36c629772e91e3386e64da10e8b`

- Python 3.11：49 项测试通过。
- Python 3.12：49 项测试通过。
- Python 3.13：49 项测试通过。
- MCP SDK：安装成功，FastMCP 服务构造通过。
- MCP stdio 集成：客户端初始化握手、列出9项工具、调用用户提供的 SRT 导入工具均通过。
- 单元测试覆盖：JSON/Protobuf 模拟轨道、Protobuf 部分失败、HTTP 412 不重试、下载 Cookie 隔离、域名白名单、重定向拒绝、响应/时间限制、缓存 TTL/LRU 与账号命名空间隔离、WebVTT 解析、SRT/VTT 往返导入导出、时间戳、分页、搜索。

## 明确未验证

- 未对真实 B站发起网络请求；未验证登录态、真实字幕轨道、真实 Protobuf 数据或 HTTP 412 是否改善。
- 未测试 Streamable HTTP 的 MCP 客户端握手。
- 未进行远程部署、并发/压力测试、多租户测试或旧 Site 的10项工具兼容验收。
- 49 项测试中包含模拟数据和本地 stdio 集成，不等同于真实平台端到端验收。
