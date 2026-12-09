import unittest

from bilibili_study_mcp.smoke import run_smoke


class FakeService:
    def __init__(self):
        self.calls = []

    def get_video_info(self, video):
        self.calls.append(("info", video))
        return {"status": "ok", "bvid": "BV1x341177NN", "aid": 10, "title": "模拟课程", "page_count": 2}

    def get_video_storyboard(self, video, page):
        self.calls.append(("storyboard", video, page))
        return {
            "status": "ok", "page": page or 1,
            "video": {"cid": 21},
            "frame_count": 4, "contact_sheet_count": 1,
            "image_grid": {"columns": 10, "rows": 10, "cell_width": 160, "cell_height": 90},
            "warnings": [],
            "contact_sheet_urls": ["https://private.example/not-returned"],
        }

    def get_video_danmaku(self, video, page, segment_index, max_items):
        self.calls.append(("danmaku", video, page, segment_index, max_items))
        return {
            "status": "ok", "segment_index": segment_index, "returned_items": 2,
            "truncated": False, "items": [{"text": "private danmaku"}],
            "diagnostics": {"warning": None},
        }

    def get_video_comments(self, video, video_page, page_size, cursor_next):
        self.calls.append(("comments", video, video_page, page_size, cursor_next))
        return {
            "status": "ok", "comments": [{"text": "private comment", "user": "private user"}],
            "has_more": True, "cursor_next": 20, "warnings": [],
        }


class TestSmoke(unittest.TestCase):
    def test_smoke_is_one_pass_and_redacts_user_content(self):
        service = FakeService()
        result = run_smoke(service, "BV1x341177NN", page=2, segment_index=3)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["video"]["cid"], 21)
        self.assertEqual(result["storyboard"]["image_grid"]["cell_width"], 160)
        self.assertEqual(result["danmaku"]["returned_items"], 2)
        self.assertTrue(result["comments"]["has_more"])
        self.assertEqual(len(service.calls), 4)
        self.assertNotIn("private comment", str(result))
        self.assertNotIn("private user", str(result))
        self.assertNotIn("private danmaku", str(result))
        self.assertNotIn("private.example", str(result))


if __name__ == "__main__":
    unittest.main()
