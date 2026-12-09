"""Bounded decoder for Bilibili's public web danmaku protobuf segment."""
from dataclasses import asdict, dataclass

from .core import MAX_BYTES, StudyError, fail

MAX_ITEMS = 2000
MAX_OUTER_ELEMENTS = 100_000
MAX_TOTAL_FIELDS = 500_000
MAX_FIELDS_PER_ELEMENT = 256
MAX_TEXT_BYTES = 4096
MAX_TEXT_CHARS = 2000
MAX_FIELD_NUMBER = (1 << 29) - 1


@dataclass(frozen=True)
class DanmakuItem:
    progress_ms: int
    text: str
    color: int = 0xFFFFFF
    mode: int | None = None
    font_size: int | None = None
    danmaku_id: int | None = None
    created_at: int | None = None
    weight: int | None = None

    def public(self):
        # The sender's midHash (protobuf field 6) is deliberately never exposed.
        return asdict(self)


@dataclass
class DanmakuDiagnostics:
    buffer_size: int
    outer_elements: int = 0
    unknown_outer_fields: int = 0
    unknown_inner_fields: list[int] | None = None
    truncated: bool = False
    warning: str | None = None

    def public(self):
        return asdict(self)


def _varint(data: bytes, offset: int) -> tuple[int, int]:
    value = 0
    for index in range(10):
        if offset >= len(data):
            fail("upstream_format_error", "弹幕 Protobuf varint 数据截断")
        byte = data[offset]
        offset += 1
        if index == 9 and byte > 1:
            fail("upstream_format_error", "弹幕 Protobuf varint 整数溢出")
        value |= (byte & 0x7F) << (index * 7)
        if byte < 0x80:
            return value, offset
    fail("upstream_format_error", "弹幕 Protobuf varint 格式异常")


def _skip_value(data: bytes, offset: int, wire_type: int) -> int:
    if wire_type == 0:
        _, offset = _varint(data, offset)
        return offset
    if wire_type == 1:
        end = offset + 8
    elif wire_type == 2:
        length, offset = _varint(data, offset)
        end = offset + length
    elif wire_type == 5:
        end = offset + 4
    else:
        fail("upstream_format_error", "弹幕 Protobuf wire type 不受支持")
    if end > len(data):
        fail("upstream_format_error", "弹幕 Protobuf 字段数据截断")
    return end


def _element(data: bytes, unknown_fields: set[int], total_fields: list[int]) -> DanmakuItem:
    values = {}
    offset = 0
    field_count = 0
    while offset < len(data):
        field_count += 1
        total_fields[0] += 1
        if field_count > MAX_FIELDS_PER_ELEMENT:
            fail("resource_limit", "单条弹幕 Protobuf 字段过多")
        if total_fields[0] > MAX_TOTAL_FIELDS:
            fail("resource_limit", "弹幕 Protobuf 总字段数量超限")
        tag, offset = _varint(data, offset)
        field_number, wire_type = tag >> 3, tag & 7
        if not 1 <= field_number <= MAX_FIELD_NUMBER:
            fail("upstream_format_error", "弹幕 Protobuf 字段编号异常")

        if field_number in {1, 2, 3, 4, 5, 8, 9} and wire_type == 0:
            value, offset = _varint(data, offset)
            values[field_number] = value
        elif field_number in {6, 7} and wire_type == 2:
            length, offset = _varint(data, offset)
            end = offset + length
            if end > len(data):
                fail("upstream_format_error", "弹幕 Protobuf 文本字段截断")
            if field_number == 7:
                if length > MAX_TEXT_BYTES:
                    fail("resource_limit", "单条弹幕文本超过大小限制")
                values[7] = data[offset:end].decode("utf-8", errors="replace")
            # Field 6 is midHash; skip it without retaining or exposing it.
            offset = end
        else:
            unknown_fields.add(field_number)
            offset = _skip_value(data, offset, wire_type)

    text = values.get(7, "")
    if not isinstance(text, str) or len(text) > MAX_TEXT_CHARS:
        fail("resource_limit", "单条弹幕文本超过字符数限制")
    return DanmakuItem(
        progress_ms=int(values.get(2, 0)),
        text=text.strip(),
        color=int(values.get(5, 0xFFFFFF)),
        mode=int(values[3]) if 3 in values else None,
        font_size=int(values[4]) if 4 in values else None,
        danmaku_id=int(values[1]) if 1 in values else None,
        created_at=int(values[8]) if 8 in values else None,
        weight=int(values[9]) if 9 in values else None,
    )


def parse_danmaku_segment(data: bytes, max_items: int = 500):
    """Decode one bounded segment; never exposes sender hashes or arbitrary fields."""
    if not isinstance(data, (bytes, bytearray)):
        fail("upstream_format_error", "弹幕响应必须是二进制数据")
    if len(data) > MAX_BYTES:
        fail("resource_limit", "弹幕 Protobuf 响应超限")
    if type(max_items) is not int or not 1 <= max_items <= MAX_ITEMS:
        fail("invalid_input", "max_items 必须为 1 至 2000 的整数")

    data = bytes(data)
    diagnostics = DanmakuDiagnostics(buffer_size=len(data), unknown_inner_fields=[])
    items = []
    unknown_inner = set()
    total_fields = [0]
    offset = 0

    while offset < len(data):
        tag, offset = _varint(data, offset)
        field_number, wire_type = tag >> 3, tag & 7
        if not 1 <= field_number <= MAX_FIELD_NUMBER:
            fail("upstream_format_error", "弹幕 Protobuf 外层字段编号异常")

        if field_number == 1 and wire_type == 2:
            length, offset = _varint(data, offset)
            end = offset + length
            if end > len(data):
                fail("upstream_format_error", "弹幕 Protobuf 单条弹幕数据截断")
            diagnostics.outer_elements += 1
            if diagnostics.outer_elements > MAX_OUTER_ELEMENTS:
                fail("resource_limit", "弹幕 Protobuf 元素数量超限")
            item = _element(data[offset:end], unknown_inner, total_fields)
            offset = end
            if item.text:
                if len(items) == max_items:
                    diagnostics.truncated = True
                    break
                items.append(item)
        else:
            diagnostics.unknown_outer_fields += 1
            total_fields[0] += 1
            if total_fields[0] > MAX_TOTAL_FIELDS:
                fail("resource_limit", "弹幕 Protobuf 总字段数量超限")
            offset = _skip_value(data, offset, wire_type)

    diagnostics.unknown_inner_fields = sorted(unknown_inner)[:128]
    if diagnostics.unknown_outer_fields or unknown_inner:
        diagnostics.warning = "检测到未知 Protobuf 字段；已跳过并保留诊断信息"
    elif diagnostics.outer_elements and not items:
        diagnostics.warning = "分段中没有可显示的弹幕文本"
    if diagnostics.truncated:
        diagnostics.warning = "已达到 max_items 上限；本次只返回前面的弹幕"
    return items, diagnostics
