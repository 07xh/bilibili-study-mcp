# 本地测试结果

Python 3.13.5，模拟数据与网络 mock。

```text
test_access_denial (test_core.TestCore.test_access_denial) ... ok
test_cdn_allowlist (test_core.TestCore.test_cdn_allowlist) ... ok
test_cookie_isolated (test_core.TestCore.test_cookie_isolated) ... ok
test_duration_warning (test_core.TestCore.test_duration_warning) ... ok
test_explicit_page_one (test_core.TestCore.test_explicit_page_one) ... ok
test_import_filter (test_core.TestCore.test_import_filter) ... ok
test_import_srt (test_core.TestCore.test_import_srt) ... ok
test_invalid_page (test_core.TestCore.test_invalid_page) ... ok
test_invalid_protobuf (test_core.TestCore.test_invalid_protobuf) ... ok
test_invalid_srt (test_core.TestCore.test_invalid_srt) ... ok
test_invalid_timing (test_core.TestCore.test_invalid_timing) ... ok
test_json_and_proto_merged_even_json_nonempty (test_core.TestCore.test_json_and_proto_merged_even_json_nonempty) ... ok
test_merge_duplicates (test_core.TestCore.test_merge_duplicates) ... ok
test_missing_envelope (test_core.TestCore.test_missing_envelope) ... ok
test_missing_time (test_core.TestCore.test_missing_time) ... ok
test_no_redirect (test_core.TestCore.test_no_redirect) ... ok
test_notes (test_core.TestCore.test_notes) ... ok
test_page_out_of_range (test_core.TestCore.test_page_out_of_range) ... ok
test_protobuf (test_core.TestCore.test_protobuf) ... ok
test_reject_invalid_hosts (test_core.TestCore.test_reject_invalid_hosts) ... ok
test_search (test_core.TestCore.test_search) ... ok
test_search_timestamp_link (test_core.TestCore.test_search_timestamp_link) ... ok
test_stop_on_denial (test_core.TestCore.test_stop_on_denial) ... ok
test_strict_language (test_core.TestCore.test_strict_language) ... ok
test_time_range (test_core.TestCore.test_time_range) ... ok
test_timestamp_and_page (test_core.TestCore.test_timestamp_and_page) ... ok
test_transcript (test_core.TestCore.test_transcript) ... ok
test_truncated_protobuf (test_core.TestCore.test_truncated_protobuf) ... ok
test_url_page (test_core.TestCore.test_url_page) ... ok

----------------------------------------------------------------------
Ran 29 tests in 0.023s

OK

```

未执行真实 B 站网络访问、MCP SDK 握手、CI 或正式部署。
