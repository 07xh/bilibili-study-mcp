"""Read-only Bilibili account, favorite and liked-video operations.

QR login state and the resulting SESSDATA remain in process memory only.
No account credential is written to disk or returned by any tool.
"""
from __future__ import annotations

from http.cookies import SimpleCookie
from io import BytesIO
import re
import time
from urllib.parse import parse_qs, urlsplit

from .client import PASSPORT
from .core import fail

BV_RE = re.compile(r"BV[A-Za-z0-9]{10}")
MAX_FOLDERS = 500
MAX_FAVORITES_PAGE = 20
LIKED_RECENT_LIMIT = 20


class AccountService:
    def __init__(self, client):
        self.client = client
        self._pending_qr = None
        self._profile = None

    def _profile_data(self):
        if not self.client.is_authenticated:
            fail("auth_required", "请先使用 B站扫码登录")
        data = self.client.api_json("/x/web-interface/nav", {})
        if data.get("isLogin") is not True:
            self.client.clear_session()
            self._profile = None
            fail("auth_expired", "B站登录已失效，请重新扫码")
        mid = data.get("mid")
        if type(mid) is not int or mid <= 0:
            fail("upstream_format_error", "B站账号 UID 缺失或异常")
        uname = data.get("uname")
        if not isinstance(uname, str) or not uname:
            fail("upstream_format_error", "B站账号昵称缺失或异常")
        self._profile = {"mid": mid, "uname": uname[:128]}
        return dict(self._profile)

    def get_account(self):
        return {"status": "ok", **self._profile_data(), "credential_storage": "memory_only"}

    def start_qr_login(self):
        payload = self.client.api_payload(
            "/x/passport-login/web/qrcode/generate", {},
            host=PASSPORT, anonymous=True,
        )
        data = payload.get("data")
        if not isinstance(data, dict):
            fail("upstream_format_error", "B站二维码响应结构异常")
        qr_url, key = data.get("url"), data.get("qrcode_key")
        if (
            not isinstance(qr_url, str) or len(qr_url) > 2048
            or any(c.isspace() or ord(c) < 32 for c in qr_url)
            or not isinstance(key, str) or not re.fullmatch(r"[A-Fa-f0-9]{32}", key)
        ):
            fail("upstream_format_error", "B站二维码字段缺失或异常")
        try:
            parts = urlsplit(qr_url)
            query = parse_qs(parts.query)
            if (
                parts.scheme != "https" or parts.hostname != PASSPORT
                or parts.username is not None or parts.password is not None
                or parts.port is not None or parts.fragment
                or query.get("qrcode_key", [None])[0] != key
            ):
                fail("unsafe_url", "B站二维码地址校验失败")
        except ValueError:
            fail("unsafe_url", "B站二维码地址校验失败")
        try:
            import qrcode
            from qrcode.constants import ERROR_CORRECT_M
        except ImportError:
            fail("dependency_missing", "扫码登录需要二维码依赖，请安装项目的 [mcp] 可选依赖")
        qr = qrcode.QRCode(version=None, error_correction=ERROR_CORRECT_M, box_size=7, border=4)
        qr.add_data(qr_url)
        qr.make(fit=True)
        image = qr.make_image(fill_color="black", back_color="white")
        output = BytesIO()
        image.save(output, format="PNG")
        self._pending_qr = {"key": key, "expires_at": time.monotonic() + 180}
        return {
            "status": "qr_ready",
            "qr_png": output.getvalue(),
            "expires_in_seconds": 180,
            "instruction": "请使用 B站 App 扫描二维码并在手机上确认；然后调用 poll_bilibili_qr_login 查询状态。",
        }

    @staticmethod
    def _response_cookies(headers):
        values = {}
        if headers is None:
            return values
        get_all = getattr(headers, "get_all", None)
        rows = get_all("Set-Cookie", []) if callable(get_all) else []
        if not rows:
            single = headers.get("Set-Cookie") if hasattr(headers, "get") else None
            rows = [single] if single else []
        for row in rows:
            cookie = SimpleCookie()
            try:
                cookie.load(row)
            except Exception:
                continue
            for name in ("SESSDATA", "DedeUserID"):
                if name in cookie:
                    values[name] = cookie[name].value
        return values

    def poll_qr_login(self):
        pending = self._pending_qr
        if not pending:
            return {"status": "not_started", "message": "请先调用 start_bilibili_qr_login"}
        if time.monotonic() >= pending["expires_at"]:
            self._pending_qr = None
            return {"status": "expired", "message": "二维码已过期，请重新生成"}
        payload, headers = self.client.api_payload(
            "/x/passport-login/web/qrcode/poll",
            {"qrcode_key": pending["key"]},
            host=PASSPORT, anonymous=True, return_headers=True,
        )
        data = payload.get("data")
        if not isinstance(data, dict) or type(data.get("code")) is not int:
            fail("upstream_format_error", "B站扫码状态结构异常")
        code = data["code"]
        if code == 86101:
            return {"status": "pending", "stage": "waiting_for_scan", "expires_in_seconds": max(0, int(pending["expires_at"] - time.monotonic()))}
        if code == 86090:
            return {"status": "pending", "stage": "scanned_waiting_confirmation", "expires_in_seconds": max(0, int(pending["expires_at"] - time.monotonic()))}
        if code == 86038:
            self._pending_qr = None
            return {"status": "expired", "message": "二维码已失效，请重新生成"}
        if code != 0:
            fail("upstream_api_error", f"B站扫码登录返回异常状态（code {code}）")

        cookies = self._response_cookies(headers)
        sessdata = cookies.get("SESSDATA")
        dede_uid = cookies.get("DedeUserID")
        if not sessdata or not dede_uid or not dede_uid.isdecimal():
            self._pending_qr = None
            fail("upstream_format_error", "扫码成功响应缺少必要的登录 Cookie")
        self.client.set_session(sessdata)
        try:
            profile = self._profile_data()
            if int(dede_uid) != profile["mid"]:
                self.client.clear_session()
                self._profile = None
                fail("account_mismatch", "扫码返回的 UID 与登录验证结果不一致")
        except Exception:
            self.client.clear_session()
            self._profile = None
            self._pending_qr = None
            raise
        self._pending_qr = None
        return {
            "status": "authenticated",
            "account": profile,
            "credential_storage": "memory_only",
            "message": "登录成功。SESSDATA 仅保存在当前 MCP 进程内存中。",
        }

    def logout(self):
        self.client.clear_session()
        self._profile = None
        self._pending_qr = None
        return {"status": "logged_out"}

    def _created_folders(self, profile):
        data = self.client.api_json(
            "/x/v3/fav/folder/created/list-all",
            {"up_mid": profile["mid"], "type": 2},
            referer=f"https://space.bilibili.com/{profile['mid']}/",
        )
        rows = data.get("list") or []
        if not isinstance(rows, list) or len(rows) > MAX_FOLDERS:
            fail("upstream_format_error", "B站收藏夹列表结构或数量异常")
        folders = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            folder_id, owner_mid, title = row.get("id"), row.get("mid"), row.get("title")
            count, attr = row.get("media_count"), row.get("attr", 0)
            if type(folder_id) is not int or folder_id <= 0:
                continue
            if owner_mid != profile["mid"] or not isinstance(title, str):
                continue
            if type(count) is not int or count < 0:
                count = None
            if type(attr) is not int or attr < 0:
                attr = 0
            folders.append({
                "media_id": folder_id, "title": title[:256], "media_count": count,
                "is_private": bool(attr & 1), "is_default": not bool(attr & 2),
            })
        return folders

    def list_favorite_folders(self):
        profile = self._profile_data()
        folders = self._created_folders(profile)
        return {"status": "ok", "account_mid": profile["mid"], "folders": folders, "folder_count": len(folders)}

    @staticmethod
    def _video_item(row):
        if not isinstance(row, dict):
            return None
        bvid = row.get("bvid") or row.get("bv_id")
        if not isinstance(bvid, str) or not BV_RE.fullmatch(bvid):
            bvid = None
        aid = row.get("id") or row.get("aid")
        if type(aid) is not int or aid <= 0:
            aid = None
        title = row.get("title")
        if not isinstance(title, str):
            title = "（无标题）"
        owner = row.get("upper") or row.get("owner") or {}
        if not isinstance(owner, dict):
            owner = {}
        owner_name = owner.get("name") or owner.get("uname")
        duration = row.get("duration")
        if type(duration) not in (int, float) or duration < 0:
            duration = None
        pubtime = row.get("pubtime") or row.get("pubdate")
        if type(pubtime) is not int or pubtime < 0:
            pubtime = None
        return {
            "bvid": bvid, "aid": aid, "title": title[:512],
            "up主": str(owner_name)[:128] if owner_name else None,
            "duration_seconds": duration, "publish_time": pubtime,
        }

    def list_favorite_videos(self, media_id, *, page=1, page_size=20, keyword=None, order="mtime"):
        if type(media_id) is not int or media_id <= 0:
            fail("invalid_input", "media_id 必须是正整数")
        if type(page) is not int or not 1 <= page <= 100_000:
            fail("invalid_input", "page 必须是 1 至 100000 之间的整数")
        if type(page_size) is not int or not 1 <= page_size <= MAX_FAVORITES_PAGE:
            fail("invalid_input", "page_size 必须是 1 至 20 之间的整数")
        if order not in {"mtime", "view", "pubtime"}:
            fail("invalid_input", "order 仅支持 mtime、view、pubtime")
        if keyword is not None and (not isinstance(keyword, str) or len(keyword) > 64):
            fail("invalid_input", "keyword 最长为 64 个字符")
        profile = self._profile_data()
        folders = self._created_folders(profile)
        folder = next((item for item in folders if item["media_id"] == media_id), None)
        if folder is None:
            fail("folder_not_owned", "只能读取当前登录账号自己创建的收藏夹")
        params = {"media_id": media_id, "pn": page, "ps": page_size, "order": order, "platform": "web"}
        if keyword:
            params["keyword"] = keyword
        data = self.client.api_json(
            "/x/v3/fav/resource/list", params,
            referer=f"https://space.bilibili.com/{profile['mid']}/",
        )
        info = data.get("info") or {}
        if not isinstance(info, dict):
            fail("upstream_format_error", "收藏夹详情结构异常")
        if info.get("mid") not in (None, profile["mid"]):
            fail("folder_not_owned", "收藏夹归属与当前登录账号不一致")
        raw = data.get("medias") or []
        if not isinstance(raw, list) or len(raw) > MAX_FAVORITES_PAGE:
            fail("upstream_format_error", "收藏夹视频页结构或数量异常")
        videos = [item for item in (self._video_item(row) for row in raw) if item is not None]
        has_more = data.get("has_more") is True
        total = info.get("media_count")
        if type(total) is not int or total < 0:
            total = folder["media_count"]
        return {
            "status": "ok" if len(videos) == len(raw) else "partial",
            "folder": {"media_id": media_id, "title": folder["title"], "media_count": total},
            "page": page, "page_size": page_size, "videos": videos,
            "returned_count": len(videos), "has_more": has_more,
            "next_page": page + 1 if has_more else None,
            "warnings": ["部分收藏内容不是普通视频或缺少有效 BV 号，已跳过"] if len(videos) != len(raw) else [],
        }

    def list_liked_videos(self):
        profile = self._profile_data()
        data = self.client.api_json(
            "/x/space/like/video", {"vmid": profile["mid"]},
            referer=f"https://space.bilibili.com/{profile['mid']}/",
        )
        raw = data.get("list") if isinstance(data, dict) else data
        if raw is None:
            raw = []
        if not isinstance(raw, list) or len(raw) > 100:
            fail("upstream_format_error", "点赞视频列表结构或数量异常")
        videos = [item for item in (self._video_item(row) for row in raw) if item is not None]
        return {
            "status": "ok" if len(videos) == len(raw) else "partial",
            "account_mid": profile["mid"], "videos": videos,
            "returned_count": len(videos), "documented_recent_limit": LIKED_RECENT_LIMIT,
            "history_complete": False,
            "note": "B站该接口只提供最近点赞视频，公开资料记录通常最多 20 条；不支持据此导出完整点赞历史。",
            "warnings": ["部分点赞记录缺少有效 BV 号，已跳过"] if len(videos) != len(raw) else [],
        }
