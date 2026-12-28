"""T4：利用率报表新口径（仅管理员、仅 active 房间、confirmed 交集时长）。"""
from datetime import datetime, timedelta, timezone

import pytest

from helpers import BASE_NOW, booking_payload, iso, parse_iso

UTC = timezone.utc
DAY = timedelta(days=1)
WINDOW_FROM = datetime(2027, 3, 10, 0, 0, tzinfo=UTC)
WINDOW_TO = datetime(2027, 3, 11, 0, 0, tzinfo=UTC)
WINDOW_SECONDS = 86400


def _seed(api_post, room, admin, start, end, title="报表预约"):
    status, body = api_post("/api/bookings/", booking_payload(room.id, start, end, title), admin.id)
    assert status == 201, body
    return body


def _report(api_get, user, frm=WINDOW_FROM, to=WINDOW_TO):
    if user is None:
        user_id = None
    elif isinstance(user, int):
        user_id = user
    else:
        user_id = user.id
    return api_get(
        "/api/reports/utilization/",
        user_id,
        {"from": iso(frm), "to": iso(to)},
    )


def _rows(body):
    return {row["room_id"]: row for row in body["rooms"]}


def test_t4_1_only_admin_can_read_report(api_get, make_room, member, admin):
    room = make_room()
    assert _report(api_get, member)[0] == 403
    assert _report(api_get, None)[0] == 401
    # 未知用户 id 与匿名同属未认证（T4-1 / T2-3）
    assert _report(api_get, 999999)[0] == 401
    assert _report(api_get, admin)[0] == 200
    assert room.id in _rows(_report(api_get, admin)[1])


def test_t4_1_invalid_parameters(api_get, admin):
    assert api_get("/api/reports/utilization/", admin.id, {})[0] == 400
    assert api_get("/api/reports/utilization/", admin.id, {"from": iso(WINDOW_FROM)})[0] == 400
    assert _report(api_get, admin, WINDOW_FROM, WINDOW_FROM)[0] == 400
    assert _report(api_get, admin, WINDOW_TO, WINDOW_FROM)[0] == 400
    assert api_get(
        "/api/reports/utilization/",
        admin.id,
        {"from": "2027-03-10T00:00:00", "to": "2027-03-11T00:00:00"},
    )[0] == 400


def test_t4_2_structure_active_rooms_and_order(api_get, api_post, make_room, admin, set_now):
    set_now(datetime(2027, 3, 9, 0, 0, tzinfo=UTC))
    inactive = make_room(name="停用房间", active=False)
    room_b = make_room(name="乙房间")
    room_a = make_room(name="甲房间")
    _seed(api_post, room_a, admin, WINDOW_FROM + timedelta(hours=9), WINDOW_FROM + timedelta(hours=10))

    code, body = _report(api_get, admin)
    assert code == 200
    assert parse_iso(body["from"]) == WINDOW_FROM
    assert parse_iso(body["to"]) == WINDOW_TO
    ids = [row["room_id"] for row in body["rooms"]]
    assert ids == sorted([room_a.id, room_b.id])
    assert inactive.id not in ids
    required = {"room_id", "room_name", "window_seconds", "booked_seconds", "booking_count", "utilization"}
    for row in body["rooms"]:
        assert set(row) >= required


def test_t4_3_booked_seconds_clamped_and_cancelled_excluded(api_get, api_post, make_room, admin, set_now):
    set_now(datetime(2027, 3, 9, 0, 0, tzinfo=UTC))
    room = make_room(name="主房间")
    # 跨窗口起点：23:00 → 次日 01:30，窗口内 01:30 = 5400 秒
    _seed(api_post, room, admin, WINDOW_FROM - timedelta(hours=1), WINDOW_FROM + timedelta(minutes=90), "跨起点")
    _seed(api_post, room, admin, WINDOW_FROM + timedelta(hours=9), WINDOW_FROM + timedelta(hours=10), "九点")
    _seed(api_post, room, admin, WINDOW_FROM + timedelta(hours=10), WINDOW_FROM + timedelta(hours=11, minutes=30), "十点")
    # 窗口外：落在窗口之前
    _seed(api_post, room, admin, WINDOW_FROM - timedelta(hours=4), WINDOW_FROM - timedelta(hours=2), "窗口前")
    # 窗口外：起点恰好等于 to
    _seed(api_post, room, admin, WINDOW_TO, WINDOW_TO + timedelta(hours=1), "窗口后")
    # 已取消：不计入
    cancelled = _seed(api_post, room, admin, WINDOW_FROM + timedelta(hours=15), WINDOW_FROM + timedelta(hours=16), "已取消")
    assert api_post(f"/api/bookings/{cancelled['id']}/cancel/", {}, admin.id)[0] == 200

    code, body = _report(api_get, admin)
    assert code == 200
    row = _rows(body)[room.id]
    assert row["window_seconds"] == WINDOW_SECONDS
    assert row["booked_seconds"] == 5400 + 3600 + 5400
    assert row["booking_count"] == 3
    assert row["utilization"] == pytest.approx(14400 / WINDOW_SECONDS, abs=1e-9)


def test_t4_4_booking_count_overlap_semantics(api_get, api_post, make_room, admin, set_now):
    set_now(datetime(2027, 3, 9, 0, 0, tzinfo=UTC))
    room = make_room()
    other_room = make_room()
    # 与窗口在端点相邻（end == from）不计
    _seed(api_post, room, admin, WINDOW_FROM - timedelta(hours=2), WINDOW_FROM, "恰好结束于from")
    # 起点恰好 == from，计入
    _seed(api_post, room, admin, WINDOW_FROM, WINDOW_FROM + timedelta(hours=2), "恰好在from开始")
    # 起点 == to 不计（放到另一房间，避免与尾部相交的预约冲突）
    _seed(api_post, other_room, admin, WINDOW_TO, WINDOW_TO + timedelta(hours=1), "恰好在to开始")
    # 与窗口尾部相交，计入
    _seed(api_post, room, admin, WINDOW_TO - timedelta(minutes=30), WINDOW_TO + timedelta(minutes=30), "尾部相交")

    code, body = _report(api_get, admin)
    row = _rows(body)[room.id]
    assert code == 200
    assert row["booking_count"] == 2
    assert row["booked_seconds"] == 7200 + 1800
    assert _rows(body)[other_room.id]["booking_count"] == 0
    assert _rows(body)[other_room.id]["booked_seconds"] == 0


def test_t4_5_utilization_zero_for_empty_room(api_get, make_room, admin):
    room = make_room()
    code, body = _report(api_get, admin)
    assert code == 200
    row = _rows(body)[room.id]
    assert row["booked_seconds"] == 0
    assert row["booking_count"] == 0
    assert row["utilization"] == 0
    assert row["window_seconds"] == WINDOW_SECONDS


def test_t4_2_offset_window_normalized(api_get, api_post, make_room, admin, set_now):
    set_now(datetime(2027, 3, 9, 0, 0, tzinfo=UTC))
    room = make_room()
    _seed(api_post, room, admin, WINDOW_FROM + timedelta(hours=1), WINDOW_FROM + timedelta(hours=2))
    code, body = api_get(
        "/api/reports/utilization/",
        admin.id,
        {"from": "2027-03-10T08:00:00+08:00", "to": "2027-03-11T08:00:00+08:00"},
    )
    assert code == 200
    assert parse_iso(body["from"]) == WINDOW_FROM
    assert parse_iso(body["to"]) == WINDOW_TO
    row = _rows(body)[room.id]
    assert row["booked_seconds"] == 3600
    assert row["booking_count"] == 1
    assert row["utilization"] == pytest.approx(3600 / WINDOW_SECONDS, abs=1e-9)
