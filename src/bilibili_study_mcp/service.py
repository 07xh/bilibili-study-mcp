"""Study operations with bounded process-local caching."""
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
import math
from urllib.parse import urlsplit

from .cache import TTLCache
from .core import (
    Video, StudyError, fail, parse_video, positive_id, normalize_tracks,
    merge_tracks, choose_track, normalize_dm_view_tracks, normalize_body, segment_page, search_segments,
    import_srt, import_vtt, import_bilibili_json, format_subtitles,
)
from .protobuf import parse_tracks
from .danmaku import parse_danmaku_segment
from .gemini import GeminiClient
from .account import AccountService


class StudyService:
    def __init__(self, client, *, enable_protobuf=False, gemini_client=None):
        self.client = client
        self.enable_protobuf = enable_protobuf
        self.gemini_client = gemini_client or GeminiClient()
        self.account = AccountService(client)
        # Per-instance only: never share authenticated cache entries across users.
        self._metadata_cache = TTLCache(max_entries=128, ttl_seconds=60)
        self._track_cache = TTLCache(max_entries=128, ttl_seconds=20)
        self._body_cache = TTLCache(max_entries=64, ttl_seconds=90)

    def start_bilibili_qr_login(self):
        return self.account.start_qr_login()

    def poll_bilibili_qr_login(self):
        return self.account.poll_qr_login()

    def get_bilibili_account(self):
        return self.account.get_account()

    def logout_bilibili_account(self):
        return self.account.logout()

    def list_bilibili_favorite_folders(self):
        return self.account.list_favorite_folders()

    def list_bilibili_favorite_videos(self, media_id, page=1, page_size=20, keyword=None, order="mtime"):
        return self.account.list_favorite_videos(
            media_id, page=page, page_size=page_size, keyword=keyword, order=order
        )

    def list_bilibili_liked_videos(self):
        return self.account.list_liked_videos()

    def _metadata(self, video, page=None):
        bvid, selected = parse_video(video, page)
        key = (getattr(self.client, "cache_scope", "anonymous"), bvid, selected)
        cached = self._metadata_cache.get(key)
        if cached is not None:
            v, pages = cached
            return v, deepcopy(pages)

        data = self.client.api_json("/x/web-interface/view", {"bvid": bvid})
        if data.get("bvid") != bvid:
            fail("upstream_format_error", "视频身份不一致")
        aid = positive_id(data.get("aid"))
        raw = data.get("pages")
        if not isinstance(raw, list) or not raw or len(raw) > 10000:
            fail("upstream_format_error", "分P数据缺失或异常")
        pages = []
        seen = set()
        for i, row in enumerate(raw, 1):
            if not isinstance(row, dict) or row.get("page") != i:
                fail("upstream_format_error", "分P序号异常")
            cid = positive_id(row.get("cid"))
            if cid in seen:
                fail("upstream_format_error", "重复 cid")
            seen.add(cid)
            duration = row.get("duration")
            if type(duration) not in (int, float) or not math.isfinite(duration) or duration <= 0:
                duration = None
            pages.append({"page": i, "cid": cid, "title": str(row.get("part") or "")[:512], "duration": duration})
        if selected > len(pages):
            fail("page_out_of_range", "分P超出实际范围")
        p = pages[selected - 1]
        title = str(data.get("title") or bvid)[:512]
        result = (Video(bvid, aid, p["cid"], selected, title, p["duration"]), pages)
        self._metadata_cache.set(key, result)
        return result[0], deepcopy(result[1])

    def get_video_info(self, video):
        v, pages = self._metadata(video)
        return {"status": "ok", **asdict(v), "page_count": len(pages)}

    def get_video_pages(self, video, offset=0, limit=100):
        v, pages = self._metadata(video)
        if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 300:
            fail("invalid_input", "分页参数无效")
        return {
            "status": "ok", "bvid": v.bvid, "pages": pages[offset:offset + limit],
            "total_pages": len(pages),
            "next_offset": offset + limit if offset + limit < len(pages) else None,
        }

    def _tracks(self, v):
        cache_key = (getattr(self.client, "cache_scope", "anonymous"), v.bvid, v.cid, self.enable_protobuf)
        cached = self._track_cache.get(cache_key)
        if cached is not None:
            return cached

        # dm-view is the primary native-subtitle source. It is deliberately
        # anonymous; a restricted response is terminal and never triggers a
        # second endpoint attempt.
        dm_data = self.client.api_json(
            "/x/v2/dm/view", {"aid": v.aid, "oid": v.cid, "type": 1},
            anonymous=True, referer=f"https://www.bilibili.com/video/{v.bvid}/",
        )
        metadata = dm_data.get("subtitle")
        if metadata is None:
            tracks = []
        elif isinstance(metadata, dict) and isinstance(metadata.get("subtitles"), list):
            tracks = normalize_dm_view_tracks(metadata["subtitles"], v.aid, v.cid)
        else:
            fail("upstream_format_error", "dm-view 字幕元数据结构异常")

        protocols = ["dm_view"]
        protocol_errors = []
        # The legacy player JSON endpoint is used only when dm-view completed
        # successfully but returned no tracks. It is not a fallback for denials.
        if not tracks:
            protocols.append("json")
            data = self.client.api_json("/x/player/v2", {"aid": v.aid, "cid": v.cid})
            metadata = data.get("subtitle")
            if metadata is None:
                tracks = []
            elif isinstance(metadata, dict) and isinstance(metadata.get("subtitles"), list):
                tracks = normalize_tracks(metadata["subtitles"], "json")
            else:
                fail("upstream_format_error", "JSON 字幕元数据结构异常")

        if self.enable_protobuf:
            protocols.append("protobuf")
            try:
                raw = self.client.api_binary("/x/v2/subtitle/web/view", {
                    "oid": v.cid, "pid": v.aid, "type": 1,
                    "context_ext": json.dumps({"video_type": 1}, separators=(",", ":")),
                    "cur_production_type": 0, "preferred_language": "ai-zh",
                    "playlist_switch": 0,
                })
                proto_tracks = normalize_tracks(parse_tracks(raw), "protobuf")
                tracks = merge_tracks(tracks, proto_tracks)
            except StudyError as exc:
                if not tracks:
                    raise
                protocol_errors.append({
                    "protocol": "protobuf", "status": exc.code,
                    "message": str(exc),
                })

        result = (tracks, protocols, protocol_errors, self.enable_protobuf and not protocol_errors)
        if not protocol_errors:
            self._track_cache.set(cache_key, result, ttl_seconds=10 if not tracks else 20)
        return result

    def get_video_subtitle_tracks(self, video, page=None):
        v, _ = self._metadata(video, page)
        tracks, protocols, protocol_errors, all_checked = self._tracks(v)
        status = "partial" if protocol_errors else ("ok" if tracks else "no_subtitle")
        return {
            "status": status, "video": asdict(v), "protocols_checked": protocols,
            "protocol_errors": protocol_errors,
            "tracks": [t.public() for t in tracks],
            "all_supported_protocols_checked": all_checked,
        }

    def _transcript(self, video, page, language, track_id=None):
        v, _ = self._metadata(video, page)
        tracks, protocols, protocol_errors, all_checked = self._tracks(v)
        track = choose_track(tracks, language, track_id)
        # Do not keep a signed subtitle URL in the cache key or in logs.
        url_digest = sha256(track.url.encode("utf-8")).hexdigest()
        cache_key = (getattr(self.client, "cache_scope", "anonymous"), v.bvid, v.cid, track.id, track.language, url_digest)
        cached = self._body_cache.get(cache_key)
        if cached is None:
            body, warnings = normalize_body(self.client.subtitle_json(track.url), v.duration)
            self._body_cache.set(cache_key, (body, warnings))
        else:
            body, warnings = cached
        return v, track, body, warnings, protocols, protocol_errors, all_checked

    def get_video_transcript(self, video, page=None, language=None, max_segments=100,
                             offset=0, start_seconds=None, end_seconds=None, track_id=None):
        v, track, body, warnings, protocols, errors, all_checked = self._transcript(video, page, language, track_id)
        result = segment_page(body, offset, max_segments, start_seconds, end_seconds)
        return {
            "status": "partial" if errors else "ok", "video": asdict(v),
            "track": track.public(), "warnings": warnings, "protocols_checked": protocols,
            "protocol_errors": errors, "all_supported_protocols_checked": all_checked,
            **result,
        }

    def search_transcript(self, video, query, page=None, language=None, max_results=20, context=1, track_id=None):
        v, track, body, warnings, protocols, errors, all_checked = self._transcript(video, page, language, track_id)
        result = search_segments(body, query, context, max_results)
        for row in result["matches"]:
            row["timestamp_url"] = (
                f"https://www.bilibili.com/video/{v.bvid}/?p={v.page}&t={int(row['match']['start'])}"
            )
        return {
            "status": "partial" if errors else "ok", "video": asdict(v),
            "track": track.public(), "warnings": warnings, "protocols_checked": protocols,
            "protocol_errors": errors, "all_supported_protocols_checked": all_checked,
            **result,
        }

    def export_video_notes(self, video, page=None, language=None, offset=0, max_segments=100, track_id=None):
        result = self.get_video_transcript(video, page, language, max_segments, offset, track_id=track_id)
        items = result.pop("segments")
        result["markdown"] = "\n".join(
            f"- [{s['start']:.3f}–{s['end']:.3f}s] {s['text']}" for s in items
        )
        return result

    def export_video_subtitles(self, video, page=None, language=None, output_format="srt",
                               offset=0, max_segments=100):
        if output_format not in {"srt", "vtt"}:
            fail("invalid_input", "导出格式仅支持 srt 或 vtt")
        v, track, body, warnings, protocols, errors, all_checked = self._transcript(video, page, language)
        result = segment_page(body, offset, max_segments)
        selected = body[offset:offset + len(result["segments"])]
        return {
            "status": "partial" if errors else "ok", "video": asdict(v),
            "track": track.public(), "warnings": warnings, "protocols_checked": protocols,
            "protocol_errors": errors, "all_supported_protocols_checked": all_checked,
            "format": output_format, "subtitle_text": format_subtitles(selected, output_format),
            "total_segments": result["total_segments"],
            "returned_segments": result["returned_segments"],
            "next_offset": result["next_offset"], "truncated": result["truncated"],
        }

    def import_timestamped_subtitles(self, subtitle_text, query=None, max_segments=100,
                                     offset=0, input_format="srt"):
        if input_format == "srt":
            body, warnings = import_srt(subtitle_text)
        elif input_format == "vtt":
            body, warnings = import_vtt(subtitle_text)
        else:
            fail("invalid_input", "导入格式仅支持 srt 或 vtt")
        total = len(body)
        if query is not None:
            if not isinstance(query, str) or not 1 <= len(query.strip()) <= 150:
                fail("invalid_input", "关键词无效")
            body = [s for s in body if query.casefold() in s.text.casefold()]
        return {
            "status": "ok", "source": "user_supplied_subtitles",
            "input_format": input_format, "segment_count": total, "warnings": warnings,
            **segment_page(body, offset, max_segments),
        }

    def import_native_subtitle_json(self, subtitle_json, query=None, max_segments=100, offset=0):
        body, warnings = import_bilibili_json(subtitle_json)
        total = len(body)
        if query is not None:
            if not isinstance(query, str) or not 1 <= len(query.strip()) <= 150:
                fail("invalid_input", "关键词无效")
            body = [segment for segment in body if query.casefold() in segment.text.casefold()]
        return {
            "status": "ok", "source": "user_supplied_bilibili_subtitle_json",
            "segment_count": total, "warnings": warnings,
            **segment_page(body, offset, max_segments),
        }

    @staticmethod
    def _storyboard_url(value):
        if not isinstance(value, str) or not value or len(value) > 4096:
            fail("upstream_format_error", "关键帧图片地址无效")
        if value.startswith("//"):
            value = "https:" + value
        try:
            parts = urlsplit(value)
            host = (parts.hostname or "").lower().rstrip(".")
            allowed = host == "hdslb.com" or host.endswith(".hdslb.com")
            if (
                parts.scheme != "https" or not allowed
                or parts.username is not None or parts.password is not None
                or (parts.port is not None and parts.port != 443) or parts.fragment or "\\" in value
            ):
                fail("upstream_format_error", "关键帧图片地址不在允许的 B站 CDN 域名内")
        except ValueError:
            fail("upstream_format_error", "关键帧图片地址格式无效")
        return value

    def get_video_storyboard(self, video, page=None):
        v, _ = self._metadata(video, page)
        # index=1 is required to ask the web API for the timestamp array.
        data = self.client.api_json(
            "/x/player/videoshot", {"bvid": v.bvid, "cid": v.cid, "index": 1}
        )

        interval = data.get("interval")
        if interval is not None and (
            type(interval) not in (int, float) or not math.isfinite(interval)
            or interval <= 0 or interval > 3600
        ):
            fail("upstream_format_error", "关键帧间隔数据异常")

        raw_indexes = data.get("index") or []
        if not isinstance(raw_indexes, list) or len(raw_indexes) > 10000:
            fail("upstream_format_error", "关键帧时间索引结构或数量异常")
        timestamps = []
        for value in raw_indexes:
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                fail("upstream_format_error", "关键帧时间戳异常")
            timestamps.append(float(value))

        raw_images = data.get("image") or []
        if not isinstance(raw_images, list) or len(raw_images) > 100:
            fail("upstream_format_error", "关键帧拼图地址结构或数量异常")
        images = [self._storyboard_url(value) for value in raw_images]

        def grid_value(key):
            value = data.get(key)
            if value is None:
                return None
            if type(value) is not int or not 1 <= value <= 1000:
                fail("upstream_format_error", "关键帧拼图尺寸数据异常")
            return value

        columns = grid_value("img_x_len")
        rows = grid_value("img_y_len")
        cell_width = grid_value("img_x_size")
        cell_height = grid_value("img_y_size")
        warnings = []
        if timestamps and not images:
            warnings.append("上游返回时间索引但没有关键帧拼图地址")
        elif images and not timestamps:
            warnings.append("上游返回关键帧拼图但没有时间索引")
        elif not timestamps and not images:
            warnings.append("上游没有返回可用关键帧数据")
        if timestamps and images and columns and rows:
            capacity = columns * rows * len(images)
            if len(timestamps) > capacity:
                warnings.append("时间索引数量超过按图集尺寸推算的容量；保留数据并标记待核验")

        return {
            "status": "partial" if warnings else "ok",
            "video": asdict(v),
            "page": v.page,
            "interval_seconds": float(interval) if interval is not None else None,
            "image_grid": {
                "columns": columns,
                "rows": rows,
                "cell_width": cell_width,
                "cell_height": cell_height,
            },
            "timestamps_seconds": timestamps,
            "contact_sheet_urls": images,
            "frame_count": len(timestamps),
            "contact_sheet_count": len(images),
            "warnings": warnings,
        }

    def get_video_danmaku(self, video, page=None, segment_index=1, max_items=500):
        if type(segment_index) is not int or not 1 <= segment_index <= 10:
            fail("invalid_input", "segment_index 必须为 1 至 10 的整数")
        if type(max_items) is not int or not 1 <= max_items <= 2000:
            fail("invalid_input", "max_items 必须为 1 至 2000 的整数")
        v, _ = self._metadata(video, page)
        raw = self.client.api_binary(
            "/x/v2/dm/web/seg.so",
            {"type": 1, "oid": v.cid, "segment_index": segment_index},
        )
        items, diagnostics = parse_danmaku_segment(raw, max_items=max_items)
        return {
            "status": "partial" if diagnostics.truncated or diagnostics.warning else "ok",
            "video": asdict(v),
            "page": v.page,
            "segment_index": segment_index,
            "items": [item.public() for item in items],
            "returned_items": len(items),
            "truncated": diagnostics.truncated,
            "diagnostics": diagnostics.public(),
        }

    @staticmethod
    def _comment_integer(value, label, *, maximum=(2**63 - 1)):
        if type(value) is int:
            parsed = value
        elif isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 19:
            parsed = int(value)
        else:
            fail("upstream_format_error", f"{label}字段格式异常")
        if not 0 <= parsed <= maximum:
            fail("upstream_format_error", f"{label}字段超出范围")
        return parsed

    @staticmethod
    def _comment_text(value, label, maximum):
        if value is None:
            return None, False
        if not isinstance(value, str):
            fail("upstream_format_error", f"{label}字段格式异常")
        if len(value) > maximum:
            return value[:maximum], True
        return value, False

    def get_video_comments(self, video, video_page=None, page_size=20, cursor_next=0):
        if type(page_size) is not int or not 1 <= page_size <= 20:
            fail("invalid_input", "page_size 必须为 1 至 20 的整数")
        if type(cursor_next) is not int or not 0 <= cursor_next <= 2**63 - 1:
            fail("invalid_input", "cursor_next 必须为非负整数")
        v, _ = self._metadata(video, video_page)
        data = self.client.api_json("/x/v2/reply/main", {
            "oid": v.aid, "type": 1, "ps": page_size, "next": cursor_next,
        })
        raw_comments = data.get("replies") or []
        if not isinstance(raw_comments, list) or len(raw_comments) > 100:
            fail("upstream_format_error", "评论列表结构或数量异常")
        warnings = []
        comments = []
        for item in raw_comments[:page_size]:
            if not isinstance(item, dict):
                fail("upstream_format_error", "评论条目结构异常")
            member = item.get("member") or {}
            content = item.get("content") or {}
            if not isinstance(member, dict) or not isinstance(content, dict):
                fail("upstream_format_error", "评论用户或正文结构异常")
            user, user_truncated = self._comment_text(member.get("uname"), "评论用户名", 128)
            message, text_truncated = self._comment_text(content.get("message"), "评论正文", 4000)
            rpid = item.get("rpid")
            if type(rpid) is int and rpid >= 0:
                rpid = str(rpid)
            elif isinstance(rpid, str) and rpid.isascii() and rpid.isdecimal() and len(rpid) <= 32:
                pass
            else:
                if rpid is not None:
                    warnings.append("存在格式异常的评论 ID，已将该 ID 标记为空")
                rpid = None
            comments.append({
                "rpid": rpid,
                "user": user,
                "text": message,
                "like": self._comment_integer(item.get("like", 0), "评论点赞数"),
                "ctime": self._comment_integer(item.get("ctime", 0), "评论时间"),
                "replies": self._comment_integer(item.get("rcount", 0), "评论回复数"),
                "text_truncated": text_truncated,
                "user_truncated": user_truncated,
            })
        if len(raw_comments) > page_size:
            warnings.append("上游返回评论数超过请求页大小，已截取")
        cursor = data.get("cursor") or {}
        if not isinstance(cursor, dict):
            fail("upstream_format_error", "评论分页游标结构异常")
        is_end = cursor.get("is_end")
        if is_end is not None and type(is_end) is not bool:
            fail("upstream_format_error", "评论分页结束标记异常")
        has_more = None if is_end is None else is_end is False
        next_cursor = None
        raw_next = cursor.get("next")
        if has_more is True:
            try:
                next_cursor = self._comment_integer(raw_next, "评论下一页游标")
            except StudyError:
                warnings.append("上游未提供有效的下一页游标")
                next_cursor = None
            # The legacy endpoint's numeric cursor may increase or decrease
            # depending on ordering; only an identical cursor is certainly stalled.
            if next_cursor is not None and next_cursor == cursor_next:
                warnings.append("上游下一页游标与当前游标相同，已停止继续分页")
                next_cursor = None
        if is_end is None:
            warnings.append("上游未提供分页结束标记，has_more 状态未知")
        if has_more is True and next_cursor is None:
            warnings.append("上游声明还有下一页，但未提供可继续使用的游标")
        raw_count = cursor.get("all_count")
        all_count = None
        if raw_count is not None:
            try:
                all_count = self._comment_integer(raw_count, "评论总数")
            except StudyError:
                warnings.append("上游评论总数字段格式异常")
        return {
            "status": "partial" if warnings else "ok",
            "video": asdict(v),
            "video_page": v.page,
            "comments": comments,
            "has_more": has_more,
            "cursor_next": next_cursor,
            "cursor": {
                "is_end": is_end,
                "next": next_cursor,
                "all_count": all_count,
            },
            "api_notice": "legacy_endpoint_deprecated_no_fallback",
            "warnings": warnings,
        }

    def summarize_subtitle_excerpt_with_gemini(
        self, subtitle_text, confirm_external_processing=False,
        model="gemini-3.6-flash",
    ):
        return self.gemini_client.summarize_subtitle_excerpt(
            subtitle_text,
            confirm_external_processing=confirm_external_processing,
            model=model,
        )

    def cache_status(self):
        return {
            "status": "ok",
            "scope": "process_local_single_service_instance",
            "metadata": self._metadata_cache.stats(),
            "tracks": self._track_cache.stats(),
            "subtitle_bodies": self._body_cache.stats(),
        }
