import unittest

from bilibili_study_mcp.core import StudyError
from bilibili_study_mcp.danmaku import parse_danmaku_segment
from bilibili_study_mcp.service import StudyService

BV = "BV1x341177NN"


def vint(value):
    result = bytearray()
    while value > 0x7F:
        result.append((value & 0x7F) | 0x80)
        value >>= 7
    result.append(value)
    return bytes(result)


def varint_field(number, value):
    return vint(number << 3) + vint(value)


def bytes_field(number, value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return vint((number << 3) | 2) + vint(len(value)) + value


def danmaku_element(text, progress_ms=1234, danmaku_id=42, extra=b""):
    element = (
        varint_field(1, danmaku_id)
        + varint_field(2, progress_ms)
        + varint_field(3, 1)
        + varint_field(4, 25)
        + varint_field(5, 0x3366CC)
        + bytes_field(6, "private-sender-hash")
        + bytes_field(7, text)
        + varint_field(8, 1700000000)
        + varint_field(9, 5)
        + extra
    )
    return bytes_field(1, element)


class FakeClient:
    cache_scope = "anonymous"

    def __init__(self):
        self.calls = []
        self.binary = danmaku_element("第一条") + danmaku_element("第二条")
        self.storyboard = {
            "interval": 1.5,
            "img_x_len": 10,
            "img_y_len": 10,
            "img_x_size": 160,
            "img_y_size": 90,
            "index": [0, 1.5, 3],
            "image": ["//i0.hdslb.com/bfs/videoshot/sheet.jpg"],
        }
        self.comments = {
            "cursor": {"is_end": False, "next": 123},
            "replies": [{
                "rpid": 998877,
                "member": {"uname": "学习用户"},
                "content": {"message": "这段讲得很清楚"},
                "like": 3,
                "ctime": 1700000000,
                "rcount": 2,
            }],
        }

    def api_json(self, path, params):
        self.calls.append(("json", path, params))
        if path == "/x/web-interface/view":
            return {
                "bvid": BV,
                "aid": 10,
                "title": "模拟课程",
                "pages": [
                    {"page": 1, "cid": 20, "duration": 30, "part": "第一讲"},
                    {"page": 2, "cid": 21, "duration": 40, "part": "第二讲"},
                ],
            }
        if path == "/x/player/videoshot":
            return self.storyboard
        if path == "/x/v2/reply/main":
            return self.comments
        raise AssertionError(f"unexpected API path: {path}")

    def api_binary(self, path, params):
        self.calls.append(("binary", path, params))
        return self.binary


class TestReadOnlyModules(unittest.TestCase):
    def test_storyboard_uses_selected_page_cid_and_normalizes_urls(self):
        client = FakeClient()
        result = StudyService(client).get_video_storyboard(BV, page=2)
        self.assertEqual(result["page"], 2)
        self.assertEqual(result["video"]["cid"], 21)
        self.assertEqual(result["timestamps_seconds"], [0.0, 1.5, 3.0])
        self.assertEqual(result["image_grid"]["columns"], 10)
        self.assertEqual(result["image_grid"]["rows"], 10)
        self.assertEqual(result["image_grid"]["cell_width"], 160)
        self.assertEqual(result["image_grid"]["cell_height"], 90)
        self.assertEqual(result["contact_sheet_urls"][0],
                         "https://i0.hdslb.com/bfs/videoshot/sheet.jpg")
        call = next(row for row in client.calls if row[1] == "/x/player/videoshot")
        self.assertEqual(call[2], {"bvid": BV, "cid": 21, "index": 1})

    def test_storyboard_rejects_external_image_host(self):
        client = FakeClient()
        client.storyboard["image"] = ["https://evil.example/sheet.jpg"]
        with self.assertRaises(StudyError) as error:
            StudyService(client).get_video_storyboard(BV)
        self.assertEqual(error.exception.code, "upstream_format_error")

    def test_storyboard_rejects_invalid_timestamps(self):
        client = FakeClient()
        client.storyboard["index"] = [0, -1]
        with self.assertRaises(StudyError):
            StudyService(client).get_video_storyboard(BV)

    def test_danmaku_parser_preserves_timestamp_and_skips_sender_hash(self):
        payload = danmaku_element("hello", progress_ms=9876)
        items, diagnostics = parse_danmaku_segment(payload)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].progress_ms, 9876)
        self.assertEqual(items[0].text, "hello")
        self.assertEqual(items[0].color, 0x3366CC)
        self.assertEqual(items[0].danmaku_id, 42)
        self.assertNotIn("private-sender-hash", str(items[0].public()))
        self.assertEqual(diagnostics.outer_elements, 1)

    def test_danmaku_parser_reports_unknown_fields(self):
        payload = danmaku_element("hello", extra=varint_field(11, 7))
        items, diagnostics = parse_danmaku_segment(payload)
        self.assertEqual(len(items), 1)
        self.assertEqual(diagnostics.unknown_inner_fields, [11])
        self.assertIsNotNone(diagnostics.warning)

    def test_danmaku_parser_rejects_truncated_protobuf(self):
        with self.assertRaises(StudyError):
            parse_danmaku_segment(bytes_field(1, b"\x80"))

    def test_danmaku_parser_enforces_response_size(self):
        with self.assertRaises(StudyError):
            parse_danmaku_segment(b"x" * (4 * 1024 * 1024 + 1))

    def test_danmaku_service_uses_selected_cid_and_bounds_items(self):
        client = FakeClient()
        result = StudyService(client).get_video_danmaku(
            BV, page=2, segment_index=2, max_items=1
        )
        self.assertEqual(result["video"]["cid"], 21)
        self.assertEqual(result["segment_index"], 2)
        self.assertEqual(result["returned_items"], 1)
        self.assertTrue(result["truncated"])
        self.assertEqual(result["items"][0]["progress_ms"], 1234)
        self.assertEqual(result["status"], "partial")
        call = next(row for row in client.calls if row[0] == "binary")
        self.assertEqual(call[1], "/x/v2/dm/web/seg.so")
        self.assertEqual(call[2], {"type": 1, "oid": 21, "segment_index": 2})

    def test_danmaku_invalid_limits_fail_before_network(self):
        client = FakeClient()
        service = StudyService(client)
        for kwargs in ({"segment_index": 0}, {"segment_index": 11}, {"max_items": 0},
                       {"max_items": 2001}, {"max_items": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(StudyError):
                service.get_video_danmaku(BV, **kwargs)
        self.assertEqual(client.calls, [])

    def test_comments_uses_aid_and_returns_next_cursor(self):
        client = FakeClient()
        result = StudyService(client).get_video_comments(
            BV, video_page=2, page_size=10, cursor_next=77
        )
        self.assertEqual(result["video_page"], 2)
        self.assertEqual(result["video"]["cid"], 21)
        self.assertEqual(result["comments"][0]["rpid"], "998877")
        self.assertEqual(result["comments"][0]["text"], "这段讲得很清楚")
        self.assertTrue(result["has_more"])
        self.assertEqual(result["cursor_next"], 123)
        self.assertEqual(result["cursor"], {"is_end": False, "next": 123, "all_count": None})
        call = next(row for row in client.calls if row[1] == "/x/v2/reply/main")
        self.assertEqual(call[2], {"oid": 10, "type": 1, "ps": 10, "next": 77})

    def test_comments_detects_non_advancing_cursor(self):
        client = FakeClient()
        client.comments["cursor"]["next"] = 77
        result = StudyService(client).get_video_comments(BV, cursor_next=77)
        self.assertTrue(result["has_more"])
        self.assertIsNone(result["cursor_next"])
        self.assertEqual(result["status"], "partial")
        self.assertTrue(result["warnings"])

    def test_comments_bounds_page_size_and_cursor(self):
        client = FakeClient()
        service = StudyService(client)
        for kwargs in ({"page_size": 0}, {"page_size": 21}, {"page_size": True},
                       {"cursor_next": -1}, {"cursor_next": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(StudyError):
                service.get_video_comments(BV, **kwargs)
        self.assertEqual(client.calls, [])

    def test_comments_truncates_oversized_user_text(self):
        client = FakeClient()
        client.comments["replies"][0]["content"]["message"] = "x" * 5000
        result = StudyService(client).get_video_comments(BV)
        self.assertEqual(len(result["comments"][0]["text"]), 4000)
        self.assertTrue(result["comments"][0]["text_truncated"])


    def test_storyboard_handles_null_arrays_as_partial(self):
        client = FakeClient()
        client.storyboard["index"] = None
        client.storyboard["image"] = None
        result = StudyService(client).get_video_storyboard(BV)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["timestamps_seconds"], [])
        self.assertEqual(result["contact_sheet_urls"], [])
        self.assertTrue(result["warnings"])

    def test_storyboard_rejects_timestamp_count_above_sprite_capacity(self):
        client = FakeClient()
        client.storyboard["index"] = list(range(101))
        result = StudyService(client).get_video_storyboard(BV)
        self.assertEqual(result["status"], "partial")
        self.assertTrue(any("容量" in warning for warning in result["warnings"]))

    def test_comments_missing_is_end_is_unknown_not_false(self):
        client = FakeClient()
        client.comments["cursor"] = {"next": 123, "all_count": 50}
        result = StudyService(client).get_video_comments(BV, cursor_next=77)
        self.assertIsNone(result["has_more"])
        self.assertIsNone(result["cursor_next"])
        self.assertIsNone(result["cursor"]["next"])
        self.assertEqual(result["cursor"]["all_count"], 50)
        self.assertEqual(result["api_notice"], "legacy_endpoint_deprecated_no_fallback")
        self.assertEqual(result["status"], "partial")
        self.assertTrue(result["warnings"])

    def test_comments_invalid_rpid_is_reported(self):
        client = FakeClient()
        client.comments["replies"][0]["rpid"] = "not-an-id"
        result = StudyService(client).get_video_comments(BV)
        self.assertIsNone(result["comments"][0]["rpid"])
        self.assertEqual(result["status"], "partial")
        self.assertTrue(any("评论 ID" in warning for warning in result["warnings"]))

    def test_danmaku_parser_enforces_total_field_budget(self):
        from bilibili_study_mcp.danmaku import parse_danmaku_segment
        unknown = varint_field(11, 1)
        element = bytes_field(7, "x") + unknown * 255
        payload = bytes_field(1, element) * 2000
        with self.assertRaises(StudyError):
            parse_danmaku_segment(payload, max_items=2000)



    def test_comments_accepts_decreasing_numeric_cursor(self):
        client = FakeClient()
        client.comments["cursor"]["next"] = 130
        result = StudyService(client).get_video_comments(BV, cursor_next=150)
        self.assertTrue(result["has_more"])
        self.assertEqual(result["cursor_next"], 130)
        self.assertEqual(result["status"], "ok")

    def test_storyboard_allows_default_https_port_and_trailing_dot_host(self):
        self.assertEqual(
            StudyService._storyboard_url("https://i0.hdslb.com.:443/bfs/videoshot/x.jpg"),
            "https://i0.hdslb.com.:443/bfs/videoshot/x.jpg",
        )



if __name__ == "__main__":
    unittest.main()
