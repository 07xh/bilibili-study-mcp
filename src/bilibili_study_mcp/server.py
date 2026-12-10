"""Optional MCP transports. Stdio by default; HTTP is loopback-only and bearer-protected."""
import argparse
import hmac
import os

from .client import HttpClient
from .service import StudyService


def build_server(service, *, port=8765):
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP(
        "B站学习助手 · 原生字幕实验版",
        host="127.0.0.1",
        port=port,
    )

    def call(fn, *args, **kwargs):
        from .core import StudyError
        try:
            return fn(*args, **kwargs)
        except StudyError as exc:
            return exc.result()
        except Exception:
            return {"status": "internal_error", "message": "内部错误；详细异常未对外暴露"}

    @mcp.tool()
    def start_bilibili_qr_login():
        """生成一次性 B站扫码登录二维码；凭据只保存在当前 MCP 进程内存。"""
        result = call(service.start_bilibili_qr_login)
        if not isinstance(result, dict) or result.get("status") != "qr_ready":
            return result
        from mcp.server.fastmcp.utilities.types import Image
        import json
        png = result.pop("qr_png")
        return [Image(data=png, format="png"), json.dumps(result, ensure_ascii=False)]

    @mcp.tool()
    def poll_bilibili_qr_login() -> dict:
        """查询当前扫码登录状态；成功后只返回账号身份，不返回 Cookie。"""
        return call(service.poll_bilibili_qr_login)

    @mcp.tool()
    def get_bilibili_account() -> dict:
        """读取当前已授权的 B站账号身份；不返回登录凭据。"""
        return call(service.get_bilibili_account)

    @mcp.tool()
    def logout_bilibili_account() -> dict:
        """清除当前 MCP 进程内存中的 B站登录态。"""
        return call(service.logout_bilibili_account)

    @mcp.tool()
    def list_bilibili_favorite_folders() -> dict:
        """只读列出当前账号自己创建的收藏夹，包括私密收藏夹。"""
        return call(service.list_bilibili_favorite_folders)

    @mcp.tool()
    def list_bilibili_favorite_videos(
        media_id: int, page: int = 1, page_size: int = 20,
        keyword: str | None = None, order: str = "mtime",
    ) -> dict:
        """只读分页读取当前账号自己创建的收藏夹视频；不修改收藏。"""
        return call(service.list_bilibili_favorite_videos, media_id, page, page_size, keyword, order)

    @mcp.tool()
    def list_bilibili_liked_videos() -> dict:
        """只读读取当前账号最近点赞的视频；B站接口通常只返回最近 20 条。"""
        return call(service.list_bilibili_liked_videos)

    @mcp.tool()
    def get_video_info(video: str) -> dict:
        """读取可访问的 B站视频基本信息。"""
        return call(service.get_video_info, video)

    @mcp.tool()
    def get_video_pages(video: str, offset: int = 0, limit: int = 100) -> dict:
        """分页列出视频分P。"""
        return call(service.get_video_pages, video, offset, limit)

    @mcp.tool()
    def get_video_subtitle_tracks(video: str, page: int | None = None) -> dict:
        """查询字幕轨道，不返回带签名的字幕链接。"""
        return call(service.get_video_subtitle_tracks, video, page)

    @mcp.tool()
    def get_video_transcript(
        video: str, page: int | None = None, language: str | None = None,
        max_segments: int = 100, offset: int = 0,
        start_seconds: float | None = None, end_seconds: float | None = None, track_id: str | None = None,
    ) -> dict:
        """分页读取有权访问的字幕片段，保留时间戳。"""
        return call(
            service.get_video_transcript, video, page, language, max_segments,
            offset, start_seconds, end_seconds, track_id,
        )

    @mcp.tool()
    def search_transcript(
        video: str, query: str, page: int | None = None,
        language: str | None = None, max_results: int = 20, context: int = 1, track_id: str | None = None,
    ) -> dict:
        """关键词搜索、上下文与原视频时间定位。"""
        return call(service.search_transcript, video, query, page, language, max_results, context, track_id)

    @mcp.tool()
    def get_video_storyboard(video: str, page: int | None = None) -> dict:
        """读取指定分P已有的关键帧拼图与时间索引；不下载视频。"""
        return call(service.get_video_storyboard, video, page)

    @mcp.tool()
    def get_video_danmaku(
        video: str, page: int | None = None,
        segment_index: int = 1, max_items: int = 500,
    ) -> dict:
        """读取单个有界弹幕 Protobuf 分段，保留 progress_ms；不读取发送者哈希。"""
        return call(service.get_video_danmaku, video, page, segment_index, max_items)

    @mcp.tool()
    def get_video_comments(
        video: str, video_page: int | None = None,
        page_size: int = 20, cursor_next: int = 0,
    ) -> dict:
        """读取旧版公开评论分页接口；该接口可能已弃用，不自动切换到 WBI 端点；只读，不发布、点赞或删除评论。"""
        return call(service.get_video_comments, video, video_page, page_size, cursor_next)

    @mcp.tool()
    def summarize_subtitle_excerpt_with_gemini(
        subtitle_text: str,
        confirm_external_processing: bool = False,
        model: str = "gemini-3.6-flash",
    ) -> dict:
        """可选学习摘要。仅处理用户明确传入的字幕摘录；会发送到 EveryInfra Gemini API，必须对本次外发取得明确授权。"""
        return call(
            service.summarize_subtitle_excerpt_with_gemini,
            subtitle_text,
            confirm_external_processing,
            model,
        )

    @mcp.tool()
    def export_video_notes(
        video: str, page: int | None = None, language: str | None = None,
        offset: int = 0, max_segments: int = 100, track_id: str | None = None,
    ) -> dict:
        """输出分页字幕片段供学习笔记整理，不自动生成全文。"""
        return call(service.export_video_notes, video, page, language, offset, max_segments, track_id)

    @mcp.tool()
    def export_video_subtitles(
        video: str, page: int | None = None, language: str | None = None,
        output_format: str = "srt", offset: int = 0, max_segments: int = 100,
    ) -> dict:
        """将有权访问的字幕分页导出为 SRT 或 WebVTT。"""
        return call(service.export_video_subtitles, video, page, language, output_format, offset, max_segments)

    @mcp.tool()
    def import_timestamped_subtitles(
        subtitle_text: str, query: str | None = None, max_segments: int = 100,
        offset: int = 0, input_format: str = "srt",
    ) -> dict:
        """导入用户提供的 SRT 或 WebVTT 字幕。"""
        return call(service.import_timestamped_subtitles, subtitle_text, query, max_segments, offset, input_format)

    @mcp.tool()
    def import_native_subtitle_json(
        subtitle_json: str, query: str | None = None,
        max_segments: int = 100, offset: int = 0,
    ) -> dict:
        """导入用户有权取得的 B站原生字幕 JSON 文件，不访问网络。"""
        return call(service.import_native_subtitle_json, subtitle_json, query, max_segments, offset)

    @mcp.tool()
    def get_subtitle_cache_status() -> dict:
        """查看当前进程内缓存统计，不返回视频或账号数据。"""
        return call(service.cache_status)

    return mcp


class BearerAuth:
    """Small constant-time bearer-token guard for the local HTTP development server."""

    def __init__(self, app, token: str):
        self.app = app
        self.expected = ("Bearer " + token).encode("ascii")

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http":
            supplied = dict(scope.get("headers", [])).get(b"authorization", b"")
            if not hmac.compare_digest(supplied, self.expected):
                body = b"Unauthorized"
                await send({
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"text/plain; charset=utf-8"),
                        (b"content-length", str(len(body)).encode("ascii")),
                    ],
                })
                await send({"type": "http.response.body", "body": body})
                return
        await self.app(scope, receive, send)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--port", type=int, default=int(os.environ.get("BILIBILI_MCP_PORT", "8765")))
    args = parser.parse_args()

    if args.transport == "stdio":
        build_server(StudyService(HttpClient())).run(transport="stdio")
        return

    if not 1024 <= args.port <= 65535:
        parser.error("HTTP 端口必须在 1024 至 65535 之间")
    token = os.environ.get("MCP_BEARER_TOKEN", "")
    if len(token) < 24 or not token.isascii() or any(char.isspace() for char in token):
        parser.error("HTTP 模式必须设置至少 24 位、不含空白的 ASCII MCP_BEARER_TOKEN")

    try:
        import uvicorn
    except ImportError:
        parser.error("HTTP 模式需要安装 MCP 依赖：python -m pip install -e '.[mcp]'")

    server = build_server(StudyService(HttpClient()), port=args.port)
    app = BearerAuth(server.streamable_http_app(), token)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
