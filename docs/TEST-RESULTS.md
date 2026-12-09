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
