# Changelog

## 0.6.0
- Correct the Bilibili storyboard request by explicitly asking for timestamp indexes and mapping the documented grid-count and frame-size fields.
- Treat absent comment pagination end markers as unknown; retain a normalized legacy cursor object and warn on malformed reply IDs.
- Add a global protobuf field budget to bound adversarial danmaku decoding work.
- Add an opt-in anonymous one-pass live smoke command; it does not use cookies, retry, or print comment/danmaku text.
- Add optional Gemini subtitle-excerpt summarization through EveryInfra. Each call requires explicit external-processing consent and only sends caller-supplied text.


## 0.5.0
- Add a validated storyboard metadata reader with HTTPS HDSlb image-host allowlisting.
- Add a bounded Bilibili danmaku Protobuf decoder with timestamp preservation, unknown-field diagnostics, response/item limits and sender-hash omission.
- Add public comment pagination with bounded page size, safe cursor progression and user-generated-text limits; no write operations.
- Register three additional read-only MCP tools and extend stdio/HTTP discovery assertions from 10 to 13 tools.
- Add offline fixtures for selected-page cid mapping, malformed Protobuf, storyboard URL validation and comment cursor behavior.


## 0.4.0
- Add loopback-only Streamable HTTP mode protected by a minimum-length Bearer token.
- Add an end-to-end local HTTP MCP integration test covering unauthenticated 401, authenticated initialize, tool discovery and local subtitle import.
- Audit the previous ten-tool interface and document missing capabilities plus argument/response incompatibilities; do not claim drop-in replacement.
- Keep the existing private Site untouched and do not deploy a remote service.


## 0.3.0
- Add offline import for user-supplied native Bilibili subtitle JSON with size, timestamp and segment validation.
- Count UTF-8 input bytes in bounded chunks before JSON parsing to avoid allocating a full encoded copy; catch excessive nesting and reject boolean/non-finite timestamps.
- Expose native JSON import as a tenth MCP tool and cover it in the stdio client integration test.

## 0.2.0
- Add bounded process-local TTL/LRU caches for video metadata, subtitle track metadata, and parsed subtitle bodies.
- Preserve successful JSON subtitle tracks when the optional Protobuf path is restricted; expose partial protocol status and errors. Do not attempt alternate access after primary metadata denial.
- Add bounded WebVTT import and SRT/WebVTT export.
- Improve language selection, reject zero-duration cues, cap network timeout configuration, and return sanitized internal errors from MCP tools.
- Add cache statistics tool without exposing cache keys, signed URLs, or credentials.
- Purge expired entries before LRU eviction; tighten WebVTT header validation and document the single-account process boundary.
- Add an MCP stdio client integration test for initialization, tool discovery and local subtitle import.
- Namespace all three cache layers with an opaque one-way account fingerprint; add account-switch isolation tests.

## 0.1.0
- Initial independent subtitle MCP prototype with JSON and experimental Protobuf metadata parsing, video pages, transcript pagination, keyword search, notes, SRT import, and safe bounded HTTP access.
