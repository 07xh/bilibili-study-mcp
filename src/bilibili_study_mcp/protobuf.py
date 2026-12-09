"""Bounded, schema-specific decoder for subtitle metadata (not arbitrary messages)."""
from .core import MAX_BYTES, MAX_TRACKS, fail

MAX_FIELDS = 4096

def fields(data):
    if len(data) > MAX_BYTES:
        fail("resource_limit", "Protobuf 响应超限")
    cursor = 0
    def varint():
        nonlocal cursor
        value = 0
        for shift in range(0, 70, 7):
            if cursor >= len(data):
                fail("upstream_format_error", "Protobuf 数据截断")
            b = data[cursor]
            cursor += 1
            if shift == 63 and b > 1:
                fail("upstream_format_error", "Protobuf 整数溢出")
            value |= (b & 127) << shift
            if not b & 128:
                return value
        fail("upstream_format_error", "Protobuf 整数异常")
    out = []
    while cursor < len(data):
        if len(out) >= MAX_FIELDS:
            fail("resource_limit", "Protobuf 字段过多")
        key = varint()
        tag, wire = key >> 3, key & 7
        if not 1 <= tag < 2**29:
            fail("upstream_format_error", "Protobuf 字段编号异常")
        if wire == 0:
            value = varint()
        elif wire in (1, 2, 5):
            n = varint() if wire == 2 else (8 if wire == 1 else 4)
            if n > len(data) - cursor:
                fail("upstream_format_error", "Protobuf 字段截断")
            value = data[cursor:cursor+n]
            cursor += n
        else:
            fail("upstream_format_error", "不支持的 Protobuf wire type")
        out.append((tag, wire, value))
    return out


def first(items, tag, wire):
    return next((v for t,w,v in items if t == tag and w == wire), None)


def text(items, tag):
    value = first(items, tag, 2)
    if value is None:
        return None
    try:
        return value.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        fail("upstream_format_error", "Protobuf 字符串编码异常")


def parse_tracks(data):
    root = fields(data)
    envelope = first(root, 1, 2)
    if envelope is None:
        fail("upstream_format_error", "Protobuf 响应缺少字幕元数据容器")
    output = []
    for tag, wire, value in fields(envelope):
        if tag != 3 or wire != 2:
            continue
        if len(output) >= MAX_TRACKS:
            fail("resource_limit", "字幕轨道过多")
        row = fields(value)
        output.append({"id": first(row, 1, 0), "id_str": text(row, 2), "lan": text(row, 3),
                       "lan_doc": text(row, 4), "subtitle_url": text(row, 5)})
    return output
