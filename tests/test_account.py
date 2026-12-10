import unittest
from unittest.mock import patch

from bilibili_study_mcp.account import AccountService
from bilibili_study_mcp.core import StudyError


class FakeHeaders:
    def __init__(self, rows=()):
        self.rows = list(rows)
    def get_all(self, name, default=None):
        return list(self.rows) if name.lower() == "set-cookie" else (default or [])


class FakeClient:
    def __init__(self):
        self._session = None
        self.calls = []
        self.profile = {"isLogin": True, "mid": 123456, "uname": "测试账号"}
        self.qr_poll = None
        self.folders = {"count": 2, "list": [
            {"id": 1001, "mid": 123456, "title": "默认收藏夹", "media_count": 3, "attr": 0},
            {"id": 1002, "mid": 123456, "title": "Python 学习", "media_count": 25, "attr": 23},
        ]}
        self.favorite_page = {
            "info": {"mid": 123456, "media_count": 25, "title": "Python 学习"},
            "medias": [{"id": 77, "bvid": "BV1x341177NN", "title": "Python 文件读写",
                        "upper": {"name": "课程UP"}, "duration": 300, "pubtime": 1700000000}],
            "has_more": True,
        }
        self.liked = {"list": [
            {"aid": 88, "bvid": "BV1x341177NN", "title": "高数导数",
             "owner": {"name": "数学UP"}, "duration": 180, "pubdate": 1700000001},
        ]}

    @property
    def is_authenticated(self):
        return bool(self._session)

    def set_session(self, value):
        self._session = value

    def clear_session(self):
        self._session = None

    def api_payload(self, path, params, **kwargs):
        self.calls.append(("payload", path, params, kwargs))
        if path.endswith("/generate"):
            return {"code": 0, "data": {
                "url": "https://passport.bilibili.com/h5-app/passport/login/scan?qrcode_key=" + "a"*32,
                "qrcode_key": "a"*32,
            }}
        if path.endswith("/poll"):
            payload = self.qr_poll or {"code": 0, "data": {"code": 86101}}
            return (payload, FakeHeaders()) if kwargs.get("return_headers") else payload
        raise AssertionError(path)

    def api_json(self, path, params, **kwargs):
        self.calls.append(("json", path, params, kwargs))
        if path == "/x/web-interface/nav":
            return self.profile
        if path == "/x/v3/fav/folder/created/list-all":
            return self.folders
        if path == "/x/v3/fav/resource/list":
            return self.favorite_page
        if path == "/x/space/like/video":
            return self.liked
        raise AssertionError(path)

    def api_data(self, path, params, **kwargs):
        self.calls.append(("data", path, params, kwargs))
        if path == "/x/space/like/video":
            return self.liked
        raise AssertionError(path)


class TestAccountService(unittest.TestCase):
    def setUp(self):
        self.client = FakeClient()
        self.service = AccountService(self.client)

    def test_qr_start_returns_png_without_exposing_qr_key(self):
        result = self.service.start_qr_login()
        self.assertEqual(result["status"], "qr_ready")
        self.assertTrue(result["qr_png"].startswith(b"\x89PNG"))
        self.assertNotIn("qrcode_key", result)
        call = self.client.calls[-1]
        self.assertTrue(call[3]["anonymous"])
        self.assertEqual(call[3]["host"], "passport.bilibili.com")

    def test_poll_unscanned_and_scanned_states(self):
        self.service.start_qr_login()
        self.client.qr_poll = {"code": 0, "data": {"code": 86101}}
        self.assertEqual(self.service.poll_qr_login()["status"], "pending")
        self.client.qr_poll = {"code": 0, "data": {"code": 86090}}
        self.assertEqual(self.service.poll_qr_login()["stage"], "scanned_waiting_confirmation")

    def test_poll_expired_state_clears_pending_qr(self):
        self.service.start_qr_login()
        self.client.qr_poll = {"code": 0, "data": {"code": 86038}}
        self.assertEqual(self.service.poll_qr_login()["status"], "expired")
        self.assertEqual(self.service.poll_qr_login()["status"], "not_started")

    def test_successful_qr_login_validates_uid_and_keeps_cookie_private(self):
        self.service.start_qr_login()
        self.client.qr_poll = {"code": 0, "data": {"code": 0}}
        headers = FakeHeaders([
            "SESSDATA=private-session; Domain=.bilibili.com; Path=/; Secure; HttpOnly",
            "DedeUserID=123456; Domain=.bilibili.com; Path=/",
        ])
        with patch.object(self.client, "api_payload", return_value=(self.client.qr_poll, headers)):
            result = self.service.poll_qr_login()
        self.assertEqual(result["status"], "authenticated")
        self.assertEqual(result["account"]["mid"], 123456)
        self.assertNotIn("private-session", str(result))
        self.assertEqual(self.client._session, "private-session")

    def test_login_rejects_uid_mismatch_and_clears_cookie(self):
        self.service.start_qr_login()
        self.client.qr_poll = {"code": 0, "data": {"code": 0}}
        headers = FakeHeaders([
            "SESSDATA=private-session; Domain=.bilibili.com",
            "DedeUserID=999; Domain=.bilibili.com",
        ])
        with patch.object(self.client, "api_payload", return_value=(self.client.qr_poll, headers)):
            with self.assertRaises(StudyError) as error:
                self.service.poll_qr_login()
        self.assertEqual(error.exception.code, "account_mismatch")
        self.assertIsNone(self.client._session)

    def test_account_requires_login(self):
        with self.assertRaises(StudyError) as error:
            self.service.get_account()
        self.assertEqual(error.exception.code, "auth_required")

    def test_list_own_favorite_folders(self):
        self.client.set_session("test-session")
        result = self.service.list_favorite_folders()
        self.assertEqual(result["folder_count"], 2)
        self.assertEqual(result["folders"][1]["media_id"], 1002)
        self.assertTrue(result["folders"][1]["is_private"])
        self.assertFalse(result["folders"][1]["is_default"])

    def test_favorite_videos_are_paginated_and_owner_scoped(self):
        self.client.set_session("test-session")
        result = self.service.list_favorite_videos(1002, page=2, page_size=10, keyword="文件")
        self.assertEqual(result["videos"][0]["bvid"], "BV1x341177NN")
        self.assertEqual(result["next_page"], 3)
        call = next(x for x in self.client.calls if x[1] == "/x/v3/fav/resource/list")
        self.assertEqual(call[2]["pn"], 2)
        self.assertEqual(call[2]["ps"], 10)

    def test_cannot_read_folder_not_owned_by_current_account(self):
        self.client.set_session("test-session")
        with self.assertRaises(StudyError) as error:
            self.service.list_favorite_videos(9999)
        self.assertEqual(error.exception.code, "folder_not_owned")
        self.assertFalse(any(x[1] == "/x/v3/fav/resource/list" for x in self.client.calls))

    def test_favorite_page_limits_fail_before_content_request(self):
        self.client.set_session("test-session")
        with self.assertRaises(StudyError):
            self.service.list_favorite_videos(1002, page_size=21)
        self.assertFalse(any(x[1] == "/x/v3/fav/resource/list" for x in self.client.calls))

    def test_liked_videos_are_explicitly_limited_to_recent_items(self):
        self.client.set_session("test-session")
        result = self.service.list_liked_videos()
        self.assertEqual(result["returned_count"], 1)
        self.assertFalse(result["history_complete"])
        self.assertEqual(result["documented_recent_limit"], 20)

    def test_liked_videos_accept_array_response_shape(self):
        self.client.set_session("test-session")
        self.client.liked = [{"bvid": "BV1x341177NN", "title": "直接数组响应"}]
        result = self.service.list_liked_videos()
        self.assertEqual(result["videos"][0]["title"], "直接数组响应")

    def test_logout_clears_session_and_profile(self):
        self.client.set_session("test-session")
        result = self.service.logout()
        self.assertEqual(result["status"], "logged_out")
        self.assertFalse(self.client.is_authenticated)


if __name__ == "__main__":
    unittest.main()
