"""Opt-in anonymous live smoke test for four public Bilibili read-only API calls."""
from __future__ import annotations

import argparse
import json
import sys

from .client import HttpClient
from .core import StudyError, parse_video
from .service import StudyService


def run_smoke(service: StudyService, video: str, page: int | None = None, segment_index: int = 1) -> dict:
    """Call one metadata, storyboard, one danmaku segment and one comment page."""
    info = service.get_video_info(video)
    storyboard = service.get_video_storyboard(video, page)
    danmaku = service.get_video_danmaku(video, page, segment_index, max_items=50)
    comments = service.get_video_comments(video, video_page=page, page_size=5, cursor_next=0)
    overall_status = "partial" if any(
        result.get("status") != "ok" for result in (info, storyboard, danmaku, comments)
    ) else "ok"
    return {
        "status": overall_status,
        "network_policy": "anonymous_single_pass_no_retry_no_cookie",
        "video": {
            "bvid": info.get("bvid"),
            "aid": info.get("aid"),
            "title": info.get("title"),
            "page_count": info.get("page_count"),
            "selected_page": storyboard.get("page"),
            "cid": storyboard.get("video", {}).get("cid"),
        },
        "storyboard": {
            "status": storyboard.get("status"),
            "frame_count": storyboard.get("frame_count"),
            "contact_sheet_count": storyboard.get("contact_sheet_count"),
            "image_grid": storyboard.get("image_grid"),
            "warnings": storyboard.get("warnings", []),
        },
        "danmaku": {
            "status": danmaku.get("status"),
            "segment_index": danmaku.get("segment_index"),
            "returned_items": danmaku.get("returned_items"),
            "truncated": danmaku.get("truncated"),
            "warning": danmaku.get("diagnostics", {}).get("warning"),
        },
        "comments": {
            "status": comments.get("status"),
            "returned_items": len(comments.get("comments", [])),
            "has_more": comments.get("has_more"),
            "cursor_available": comments.get("cursor_next") is not None,
            "warnings": comments.get("warnings", []),
        },
        "privacy": "Comment and danmaku text, usernames, image URLs and credentials are not included in this report.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="One-pass anonymous read-only Bilibili API smoke test; no login or retries."
    )
    parser.add_argument("--video", required=True, help="Public BV identifier or standard Bilibili HTTPS video URL")
    parser.add_argument("--page", type=int, default=None, help="Optional page number")
    parser.add_argument("--segment-index", type=int, default=1, help="One danmaku segment, 1-10")
    args = parser.parse_args()
    if not 1 <= args.segment_index <= 10:
        parser.error("--segment-index must be between 1 and 10")
    try:
        parse_video(args.video, args.page)
    except StudyError as exc:
        parser.error(str(exc))

    service = StudyService(HttpClient(sessdata=None))
    try:
        result = run_smoke(service, args.video, args.page, args.segment_index)
    except StudyError as exc:
        print(json.dumps({"status": exc.code, "message": str(exc), "retry": False}, ensure_ascii=False, indent=2))
        raise SystemExit(2)
    except Exception:
        print(json.dumps({
            "status": "internal_error",
            "message": "Smoke test failed; internal exception details are not exposed.",
            "retry": False,
        }, ensure_ascii=False, indent=2))
        raise SystemExit(3)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
