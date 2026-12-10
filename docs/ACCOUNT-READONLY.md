# B站账号只读模块

## 范围

本模块为单账号、本地 MCP 进程提供只读账号访问。支持用户主动发起 Web 扫码登录、查询账号身份、读取自己创建的收藏夹及收藏夹内视频、读取最近点赞视频。

不实现点赞、投币、收藏变更、评论、关注、私信或其他写操作。

## 登录流程

1. 调用 `start_bilibili_qr_login`，MCP 返回二维码图片。
2. 用户使用 B站 App 扫码并在手机端确认。
3. 调用 `poll_bilibili_qr_login` 查询状态。
4. 登录成功后调用 B站导航接口校验 `isLogin` 与 UID。
5. SESSDATA 仅留在当前 Python MCP 进程内存中；不落盘、不写日志、不回传工具结果。
6. 调用 `logout_bilibili_account` 或退出 MCP 进程即可清除该进程的登录态。

二维码约 180 秒有效。登录状态不会跨进程持久化，重启后需要重新扫码。

## 只读接口

| MCP 工具 | B站 API | 用途 |
| --- | --- | --- |
| `get_bilibili_account` | `/x/web-interface/nav` | 验证登录身份 |
| `list_bilibili_favorite_folders` | `/x/v3/fav/folder/created/list-all` | 读取当前账号创建的收藏夹 |
| `list_bilibili_favorite_videos` | `/x/v3/fav/resource/list` | 分页读取指定收藏夹视频 |
| `list_bilibili_liked_videos` | `/x/space/like/video` | 读取最近点赞视频 |

收藏夹视频每页最多 20 条。读取收藏内容前，服务端会先检查收藏夹是否属于当前登录账号，拒绝读取任意其他用户的收藏夹。

点赞列表接口目前只提供最近点赞记录，公开接口文档通常记载最多 20 条；工具将 `history_complete=false` 明确标记为不完整历史，不提供虚假的全量分页。

## 验收边界

- 单元测试覆盖二维码响应解析、扫码状态、Set-Cookie 解析、UID 一致性、登录态清除、收藏夹归属、分页边界及点赞历史限制。
- CI 离线测试不等于真实账号登录验收。真实扫码、私密收藏夹、点赞列表可见性仍需用户在本地 MCP 环境完成一次验收。
- 该 Python MCP 分支不修改现有私有 Site Worker v5；若要部署到远程 Site，必须另行设计每用户隔离与安全凭据存储，不能直接把本地内存方案搬到多用户云端。

## 上游接口参考

- [B站 API 收集：Web 扫码登录](https://github.com/bilibili-plugins/bilibili-api-collect/blob/master/docs/login/login_action/QR.md)
- [B站 API 收集：收藏夹列表](https://github.com/bilibili-plugins/bilibili-api-collect/blob/master/docs/fav/info.md)
- [B站 API：收藏夹视频分页](https://github.com/youfengknight/bilibili-api/blob/main/docs/fav/list.md)
- [B站 API：用户最近点赞视频](https://github.com/Milkpork/bilibili-API_collect/blob/master/docs/user/space.md)
