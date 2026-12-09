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
