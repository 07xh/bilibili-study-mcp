"""Original implementation based on publicly documented response shapes."""
from __future__ import annotations
import json
import math
import re
from dataclasses import dataclass, asdict
from urllib.parse import urlsplit, urlunsplit, parse_qs

MAX_BYTES = 4 * 1024 * 1024
MAX_SEGMENTS = 20_000
MAX_TEXT = 8_000
MAX_PAGE_SIZE = 300
MAX_TRACKS = 64

class StudyError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code

    def result(self):
        return {"status": self.code, "message": str(self)}

@dataclass(frozen=True)
class Video:
    bvid: str
    aid: int
    cid: int
    page: int
    title: str
    duration: float | None

@dataclass(frozen=True)
class Track:
    id: str
    language: str
    label: str
    url: str
    protocol: str
    source: str = "bilibili_player_v2"
    url_binding: str = "player_metadata"
    ai_status: int | None = None
    ai_type: int | None = None

    def public(self):
        result = {
            "id": self.id, "track_id": self.id, "language": self.language,
            "label": self.label,
            "kind": "platform_ai" if self.language.startswith("ai-") else "platform_other",
            "protocol": self.protocol, "source": self.source,
            "url_binding": self.url_binding,
        }
        if self.ai_status is not None:
            result["ai_status"] = self.ai_status
        if self.ai_type is not None:
            result["ai_type"] = self.ai_type
        return result

@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str


def fail(code, message):
    raise StudyError(code, message)


def _check_text_size(text, limit, label):
    if not isinstance(text, str):
        fail("invalid_input", f"{label}必须是文本")
    if len(text) > limit:
        fail("resource_limit", f"{label}超过大小限制")
    total = 0
    try:
        for start in range(0, len(text), 8192):
            total += len(text[start:start + 8192].encode("utf-8"))
            if total > limit:
                fail("resource_limit", f"{label}超过大小限制")
    except UnicodeEncodeError:
        fail("invalid_input", f"{label}文本编码无效")


def parse_video(value: str, page: int | None = None) -> tuple[str, int]:
    if not isinstance(value, str) or len(value) > 500:
        fail("invalid_input", "无效的视频标识")
    value = value.strip()
    selected = 1
    if re.fullmatch(r"BV[A-Za-z0-9]{10}", value):
        bvid = value
    else:
        try:
            u = urlsplit(value)
            if u.scheme != "https" or u.hostname not in {"www.bilibili.com", "bilibili.com"} or u.username or u.password or u.port is not None:
                fail("invalid_input", "仅支持 BV 号和 B站完整 HTTPS 视频链接")
            m = re.fullmatch(r"/video/(BV[A-Za-z0-9]{10})/?", u.path)
            if not m:
                fail("invalid_input", "视频链接无效")
            bvid = m.group(1)
            p = parse_qs(u.query).get("p", ["1"])
            if len(p) != 1:
                fail("invalid_input", "分P参数重复")
            selected = int(p[0])
        except (ValueError, TypeError):
            fail("invalid_input", "视频链接或分P参数无效")
    selected = selected if page is None else page
    if type(selected) is not int or not 1 <= selected <= 10_000:
        fail("invalid_input", "分P必须为1至10000之间的整数")
    return bvid, selected


def positive_id(value):
    if type(value) is not int or value <= 0:
        fail("upstream_format_error", "视频标识缺失或异常")
    return value


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        fail("upstream_format_error", "无效时间戳")
    return float(value)


def normalize_tracks(items, protocol):
    if not isinstance(items, list) or len(items) > MAX_TRACKS:
        fail("upstream_format_error", "字幕轨道结构或数量异常")
    tracks = []
    source = {"json": "bilibili_player_v2", "protobuf": "bilibili_protobuf"}.get(protocol, protocol)
    binding = {"json": "player_metadata", "protobuf": "protobuf_metadata"}.get(protocol, "metadata_only")
    for item in items:
        if not isinstance(item, dict):
            fail("upstream_format_error", "字幕轨道结构异常")
        lan, url = item.get("lan"), item.get("subtitle_url")
        if not isinstance(lan, str) or not 1 <= len(lan) <= 64 or not isinstance(url, str) or not url:
            fail("upstream_format_error", "字幕轨道字段缺失")
        identifier = item.get("id_str") or item.get("id") or lan
        label = item.get("lan_doc") or lan
        tracks.append(Track(str(identifier)[:128], lan, str(label)[:128], url, protocol, source, binding))
    return tracks


def normalize_dm_view_url(url, aid, cid):
    """Normalize a dm-view subtitle URL and classify its binding to the requested video."""
    aid, cid = positive_id(aid), positive_id(cid)
    if not isinstance(url, str) or not 1 <= len(url) <= 4096:
        fail("upstream_format_error", "dm-view 字幕地址缺失或异常")
    if any(ord(char) < 32 or ord(char) == 127 or char.isspace() for char in url) or chr(92) in url:
        fail("unsafe_url", "dm-view 字幕地址格式无效")
    if url.startswith("//"):
        url = "https:" + url
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        if (
            parts.scheme not in {"http", "https"}
            or host not in {"aisubtitle.hdslb.com", "subtitle.bilibili.com"}
            or parts.username is not None or parts.password is not None
            or parts.port is not None or parts.fragment
        ):
            fail("unsafe_url", "dm-view 字幕地址不在允许的 B站 CDN 范围内")
    except ValueError:
        fail("unsafe_url", "dm-view 字幕地址格式无效")

    binding = "dm_view_metadata_only"
    production_prefix = "/bfs/ai_subtitle/prod/"
    if host == "aisubtitle.hdslb.com" and parts.path.startswith(production_prefix):
        object_name = parts.path[len(production_prefix):]
        expected_prefix = f"{aid}{cid}"
        if object_name.startswith(expected_prefix):
            digest = object_name[len(expected_prefix):]
            if not re.fullmatch(r"[0-9a-fA-F]{32}", digest):
                fail("subtitle_binding_unverified", "AI 字幕对象名摘要格式无法验证")
            binding = "aid_cid_prefix_digest_shape_verified"
        elif re.fullmatch(r"[0-9]+[0-9a-fA-F]{32}", object_name):
            fail("subtitle_binding_mismatch", "字幕地址与当前视频分P不匹配")
    normalized = urlunsplit(("https", host, parts.path, parts.query, ""))
    return normalized, binding


def normalize_dm_view_tracks(items, aid, cid):
    if not isinstance(items, list) or len(items) > MAX_TRACKS:
        fail("upstream_format_error", "dm-view 字幕轨道结构或数量异常")
    tracks = []
    for item in items:
        if not isinstance(item, dict):
            fail("upstream_format_error", "dm-view 字幕轨道结构异常")
        lan = item.get("lan")
        label = item.get("lan_doc") or lan
        if not isinstance(lan, str) or not 1 <= len(lan) <= 64:
            fail("upstream_format_error", "dm-view 字幕语言字段缺失")
        if not isinstance(label, str):
            fail("upstream_format_error", "dm-view 字幕名称字段异常")
        url, binding = normalize_dm_view_url(item.get("subtitle_url"), aid, cid)
        identifier = item.get("id_str") or item.get("id") or lan
        if type(identifier) not in (str, int) or not 1 <= len(str(identifier)) <= 96:
            fail("upstream_format_error", "dm-view 字幕轨道 ID 异常")
        ai_status, ai_type = item.get("ai_status"), item.get("ai_type")
        if ai_status is not None and type(ai_status) is not int:
            fail("upstream_format_error", "dm-view AI 字幕状态字段异常")
        if ai_type is not None and type(ai_type) is not int:
            fail("upstream_format_error", "dm-view AI 字幕类型字段异常")
        tracks.append(Track(
            "dm-view:" + str(identifier), lan, label[:128], url, "dm_view",
            "bilibili_dm_view", binding, ai_status, ai_type,
        ))
    return tracks


def merge_tracks(*groups):
    # IDs are not guaranteed to be cross-protocol identifiers. Preserve distinct
    # same-language tracks while deduplicating identical language + source URL.
    out = {}
    for group in groups:
        for t in group:
            out.setdefault((t.language, t.url.removeprefix("https:") if t.url.startswith("https://") else t.url), t)
    if len(out) > MAX_TRACKS:
        fail("resource_limit", "字幕轨道过多")
    return list(out.values())


def choose_track(tracks, language=None, track_id=None):
    if track_id is not None and (not isinstance(track_id, str) or not 1 <= len(track_id.strip()) <= 128):
        fail("invalid_input", "字幕轨道 ID 必须为 1 至 128 个字符")
    if not tracks:
        fail("no_subtitle", "已成功读取的接口未返回字幕轨道")
    if track_id is not None:
        matching = [t for t in tracks if t.id == track_id.strip()
                    and (language is None or t.language == language)]
        if not matching:
            fail("track_unavailable", "指定轨道不存在或语言不匹配")
        if len(matching) > 1:
            fail("track_ambiguous", "指定轨道 ID 有多个匹配，请进一步指定语言")
        return matching[0]
    if language is not None:
        match = [t for t in tracks if t.language == language]
        if not match:
            fail("language_unavailable", "指定语言不存在；请先查看字幕轨道")
        return match[0]
    def rank(track):
        language = track.language
        ai = language.startswith("ai-")
        base = language[3:] if ai else language
        if base in {"zh", "zh-Hans", "zh-CN"}:
            base_rank = 0
        elif base == "zh-Hant":
            base_rank = 1
        elif base == "en":
            base_rank = 2
        else:
            base_rank = 3
        source_rank = 0 if track.source == "bilibili_dm_view" else 1
        binding_rank = 0 if track.url_binding == "aid_cid_prefix_digest_shape_verified" else 1
        return (base_rank, source_rank, binding_rank, 1 if ai else 0)
    return min(tracks, key=rank)


def normalize_body(payload, duration=None):
    if not isinstance(payload, dict) or not isinstance(payload.get("body"), list):
        fail("upstream_format_error", "字幕正文结构异常")
    raw = payload["body"]
    if not raw:
        fail("empty_subtitle", "字幕轨道正文为空")
    if len(raw) > MAX_SEGMENTS:
        fail("resource_limit", "字幕段数超限")
    out = []
    warnings = []
    previous = -1.0
    for item in raw:
        if not isinstance(item, dict):
            fail("upstream_format_error", "字幕段结构异常")
        start, end = number(item.get("from")), number(item.get("to"))
        text = item.get("content")
        if start < 0 or end <= start or not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
            fail("upstream_format_error", "字幕段时间或文本异常")
        if start < previous and "out_of_order" not in warnings:
            warnings.append("out_of_order")
        previous = start
        out.append(Segment(start, end, text))
    if duration is not None and max(s.end for s in out) > duration + 5:
        warnings.append("exceeds_video_duration")
    return out, warnings


def segment_page(segments, offset=0, limit=MAX_PAGE_SIZE, start_seconds=None, end_seconds=None):
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= MAX_PAGE_SIZE:
        fail("invalid_input", "分页参数无效")
    for bound in (start_seconds, end_seconds):
        if bound is not None and (type(bound) not in (int, float) or not math.isfinite(bound) or bound < 0):
            fail("invalid_input", "时间范围无效")
    if start_seconds is not None and end_seconds is not None and start_seconds > end_seconds:
        fail("invalid_input", "起始时间不能大于结束时间")
    chosen = [s for s in segments if (start_seconds is None or s.end >= start_seconds) and (end_seconds is None or s.start <= end_seconds)]
    result = []
    size = 0
    for s in chosen[offset:offset+limit]:
        item = asdict(s)
        size += len(json.dumps(item, ensure_ascii=False).encode())
        if size > 180_000:
            break
        result.append(item)
    end = offset + len(result)
    return {"segments": result, "total_segments": len(chosen), "returned_segments": len(result),
            "next_offset": end if end < len(chosen) else None, "truncated": end < len(chosen)}


def search_segments(segments, query, context=1, max_results=20):
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 150:
        fail("invalid_input", "关键词长度无效")
    if type(context) is not int or not 0 <= context <= 5 or type(max_results) is not int or not 1 <= max_results <= 100:
        fail("invalid_input", "搜索参数无效")
    indices = [i for i, s in enumerate(segments) if query.casefold() in s.text.casefold()]
    matches = []
    used = 0
    for i in indices[:max_results]:
        item = {"match": asdict(segments[i]), "context": [asdict(s) for s in segments[max(0,i-context):i+context+1]]}
        used += len(json.dumps(item, ensure_ascii=False).encode())
        if used > 180_000:
            break
        matches.append(item)
    return {"total_matches": len(indices), "matches": matches, "truncated": len(matches) < len(indices)}


def import_srt(text):
    _check_text_size(text, MAX_BYTES, "字幕输入")
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    pattern = re.compile(r"(\d{1,4}:\d{2}:\d{2}[,.]\d{3})\s+-->\s+(\d{1,4}:\d{2}:\d{2}[,.]\d{3})(?:\s+.*)?")
    def seconds(s):
        h, m, sec = s.replace(",", ".").split(":")
        if int(m) >= 60 or float(sec) >= 60:
            fail("invalid_input", "字幕时间戳无效")
        return int(h)*3600 + int(m)*60 + float(sec)
    body = []
    for block in re.split(r"\n[ \t]*\n", text.strip()):
        lines = block.splitlines()
        if lines and lines[0].strip() == "WEBVTT":
            continue
        if lines and lines[0].strip().isdigit():
            lines = lines[1:]
        if not lines:
            continue
        m = pattern.fullmatch(lines[0].strip())
        if not m or len(lines) < 2:
            fail("invalid_input", "不支持或损坏的字幕段")
        body.append({"from": seconds(m[1]), "to": seconds(m[2]), "content": "\n".join(lines[1:])})
        if len(body) > MAX_SEGMENTS:
            fail("resource_limit", "字幕段数超限")
    return normalize_body({"body": body})


_VTT_TIME = re.compile(r"(?:(\d{2,}):)?([0-5]\d):([0-5]\d)\.(\d{3})")
_VTT_CUE = re.compile(r"^((?:\d{2,}:)?[0-5]\d:[0-5]\d\.\d{3})\s+-->\s+((?:\d{2,}:)?[0-5]\d:[0-5]\d\.\d{3})(?:\s+.*)?$")

def _vtt_seconds(value):
    match = _VTT_TIME.fullmatch(value)
    if not match:
        fail("invalid_input", "WebVTT 时间戳无效")
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2))
    seconds = int(match.group(3))
    millis = int(match.group(4))
    return hours * 3600 + minutes * 60 + seconds + millis / 1000


def import_vtt(text):
    """Parse a bounded WebVTT document with optional cue identifiers/settings."""
    _check_text_size(text, MAX_BYTES, "WebVTT 字幕")
    normalized = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    if not lines or not re.fullmatch(r"WEBVTT(?:[ \t].*)?", lines[0]):
        fail("invalid_input", "WebVTT 文件缺少 WEBVTT 文件头")
    try:
        header_end = next(i for i, line in enumerate(lines) if i > 0 and not line.strip())
        lines = lines[header_end + 1:]
    except StopIteration:
        lines = []
    blocks = re.split(r"\n[ \t]*\n", "\n".join(lines).strip()) if lines else []
    body = []
    for block in blocks:
        cue = [line.rstrip() for line in block.splitlines()]
        if not cue or cue[0].startswith(("NOTE", "STYLE", "REGION")):
            continue
        timing_index = 0 if "-->" in cue[0] else 1
        if timing_index >= len(cue):
            fail("invalid_input", "WebVTT 字幕段缺少时间轴")
        match = _VTT_CUE.fullmatch(cue[timing_index].strip())
        if not match or timing_index + 1 >= len(cue):
            fail("invalid_input", "WebVTT 字幕段格式无效")
        body.append({"from": _vtt_seconds(match.group(1)), "to": _vtt_seconds(match.group(2)),
                     "content": "\n".join(cue[timing_index + 1:])})
        if len(body) > MAX_SEGMENTS:
            fail("resource_limit", "字幕段数超限")
    return normalize_body({"body": body})


def format_subtitles(segments, output_format="srt"):
    """Format a bounded list of normalized Segment objects as SRT or WebVTT."""
    if output_format not in {"srt", "vtt"}:
        fail("invalid_input", "导出格式仅支持 srt 或 vtt")
    blocks = []
    for index, segment in enumerate(segments, 1):
        def stamp(value):
            millis = int(round(value * 1000))
            hours, remainder = divmod(millis, 3_600_000)
            minutes, remainder = divmod(remainder, 60_000)
            seconds, milliseconds = divmod(remainder, 1000)
            separator = "," if output_format == "srt" else "."
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}{separator}{milliseconds:03d}"
        timing = f"{stamp(segment.start)} --> {stamp(segment.end)}"
        if output_format == "srt":
            blocks.append(f"{index}\n{timing}\n{segment.text}")
        else:
            blocks.append(f"{timing}\n{segment.text}")
    output = "\n\n".join(blocks) + ("\n" if blocks else "")
    if output_format == "vtt":
        output = "WEBVTT\n\n" + output
    if len(output.encode("utf-8")) > 180_000:
        fail("resource_limit", "字幕导出结果超限，请缩小分页范围")
    return output


def import_bilibili_json(text):
    """Parse a user-supplied Bilibili subtitle JSON document; performs no network access."""
    _check_text_size(text, MAX_BYTES, "字幕 JSON")
    try:
        payload = json.loads(text.lstrip("\ufeff"))
    except json.JSONDecodeError:
        fail("invalid_input", "字幕 JSON 格式无效")
    except RecursionError:
        fail("resource_limit", "字幕 JSON 嵌套层级超限")
    return normalize_body(payload)


def import_bilibili_json(text):
    """Parse a user-supplied Bilibili subtitle JSON document; performs no network access."""
    _check_text_size(text, MAX_BYTES, "字幕 JSON")
    try:
        payload = json.loads(text.lstrip("\ufeff"))
    except json.JSONDecodeError:
        fail("invalid_input", "字幕 JSON 格式无效")
    except RecursionError:
        fail("resource_limit", "字幕 JSON 嵌套层级超限")
    return normalize_body(payload)
