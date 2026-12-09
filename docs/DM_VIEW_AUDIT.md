# dm-view 匿名原生字幕定向审查

审查日期 2026-12-09。生产 Worker 保持版本 5，源码提交 `54c517f`。本次完成源码审查和一次匿名读取链路验证。

## 当前实现

- Worker v5 没有调用 `/x/v2/dm/view`，字幕轨道取自 `/x/player/v2`。
- Python PR #1 增加了轨道 ID 选择，仍使用 player/v2，另有可选 subtitle/web/view Protobuf 查询。dm-view 尚未接入。
- 当前 Python 仓库为 `07xh/bilibili-study-mcp`。其 Python SDK 运行方式与生产 Cloudflare Worker 独立。
- 上游 `ymt200120/bili-subtitle` 使用 MIT 许可证，版权归 ymt200120。直接移植时必须保存其版权及许可证，并记录具体复用范围。本次仅进行实现审查，没有复制适配器代码。

## 上游审查

上游 Strategy A2 请求 `/x/v2/dm/view?aid=<aid>&oid=<cid>&type=1`，解析 `data.subtitle.subtitles`。它把请求绑定与 URL 归属绑定分为不同的可信度。AI 中文 URL 的 production 对象名使用 aid、cid 和摘要串联，必须校验完整数字前缀。无 ID 的翻译和 CC 文件只能标注为查询绑定。

上游允许多个摘要长度，并在部分失败后继续策略链；这些行为需要针对本项目收敛。受限响应应终止本次读取。元数据成功后可显式选择 dm-view 作为独立来源，不能把播放器的登录要求当作授权凭据。对于无法可靠确认归属的轨道，应明确标记状态，不自动当作已验证内容。

公开上游的样本统计仅适用于其记录的环境。它不证明当前 Worker 出口的可用性。签名地址及其查询参数不进入报告。

源码链接
- https://github.com/ymt200120/bili-subtitle/blob/main/bili-subtitle.user.js
- https://github.com/ymt200120/bili-subtitle/blob/main/docs/PROTOCOL.md
- https://github.com/ymt200120/bili-subtitle/blob/main/LICENSE

## 本次真实读取

测试对象 `BV1Y2DGYoEEw`，P1。使用云环境的普通 HTTP 客户端，无账号 Cookie，每个阶段只请求一次，没有更换身份或重试。

1. 视频元数据成功，API code 0，aid 为 `113434381256293`，P1 cid 为 `26637700429`。
2. dm-view 成功，API code 0，返回 1 条 `ai-zh` 轨道。
3. 验证该轨道属于允许的字幕 CDN，其 production 路径对象名的前缀完全等于当前 aid + cid，剩余部分恰好为 32 位十六进制摘要。
4. 将该允许域名的旧 HTTP 地址规范化为 HTTPS，单次读取原生 JSON，没有 Cookie 和重定向。
5. 返回 1296 条记录，1296 条均有合法的 from、to、content，满足 0 <= from < to。

| from | to | content |
| --- | --- | --- |
| 0.00 | 1.92 | 你能轻松默写导数定义 |
| 1.92 | 3.20 | 并用它求极限吗 |
| 3.20 | 6.74 | 分段函数在分段点处要怎么求导呢 |

语言标记为 ai-zh，但本次 ai_type 为 0。后续来源分类需要同时保留语言、端点和原始 AI 标记，避免只看 ai_type 漏掉平台 AI 字幕。以上时间戳来自字幕 JSON；未用音视频播放逐句核对语音同步。

## 后续适配要求

建议加入独立 dm-view 来源适配器，以成功读取的视频元数据绑定 aid/cid，并将来源标识、轨道 ID、原始语言和归属校验等级保留到工具结果。首先增加跨视频、CID 前缀碰撞、恶意查询参数、未知 production 格式和无归属路径的回归用例。对于当前已确认的格式，按完整前缀加固定摘要长度匹配，未知格式拒绝判定为已验证。

当前成功范围是云环境的 P1 单样本读取。多 P 切换、Worker 网络出口、轨道选择和分页的正式集成仍待验证。401、403、412、429 或相关 API 业务拒绝都应立即停止。此阶段没有部署 Worker v6。
