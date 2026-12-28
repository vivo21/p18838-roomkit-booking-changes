"""验证器共用工具：固定时钟基准、ISO 序列化、请求载荷构造。"""
from datetime import datetime, timedelta, timezone

BASE_NOW = datetime(2027, 3, 10, 8, 0, tzinfo=timezone.utc)
UTC = timezone.utc


def iso(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def parse_iso(value):
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(UTC)


def dt(**kwargs):
    """相对 BASE_NOW 偏移的主动时间点（kwargs 同 timedelta）。"""
    return BASE_NOW + timedelta(**kwargs)


def booking_payload(room_id, start, end, title="验证预约"):
    return {
        "room_id": room_id,
        "start_at": iso(start),
        "end_at": iso(end),
        "title": title,
    }


def waitlist_payload(room_id, start, end, title="验证候补"):
    return {
        "room_id": room_id,
        "start_at": iso(start),
        "end_at": iso(end),
        "title": title,
    }
