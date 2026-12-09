# dm-view 匿名原生字幕定向审查

审查日期 2026-12-09。生产 Worker 保持版本 5，源码提交 `54c517f`。本次完成源码审查和一次匿名读取链路验证。

## 当前实现

- Worker v5 没有调用 `/x/v2/dm/view`，字幕轨道取自 `/x/player/v2`。
- Python PR #1 增加轨道 ID 选择；后续 `feat/dm-view-native-subtitles` 分支将 dm-view 接入为匿名主来源。生产 Worker v5 仍使用 player/v2，尚未迁移.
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

## 与万有引擎字幕的全量对照

对同一视频 BV1Y2DGYoEEw、P1，重新取得万有引擎 `bilibili.subtitles` 输出，并与 dm-view CDN 原始 JSON 按段对齐：

| 指标 | dm-view 原生 JSON | 万有引擎 |
| --- | ---: | ---: |
| 字幕段数 | 1296 | 1296 |
| 文本字符数 | 13,726 | 13,726 |
| 最后时间戳 | 3239.88 秒 | 3239.88 秒 |
| 逐段文字完全一致 | 1296/1296 | 1296/1296 |
| 起止时间戳完全一致 | 1296/1296 | 1296/1296 |

字符编辑距离为 0，去除空白后的 CER 为 0%。没有发现任何一段文字或时间戳差异。

**解释边界：** 这证明两种获取方式返回的是同一份 B 站字幕内容，强烈表明万有引擎此接口转交或复用了 B 站原生字幕；它不证明字幕与视频语音逐字准确，也不证明万有引擎内部具体调用了哪个 B 站接口。专业纠错仍需单独对照音频和画面。

## Python 适配实现

本分支将 dm-view 作为 Python 字幕轨道主来源：

- 请求参数由已核验的视频元数据提供：`aid`、当前分P的 `cid`（作为 `oid`）和 `type=1`。
- 请求强制匿名，不发送已配置的 SESSDATA；Referer 固定为当前 BV 视频页。
- 仅在 dm-view 成功但没有返回轨道时才查询 player/v2。dm-view 遇到访问拒绝或网络错误时直接停止，不切换端点。
- 对 `aisubtitle.hdslb.com/bfs/ai_subtitle/prod/` 对象名执行完整 `aid + cid` 前缀与 32 位十六进制摘要格式校验；已识别为生产 AI 对象但前缀不匹配时拒绝读取，未知路径仅标记为 `dm_view_metadata_only`。该检查验证对象名绑定和摘要格式，不声称重新计算 B 站内部摘要算法。
- 工具结果保留来源、URL 绑定等级、`ai_status` 和 `ai_type`，不返回带签名的字幕 URL。
- 默认选轨时优先 dm-view 来源及经过 aid/cid/摘要验证的轨道。

离线回归覆盖匿名请求、Referer、跨视频及错误 CID 绑定拒绝、未知生产对象格式、未知 CDN 拒绝、HTTP 地址规范化、无字幕时的有限回退，以及访问拒绝时不回退。

## 剩余验收

当前真实读取成功范围仍是云环境的 P1 单样本。Python 客户端真实端到端、多 P 切换、Worker 网络出口、分页和音视频同步尚未完成验收。401、403、412、429 或相关 API 业务拒绝都应立即停止。生产 Worker 仍为 v5，本分支不部署 Worker v6.
