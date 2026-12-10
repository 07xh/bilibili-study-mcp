"""Bounded HTTPS client. Never retry around an upstream access denial."""
from __future__ import annotations
import json
import ssl
import http.client
import hashlib
import math
import re
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit, urlencode
from .core import MAX_BYTES, fail

API = "api.bilibili.com"
PASSPORT = "passport.bilibili.com"
API_HOSTS = frozenset({API, PASSPORT})
CDN_HOSTS = frozenset({"aisubtitle.hdslb.com", "subtitle.bilibili.com"})

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def checked_url(url, hosts):
    if not isinstance(url, str) or len(url) > 4096 or any(ord(c) < 32 or ord(c) == 127 or c.isspace() for c in url):
        fail("unsafe_url", "不受支持的请求地址")
    if url.startswith("//"):
        url = "https:" + url
    try:
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.hostname not in hosts or parts.username is not None or parts.password is not None or parts.port is not None or parts.fragment or "\\" in url:
            fail("unsafe_url", "不受支持的请求地址")
    except ValueError:
        fail("unsafe_url", "不受支持的请求地址")
    return url


class HttpClient:
    def __init__(self, *, sessdata=None, timeout=10, request_interval=0.8):
        if sessdata and (not isinstance(sessdata, str) or len(sessdata) > 4096 or any(c in sessdata for c in "\r\n;")):
            fail("invalid_config", "授权配置格式无效")
        if type(timeout) not in (int, float) or not 0.2 <= timeout <= 30:
            fail("invalid_config", "网络超时必须在0.2至30秒之间")
        if type(request_interval) not in (int, float) or not math.isfinite(request_interval) or not 0.5 <= request_interval <= 5:
            fail("invalid_config", "请求间隔必须在 0.5 至 5 秒之间")
        self._session = sessdata
        self._timeout = float(timeout)
        self._request_interval = float(request_interval)
        self._last_request = 0.0
        self._pace_lock = threading.Lock()
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))

    @property
    def is_authenticated(self):
        return bool(self._session)

    def set_session(self, sessdata):
        if not isinstance(sessdata, str) or not 1 <= len(sessdata) <= 4096 or any(c in sessdata for c in "\r\n;"):
            fail("invalid_config", "B站登录凭据格式无效")
        self._session = sessdata

    def clear_session(self):
        self._session = None

    @property
    def cache_scope(self):
        """Opaque account namespace; never expose or persist the credential itself."""
        if not self._session:
            return "anonymous"
        return hashlib.sha256(self._session.encode("utf-8")).hexdigest()

    def _pace(self):
        with self._pace_lock:
            delay = self._request_interval - (time.monotonic() - self._last_request)
            if delay > 0:
                time.sleep(delay)
            self._last_request = time.monotonic()

    def _read(self, url, *, api=False, binary=False, anonymous=False, referer=None,
              allowed_hosts=None, return_headers=False):
        hosts = allowed_hosts if allowed_hosts is not None else ({API} if api else CDN_HOSTS)
        url = checked_url(url, hosts)
        self._pace()
        headers = {"Accept": "application/octet-stream" if binary else "application/json", "User-Agent": "BilibiliStudyMCP/0.8", "Accept-Encoding": "identity"}
        if referer is not None:
            try:
                parts = urlsplit(referer)
                valid_video = (
                    parts.hostname == "www.bilibili.com"
                    and re.fullmatch(r"/video/BV[A-Za-z0-9]{10}/?", parts.path)
                )
                valid_space = (
                    parts.hostname == "space.bilibili.com"
                    and re.fullmatch(r"/[0-9]{1,20}/?", parts.path)
                )
                if (
                    parts.scheme != "https" or not (valid_video or valid_space)
                    or parts.username is not None or parts.password is not None
                    or parts.port is not None or parts.query or parts.fragment
                ):
                    fail("unsafe_referer", "B站请求 Referer 无效")
            except ValueError:
                fail("unsafe_referer", "B站请求 Referer 无效")
            headers["Referer"] = referer
            headers["Origin"] = "https://" + parts.hostname
        if api and self._session and not anonymous:
            headers["Cookie"] = "SESSDATA=" + self._session
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with self._opener.open(req, timeout=self._timeout) as response:
                length = response.headers.get("Content-Length")
                if length and length.isdecimal() and int(length) > MAX_BYTES:
                    fail("resource_limit", "上游响应超限")
                if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                    fail("upstream_format_error", "未支持的响应编码")
                data = response.read(MAX_BYTES+1)
                if len(data) > MAX_BYTES:
                    fail("resource_limit", "上游响应超限")
                return (data, response.headers) if return_headers else data
        except urllib.error.HTTPError as e:
            if e.code in (401,403,412,429):
                fail("access_restricted", f"上游拒绝或限制访问（HTTP {e.code}），不会自动重试或切换接口规避限制")
            if 300 <= e.code < 400:
                fail("unsafe_redirect", "上游重定向已拒绝")
            fail("upstream_http_error", f"上游 HTTP {e.code}")
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException):
            fail("upstream_unavailable", "上游连接失败、响应不完整或超时")

    def _json(self, raw):
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError):
            fail("upstream_format_error", "上游 JSON 解析失败")

    def api_payload(self, path, params, *, host=API, anonymous=False,
                    referer=None, return_headers=False):
        if host not in API_HOSTS or not isinstance(path, str) or not path.startswith("/") or len(path) > 256:
            fail("unsafe_url", "不受支持的 B站 API 地址")
        result = self._read(
            "https://" + host + path + "?" + urlencode(params),
            api=True, anonymous=anonymous, referer=referer,
            allowed_hosts={host}, return_headers=return_headers,
        )
        if return_headers:
            raw, headers = result
        else:
            raw, headers = result, None
        obj = self._json(raw)
        if not isinstance(obj, dict) or type(obj.get("code")) is not int:
            fail("upstream_format_error", "API 状态结构异常")
        code = obj["code"]
        if code != 0:
            if code == 53013:
                fail("privacy_restricted", "该账号的点赞列表受隐私设置限制")
            if code in (-101, -403, -412, -352, -509):
                fail("access_restricted", f"上游授权或访问受限（code {code}）")
            fail("upstream_api_error", f"上游 API 错误（code {code}）")
        return (obj, headers) if return_headers else obj

    def api_data(self, path, params, *, anonymous=False, referer=None):
        obj = self.api_payload(path, params, anonymous=anonymous, referer=referer)
        return obj.get("data")

    def api_json(self, path, params, *, anonymous=False, referer=None):
        data = self.api_data(path, params, anonymous=anonymous, referer=referer)
        if not isinstance(data, dict):
            fail("upstream_format_error", "API 数据结构异常")
        return data

    def api_binary(self, path, params):
        return self._read("https://"+API+path+"?"+urlencode(params), api=True, binary=True)

    def subtitle_json(self, url):
        return self._json(self._read(url))
