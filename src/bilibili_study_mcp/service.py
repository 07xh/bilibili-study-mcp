"""Study operations. Access restrictions are never converted to empty tracks."""
from dataclasses import asdict
import json
import math
from .core import (Video, StudyError, fail, parse_video, positive_id, normalize_tracks,
                   merge_tracks, choose_track, normalize_body, segment_page, search_segments, import_srt)
from .protobuf import parse_tracks

class StudyService:
    def __init__(self, client, *, enable_protobuf=False):
        self.client = client
        self.enable_protobuf = enable_protobuf

    def _metadata(self, video, page=None):
        bvid, selected = parse_video(video, page)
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
            if type(duration) not in (int,float) or not math.isfinite(duration) or duration <= 0:
                duration = None
            pages.append({"page": i, "cid": cid, "title": str(row.get("part") or "")[:512], "duration": duration})
        if selected > len(pages):
            fail("page_out_of_range", "分P超出实际范围")
        p = pages[selected-1]
        title = str(data.get("title") or bvid)[:512]
        return Video(bvid, aid, p["cid"], selected, title, p["duration"]), pages

    def get_video_info(self, video):
        v,pages = self._metadata(video)
        return {"status":"ok", **asdict(v), "page_count":len(pages)}

    def get_video_pages(self, video, offset=0, limit=100):
        v,pages = self._metadata(video)
        if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 300:
            fail("invalid_input", "分页参数无效")
        return {"status":"ok", "bvid":v.bvid, "pages":pages[offset:offset+limit], "total_pages":len(pages),
                "next_offset":offset+limit if offset+limit<len(pages) else None}

    def _tracks(self, v):
        # Explicitly authorized, non-WBI legacy JSON endpoint; no signing or
        # anti-bot evasion, no retry/fallback on a denial.
        data = self.client.api_json("/x/player/v2", {"aid":v.aid,"cid":v.cid})
        metadata = data.get("subtitle")
        if not isinstance(metadata, dict) or not isinstance(metadata.get("subtitles"), list):
            fail("upstream_format_error", "JSON 字幕元数据结构异常")
        tracks = normalize_tracks(metadata["subtitles"], "json")
        protocols = ["json"]
        if self.enable_protobuf:
            raw = self.client.api_binary("/x/v2/subtitle/web/view", {"oid":v.cid,"pid":v.aid,"type":1,
                "context_ext":json.dumps({"video_type":1},separators=(",",":")),"cur_production_type":0,
                "preferred_language":"ai-zh","playlist_switch":0})
            tracks = merge_tracks(tracks, normalize_tracks(parse_tracks(raw), "protobuf"))
            protocols.append("protobuf")
        return tracks, protocols

    def get_video_subtitle_tracks(self, video, page=None):
        v,_ = self._metadata(video,page)
        tracks,protocols = self._tracks(v)
        return {"status":"ok" if tracks else "no_subtitle", "video":asdict(v), "protocols_checked":protocols,
                "tracks":[t.public() for t in tracks], "all_supported_protocols_checked": self.enable_protobuf}

    def _transcript(self, video, page, language):
        v,_ = self._metadata(video,page)
        tracks,protocols = self._tracks(v)
        track = choose_track(tracks,language)
        body,warnings = normalize_body(self.client.subtitle_json(track.url),v.duration)
        return v,track,body,warnings,protocols

    def get_video_transcript(self,video,page=None,language=None,max_segments=100,offset=0,start_seconds=None,end_seconds=None):
        v,t,body,warnings,protocols = self._transcript(video,page,language)
        result = segment_page(body,offset,max_segments,start_seconds,end_seconds)
        return {"status":"ok", "video":asdict(v), "track":t.public(), "warnings":warnings,"protocols_checked":protocols,**result}

    def search_transcript(self,video,query,page=None,language=None,max_results=20,context=1):
        v,t,body,warnings,_ = self._transcript(video,page,language)
        result = search_segments(body,query,context,max_results)
        for row in result["matches"]:
            row["timestamp_url"] = f"https://www.bilibili.com/video/{v.bvid}/?p={v.page}&t={int(row['match']['start'])}"
        return {"status":"ok","video":asdict(v),"track":t.public(),"warnings":warnings,**result}

    def export_video_notes(self,video,page=None,language=None,offset=0,max_segments=100):
        # A bounded excerpt, not an automatic full copyrighted-video reproduction.
        result = self.get_video_transcript(video,page,language,max_segments,offset)
        items=result.pop("segments")
        result["markdown"]="\n".join(f"- [{s['start']:.3f}–{s['end']:.3f}s] {s['text']}" for s in items)
        return result

    def import_timestamped_subtitles(self,subtitle_text,query=None,max_segments=100,offset=0):
        body,warnings=import_srt(subtitle_text)
        total=len(body)
        if query is not None:
            if not isinstance(query,str) or not 1<=len(query.strip())<=150:
                fail("invalid_input","关键词无效")
            body=[s for s in body if query.casefold() in s.text.casefold()]
        return {"status":"ok","source":"user_supplied_subtitles","segment_count":total,"warnings":warnings,
                **segment_page(body,offset,max_segments)}
