import json
import unittest
from unittest.mock import Mock, MagicMock
from bilibili_study_mcp.core import (StudyError, parse_video, normalize_body, choose_track,
    normalize_tracks, normalize_dm_view_tracks, merge_tracks, segment_page, search_segments, import_srt, import_vtt, import_bilibili_json, format_subtitles)
from bilibili_study_mcp.protobuf import parse_tracks, fields
from bilibili_study_mcp.client import checked_url, CDN_HOSTS, HttpClient, NoRedirect
from bilibili_study_mcp.service import StudyService
from bilibili_study_mcp.cache import TTLCache
from urllib.error import HTTPError

BV="BV1x341177NN"
URL="https://www.bilibili.com/video/"+BV+"?p=2"
TRACK_URL="https://aisubtitle.hdslb.com/synthetic.json"

def vint(x):
    out=bytearray()
    while x>127:
        out.append((x&127)|128); x >>=7
    out.append(x); return bytes(out)

def field(tag,value):
    if isinstance(value,int): return vint(tag*8)+vint(value)
    if isinstance(value,str): value=value.encode()
    return vint(tag*8+2)+vint(len(value))+value

def dm_view_url(aid=10,cid=20):
    return f"https://aisubtitle.hdslb.com/bfs/ai_subtitle/prod/{aid}{cid}" + "a"*32 + "?auth_key=test"

def proto(url=TRACK_URL):
    item=field(1,22)+field(3,"ai-zh")+field(4,"中文AI")+field(5,url)
    return field(1,field(3,item))

class FakeClient:
    def __init__(self):
        self.calls=[]
        self.call_kwargs=[]
        self.dm_view_empty=False
    def api_json(self,path,params,**kwargs):
        self.calls.append((path,params))
        self.call_kwargs.append(kwargs)
        if path=="/x/web-interface/view":
            return {"bvid":BV,"aid":10,"title":"模拟课程","pages":[{"page":1,"cid":20,"duration":30,"part":"一"},{"page":2,"cid":21,"duration":40,"part":"二"}]}
        if path=="/x/v2/dm/view":
            subtitles=[] if self.dm_view_empty else [{
                "lan":"ai-zh","lan_doc":"中文 AI","subtitle_url":dm_view_url(params["aid"],params["oid"]),
                "ai_status":2,"ai_type":0,
            }]
            return {"subtitle":{"subtitles":subtitles}}
        return {"subtitle":{"subtitles":[{"id":1,"lan":"zh-Hans","subtitle_url":"https://subtitle.bilibili.com/synthetic.json"}]}}
    def api_binary(self,path,params):
        self.calls.append((path,params))
        return proto(dm_view_url(params["pid"],params["oid"]))
    def subtitle_json(self,url):
        self.calls.append(("download",url))
        return {"body":[{"from":1.25,"to":3.5,"content":"函数"},{"from":4,"to":6.75,"content":"文件"},{"from":7.1,"to":8.2,"content":"函数返回值"}]}

class TestCore(unittest.TestCase):
    def test_explicit_page_one(self): self.assertEqual(parse_video(URL,1),(BV,1))
    def test_url_page(self): self.assertEqual(parse_video(URL),(BV,2))
    def test_reject_invalid_hosts(self):
        for u in ("https://evil.test/video/"+BV,"https://www.bilibili.com.evil.test/video/"+BV,"http://www.bilibili.com/video/"+BV):
            with self.subTest(u=u),self.assertRaises(StudyError): parse_video(u)
    def test_invalid_page(self):
        for p in (0,-1,True,1.5):
            with self.subTest(p=p),self.assertRaises(StudyError): parse_video(BV,p)
    def test_protobuf(self): self.assertEqual(parse_tracks(proto())[0]["lan"],"ai-zh")
    def test_truncated_protobuf(self):
        with self.assertRaises(StudyError): parse_tracks(proto()[:-1])
    def test_invalid_protobuf(self):
        for x in (b"\x00",b"\x80"*11,b"\x0b",b"\x0a\x7f"):
            with self.subTest(x=x),self.assertRaises(StudyError): fields(x)
    def test_missing_envelope(self):
        with self.assertRaises(StudyError): parse_tracks(field(2,"test"))
    def test_strict_language(self):
        with self.assertRaises(StudyError) as e: choose_track(normalize_tracks(parse_tracks(proto()),"protobuf"),"en")
        self.assertEqual(e.exception.code,"language_unavailable")
    def test_merge_duplicates(self):
        a=normalize_tracks(parse_tracks(proto()),"protobuf");self.assertEqual(len(merge_tracks(a,a)),1)
    def test_missing_time(self):
        with self.assertRaises(StudyError): normalize_body({"body":[{"to":2,"content":"例"}]})
    def test_invalid_timing(self):
        for a,b in ((-1,2),(4,3),(float("nan"),4)):
            with self.subTest(a=a,b=b),self.assertRaises(StudyError): normalize_body({"body":[{"from":a,"to":b,"content":"例"}]})
    def test_duration_warning(self): self.assertIn("exceeds_video_duration",normalize_body({"body":[{"from":0,"to":100,"content":"例"}]},20)[1])
    def test_timestamp_and_page(self):
        body,_=normalize_body(FakeClient().subtitle_json(TRACK_URL)); r=segment_page(body,0,1)
        self.assertEqual(r["segments"][0]["start"],1.25);self.assertEqual(r["next_offset"],1)
        self.assertEqual(segment_page(body,1,2)["next_offset"],None)
    def test_time_range(self):
        body,_=normalize_body(FakeClient().subtitle_json(TRACK_URL));self.assertEqual(segment_page(body,start_seconds=3,end_seconds=4)["total_segments"],2)
    def test_search(self):
        body,_=normalize_body(FakeClient().subtitle_json(TRACK_URL));self.assertEqual(search_segments(body,"函数")["total_matches"],2)
    def test_import_srt(self):
        body,_=import_srt("1\n00:00:01,250 --> 00:00:03,500\n函数\n\n2\n00:00:04,000 --> 00:00:06,750\n文件")
        self.assertEqual(len(body),2);self.assertEqual(body[0].start,1.25)
    def test_invalid_srt(self):
        with self.assertRaises(StudyError): import_srt("1\n00:99:00,000 --> 00:00:01,000\n测试")
    def test_dm_view_url_binding_and_http_upgrade(self):
        http_url = dm_view_url().replace("https://", "http://")
        tracks = normalize_dm_view_tracks([{
            "lan":"ai-zh","subtitle_url":http_url,"ai_status":2,"ai_type":0,
        }],10,20)
        self.assertEqual(tracks[0].url,dm_view_url())
        self.assertEqual(tracks[0].url_binding,"aid_cid_prefix_digest_shape_verified")
        self.assertEqual(tracks[0].source,"bilibili_dm_view")

    def test_dm_view_wrong_video_binding_is_rejected(self):
        with self.assertRaises(StudyError) as error:
            normalize_dm_view_tracks([{"lan":"ai-zh","subtitle_url":dm_view_url(11,20)}],10,20)
        self.assertEqual(error.exception.code,"subtitle_binding_mismatch")

    def test_dm_view_wrong_cid_binding_is_rejected(self):
        with self.assertRaises(StudyError) as error:
            normalize_dm_view_tracks([{"lan":"ai-zh","subtitle_url":dm_view_url(10,21)}],10,20)
        self.assertEqual(error.exception.code,"subtitle_binding_mismatch")

    def test_dm_view_unknown_ai_production_object_is_not_verified(self):
        unknown = dm_view_url().replace("a"*32, "a"*31 + "g")
        with self.assertRaises(StudyError) as error:
            normalize_dm_view_tracks([{"lan":"ai-zh","subtitle_url":unknown}],10,20)
        self.assertEqual(error.exception.code,"subtitle_binding_unverified")

    def test_default_selection_prefers_verified_dm_view_track(self):
        unverified = normalize_dm_view_tracks([{
            "lan":"zh-Hans","subtitle_url":"https://subtitle.bilibili.com/cc.json",
        }],10,20)
        verified = normalize_dm_view_tracks([{
            "lan":"ai-zh","subtitle_url":dm_view_url(10,20),
        }],10,20)
        self.assertEqual(choose_track(unverified+verified).id,verified[0].id)

    def test_dm_view_empty_uses_legacy_json_source(self):
        client=FakeClient()
        client.dm_view_empty=True
        result=StudyService(client).get_video_subtitle_tracks(BV)
        self.assertEqual(result["tracks"][0]["source"],"bilibili_player_v2")
        self.assertIn("/x/player/v2",[path for path,_ in client.calls])

    def test_dm_view_denial_does_not_fallback_to_player_json(self):
        client=FakeClient()
        original=client.api_json
        def deny_dm_view(path,params,**kwargs):
            if path=="/x/v2/dm/view":
                raise StudyError("access_restricted","HTTP 412")
            return original(path,params,**kwargs)
        client.api_json=deny_dm_view
        with self.assertRaises(StudyError) as error:
            StudyService(client).get_video_subtitle_tracks(BV)
        self.assertEqual(error.exception.code,"access_restricted")
        self.assertNotIn("/x/player/v2",[path for path,_ in client.calls])

    def test_dm_view_api_is_anonymous_and_sets_video_referer(self):
        client=HttpClient(sessdata="TEST_ONLY")
        response=Mock()
        response.headers={}
        response.read.return_value=b'{"code":0,"data":{"subtitle":{"subtitles":[]}}}'
        client._opener=MagicMock()
        client._opener.open.return_value.__enter__.return_value=response
        referer=f"https://www.bilibili.com/video/{BV}/"
        client.api_json("/x/v2/dm/view",{"aid":10,"oid":20,"type":1},anonymous=True,referer=referer)
        request=client._opener.open.call_args.args[0]
        self.assertIsNone(request.get_header("Cookie"))
        self.assertEqual(request.get_header("Referer"),referer)
        self.assertEqual(request.get_header("Origin"),"https://www.bilibili.com")

    def test_dm_view_rejects_untrusted_cdn_host(self):
        with self.assertRaises(StudyError):
            normalize_dm_view_tracks([{
                "lan":"ai-zh","subtitle_url":"https://evil.example/subtitle.json",
            }],10,20)

    def test_cdn_allowlist(self):
        self.assertEqual(checked_url("//aisubtitle.hdslb.com/a",CDN_HOSTS),"https://aisubtitle.hdslb.com/a")
        for u in ("http://aisubtitle.hdslb.com/a","https://127.0.0.1/a","https://aisubtitle.hdslb.com.evil.test/a","https://user@aisubtitle.hdslb.com/a","https://aisubtitle.hdslb.com:443/a"):
            with self.subTest(u=u),self.assertRaises(StudyError): checked_url(u,CDN_HOSTS)
    def test_no_redirect(self): self.assertIsNone(NoRedirect().redirect_request(None,None,302,None,{},"https://evil.test"))
    def test_cookie_isolated(self):
        client=HttpClient(sessdata="TEST_ONLY");response=Mock();response.headers={};response.read.return_value=b'{}';client._opener=MagicMock();client._opener.open.return_value.__enter__.return_value=response
        client.subtitle_json(TRACK_URL);self.assertIsNone(client._opener.open.call_args.args[0].get_header("Cookie"))
    def test_access_denial(self):
        client=HttpClient();client._opener=Mock();client._opener.open.side_effect=HTTPError("https://api.bilibili.com",412,"",{},None)
        with self.assertRaises(StudyError) as e:client.api_json("/x/web-interface/view",{})
        self.assertEqual(e.exception.code,"access_restricted");self.assertEqual(client._opener.open.call_count,1)
    def test_json_and_proto_merged_even_json_nonempty(self):
        client=FakeClient();r=StudyService(client,enable_protobuf=True).get_video_subtitle_tracks(URL)
        self.assertEqual({t["language"] for t in r["tracks"]},{"ai-zh"})
        self.assertNotIn("url",r["tracks"][0])
        self.assertEqual(client.calls[1][0],"/x/v2/dm/view")
        self.assertEqual(client.calls[1][1],{"aid":10,"oid":21,"type":1})
        self.assertTrue(client.call_kwargs[1]["anonymous"])
        self.assertEqual(r["tracks"][0]["source"],"bilibili_dm_view")
        self.assertEqual(r["tracks"][0]["url_binding"],"aid_cid_prefix_digest_shape_verified")
        self.assertEqual(r["tracks"][0]["ai_status"],2)
        self.assertEqual(r["tracks"][0]["ai_type"],0)
    def test_stop_on_denial(self):
        client=FakeClient();client.api_json=Mock(side_effect=StudyError("access_restricted","test"));client.api_binary=Mock()
        with self.assertRaises(StudyError): StudyService(client,enable_protobuf=True).get_video_subtitle_tracks(BV)
        client.api_binary.assert_not_called()
    def test_transcript(self):
        r=StudyService(FakeClient(),enable_protobuf=True).get_video_transcript(URL,page=1,language="ai-zh",max_segments=2)
        self.assertEqual(r["video"]["cid"],20);self.assertEqual(r["next_offset"],2);self.assertEqual(r["track"]["kind"],"platform_ai")
    def test_explicit_track_selection(self):
        service = StudyService(FakeClient(), enable_protobuf=True)
        report = service.get_video_subtitle_tracks(URL)
        track = next(t for t in report["tracks"] if t["language"] == "ai-zh")
        self.assertEqual(service.get_video_transcript(URL, track_id=track["track_id"])["track"], track)
        with self.assertRaises(StudyError) as err:
            service.get_video_transcript(URL, language="zh-Hans", track_id=track["track_id"])
        self.assertEqual(err.exception.code, "track_unavailable")
    def test_search_timestamp_link(self):
        r=StudyService(FakeClient()).search_transcript(URL,"函数");self.assertEqual(r["total_matches"],2);self.assertIn("?p=2&t=1",r["matches"][0]["timestamp_url"])
    def test_notes(self):
        r=StudyService(FakeClient()).export_video_notes(BV,max_segments=1);self.assertIn("1.250",r["markdown"]);self.assertTrue(r["truncated"])
    def test_page_out_of_range(self):
        with self.assertRaises(StudyError): StudyService(FakeClient()).get_video_subtitle_tracks(BV,3)
    def test_import_filter(self):
        r=StudyService(FakeClient()).import_timestamped_subtitles("1\n00:00:01,250 --> 00:00:03,500\n函数\n\n2\n00:00:04,000 --> 00:00:06,750\n文件",query="函数")
        self.assertEqual(r["segment_count"],2);self.assertEqual(r["total_segments"],1)


    def test_webvtt_header_metadata_identifier_and_settings(self):
        text = "WEBVTT - sample\nKind: captions\nLanguage: zh\n\nNOTE generated by test\nignored note\n\ncue-1\n00:00:01.250 --> 00:00:03.500 align:start\n第一段\n\n00:03.500 --> 00:05.000\n第二段"
        body, warnings = import_vtt(text)
        self.assertEqual(len(body), 2)
        self.assertEqual(body[0].start, 1.25)
        self.assertEqual(body[1].end, 5.0)
        self.assertEqual(warnings, [])

    def test_webvtt_requires_header(self):
        with self.assertRaises(StudyError):
            import_vtt("00:00:01.000 --> 00:00:02.000\nno header")

    def test_webvtt_rejects_bad_time(self):
        with self.assertRaises(StudyError):
            import_vtt("WEBVTT\n\n00:99.000 --> 00:02.000\nbad")

    def test_srt_export_round_trip(self):
        body, _ = normalize_body({"body": [{"from": 1.25, "to": 3.5, "content": "函数"}]})
        exported = format_subtitles(body, "srt")
        imported, _ = import_srt(exported)
        self.assertEqual(imported[0].start, 1.25)
        self.assertIn("00:00:01,250 --> 00:00:03,500", exported)

    def test_vtt_export_round_trip(self):
        body, _ = normalize_body({"body": [{"from": 61.25, "to": 63.5, "content": "字幕"}]})
        exported = format_subtitles(body, "vtt")
        imported, _ = import_vtt(exported)
        self.assertEqual(imported[0].start, 61.25)
        self.assertTrue(exported.startswith("WEBVTT\n\n"))

    def test_invalid_export_format(self):
        body, _ = normalize_body({"body": [{"from": 1, "to": 2, "content": "x"}]})
        with self.assertRaises(StudyError):
            format_subtitles(body, "txt")

    def test_zero_length_segment_rejected(self):
        with self.assertRaises(StudyError):
            normalize_body({"body": [{"from": 1, "to": 1, "content": "x"}]})

    def test_ttl_cache_lru_and_expiry(self):
        import time
        cache = TTLCache(max_entries=2, ttl_seconds=0.02)
        cache.set("a", 1)
        self.assertEqual(cache.get("a"), 1)
        cache.set("b", 2)
        cache.set("c", 3)
        self.assertIsNone(cache.get("a"))
        self.assertEqual(cache.get("b"), 2)
        time.sleep(0.03)
        self.assertIsNone(cache.get("b"))
        self.assertIsNone(cache.get("c"))
        self.assertEqual(cache.stats()["entries"], 0)

    def test_metadata_cache_reuses_video_view(self):
        client = FakeClient()
        service = StudyService(client)
        service.get_video_info(BV)
        service.get_video_info(BV)
        self.assertEqual(sum(1 for path, _ in client.calls if path == "/x/web-interface/view"), 1)

    def test_transcript_cache_reuses_subtitle_download(self):
        client = FakeClient()
        service = StudyService(client)
        service.get_video_transcript(BV)
        service.get_video_transcript(BV)
        self.assertEqual(sum(1 for path, _ in client.calls if path == "download"), 1)

    def test_protobuf_failure_preserves_json_tracks_as_partial(self):
        client = FakeClient()
        client.api_binary = Mock(side_effect=StudyError("access_restricted", "HTTP 412"))
        result = StudyService(client, enable_protobuf=True).get_video_subtitle_tracks(BV)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(len(result["tracks"]), 1)
        self.assertFalse(result["all_supported_protocols_checked"])
        self.assertEqual(result["protocol_errors"][0]["status"], "access_restricted")

    def test_protobuf_failure_without_json_tracks_remains_error(self):
        client = FakeClient()
        client.api_json = Mock(side_effect=[
            {"bvid": BV, "aid": 10, "title": "课程", "pages": [{"page": 1, "cid": 20, "duration": 30, "part": "一"}]},
            {"subtitle": {"subtitles": []}},
            {"subtitle": {"subtitles": []}},
        ])
        client.api_binary = Mock(side_effect=StudyError("access_restricted", "HTTP 412"))
        with self.assertRaises(StudyError) as error:
            StudyService(client, enable_protobuf=True).get_video_subtitle_tracks(BV)
        self.assertEqual(error.exception.code, "access_restricted")

    def test_export_video_subtitles_srt(self):
        result = StudyService(FakeClient()).export_video_subtitles(BV, output_format="srt", max_segments=1)
        self.assertIn("00:00:01,250 --> 00:00:03,500", result["subtitle_text"])
        self.assertTrue(result["truncated"])

    def test_cache_status_has_no_keys_or_credentials(self):
        result = StudyService(FakeClient()).cache_status()
        self.assertEqual(result["scope"], "process_local_single_service_instance")
        self.assertNotIn("keys", result)
        self.assertNotIn("SESSDATA", str(result))


    def test_expired_cache_entry_does_not_evict_fresh_entry(self):
        import time
        cache = TTLCache(max_entries=2, ttl_seconds=0.2)
        cache.set("expiring", 1, ttl_seconds=0.02)
        cache.set("fresh", 2, ttl_seconds=0.2)
        self.assertEqual(cache.get("expiring"), 1)
        time.sleep(0.03)
        cache.set("new", 3)
        self.assertIsNone(cache.get("expiring"))
        self.assertEqual(cache.get("fresh"), 2)
        self.assertEqual(cache.get("new"), 3)

    def test_http_timeout_bounds(self):
        with self.assertRaises(StudyError):
            HttpClient(timeout=0.1)
        with self.assertRaises(StudyError):
            HttpClient(timeout=31)
        with self.assertRaises(StudyError):
            HttpClient(request_interval=0.1)
        with self.assertRaises(StudyError):
            HttpClient(request_interval=6)

    def test_invalid_export_format_fails_before_network(self):
        client = FakeClient()
        with self.assertRaises(StudyError):
            StudyService(client).export_video_subtitles(BV, output_format="txt")
        self.assertEqual(client.calls, [])


    def test_http_client_cache_scope_is_opaque(self):
        first = HttpClient(sessdata="private-session-one")
        second = HttpClient(sessdata="private-session-two")
        self.assertNotEqual(first.cache_scope, second.cache_scope)
        self.assertNotIn("private-session-one", first.cache_scope)
        self.assertEqual(HttpClient().cache_scope, "anonymous")

    def test_cache_scope_separates_metadata(self):
        client = FakeClient()
        client.cache_scope = "account-one"
        service = StudyService(client)
        service.get_video_info(BV)
        client.cache_scope = "account-two"
        service.get_video_info(BV)
        self.assertEqual(sum(1 for path, _ in client.calls if path == "/x/web-interface/view"), 2)


    def test_import_native_bilibili_json(self):
        payload = json.dumps({"body": [
            {"from": 1.25, "to": 3.5, "content": "函数", "location": 2},
            {"from": 4.0, "to": 6.0, "content": "文件"},
        ]})
        body, warnings = import_bilibili_json(payload)
        self.assertEqual(len(body), 2)
        self.assertEqual(body[0].start, 1.25)
        self.assertEqual(warnings, [])

    def test_import_native_bilibili_json_rejects_invalid_input(self):
        values = (
            "{bad json",
            json.dumps({"body": [{"from": 1, "to": 2, "content": "x"}]}) + " " * (4 * 1024 * 1024),
            "[" * 1200 + "]" * 1200,
        )
        for value in values:
            with self.subTest(value_length=len(value)), self.assertRaises(StudyError):
                import_bilibili_json(value)

    def test_service_import_native_json_keyword_filter(self):
        payload = json.dumps({"body": [
            {"from": 1.0, "to": 2.0, "content": "函数定义"},
            {"from": 3.0, "to": 4.0, "content": "文件读写"},
        ]})
        result = StudyService(FakeClient()).import_native_subtitle_json(payload, query="函数")
        self.assertEqual(result["source"], "user_supplied_bilibili_subtitle_json")
        self.assertEqual(result["segment_count"], 2)
        self.assertEqual(result["total_segments"], 1)
        self.assertEqual(result["segments"][0]["start"], 1.0)


    def test_import_native_json_counts_utf8_bytes_without_full_encoding(self):
        value = "中" * ((4 * 1024 * 1024) // 3 + 1)
        self.assertLess(len(value), 4 * 1024 * 1024)
        with self.assertRaises(StudyError):
            import_bilibili_json(value)

    def test_boolean_timestamp_is_not_numeric(self):
        for value in (True, False):
            with self.subTest(value=value), self.assertRaises(StudyError):
                normalize_body({"body": [{"from": value, "to": 2, "content": "字幕"}]})

    def test_json_non_finite_timestamp_rejected(self):
        with self.assertRaises(StudyError):
            import_bilibili_json('{"body":[{"from":NaN,"to":2,"content":"字幕"}]}')


    def test_import_native_json_rejects_surrogate_text(self):
        with self.assertRaises(StudyError):
            import_bilibili_json(chr(0xD800))

if __name__=="__main__":unittest.main()
