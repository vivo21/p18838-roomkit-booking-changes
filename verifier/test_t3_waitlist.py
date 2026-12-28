"""T3：候补队列（加入、去重、取消、过期命令、自动转正、并发）。"""
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from io import StringIO

import pytest
from django.core.management import call_command
from django.db import connections
from django.test import Client

from bookings.models import Booking
from helpers import BASE_NOW, booking_payload, dt, iso, parse_iso, waitlist_payload


def _book(api_post, room, user, start, end, title="占用"):
    status, body = api_post("/api/bookings/", booking_payload(room.id, start, end, title), user.id)
    assert status == 201, body
    return body


def _join(api_post, room, user, start, end, title="候补"):
    return api_post("/api/waitlist/", waitlist_payload(room.id, start, end, title), user.id)


def _entry(api_get, user, entry_id, status=None):
    params = {"status": status} if status else {}
    code, body = api_get("/api/waitlist/", user.id, params)
    assert code == 200
    for item in body["waitlist"]:
        if item["id"] == entry_id:
            return item
    raise AssertionError(f"waitlist entry {entry_id} not found in {body}")


def test_t3_1_join_waitlist_on_occupied_slot(api_post, api_get, room, member, other_member):
    _book(api_post, room, member, dt(hours=2), dt(hours=3))
    status, body = _join(api_post, room, other_member, dt(hours=2), dt(hours=3), "等位")
    assert status == 201
    assert body["status"] == "active"
    assert body["room_id"] == room.id
    assert body["user_id"] == other_member.id
    assert body["title"] == "等位"
    assert body["booking_id"] is None
    assert body["start_at"].replace("+00:00", "Z") == iso(dt(hours=2))
    assert body["end_at"].replace("+00:00", "Z") == iso(dt(hours=3))
    for key in ("id", "created_at"):
        assert key in body


def test_t3_1_join_waitlist_on_free_slot(api_post, room, member):
    status, body = _join(api_post, room, member, dt(hours=2), dt(hours=3))
    assert status == 201
    assert body["status"] == "active"


def test_t3_2_waitlist_rule_validation(api_post, room, member, make_room):
    inactive = make_room(name="停用房间", active=False)
    assert _join(api_post, room, member, dt(hours=2), dt(hours=4, seconds=1))[0] == 400
    assert _join(api_post, room, member, dt(hours=-1), dt(hours=1))[0] == 400
    assert _join(api_post, room, member, dt(minutes=14), dt(hours=1))[0] == 400
    assert _join(api_post, room, member, dt(days=14, minutes=1), dt(days=14, hours=2))[0] == 400
    assert api_post("/api/waitlist/", {"room_id": 999999, "start_at": iso(dt(hours=2)), "end_at": iso(dt(hours=3))}, member.id)[0] == 404
    assert api_post("/api/waitlist/", {"room_id": inactive.id, "start_at": iso(dt(hours=2)), "end_at": iso(dt(hours=3))}, member.id)[0] == 400
    assert api_post("/api/waitlist/", {"room_id": room.id, "start_at": "2027-03-10T12:00:00", "end_at": "2027-03-10T13:00:00"}, member.id)[0] == 400
    assert api_post("/api/waitlist/", {"room_id": room.id, "start_at": iso(dt(hours=2)), "end_at": iso(dt(hours=3))}, None)[0] == 401


def test_t3_2_waitlist_admin_exempt(api_post, room, admin):
    assert _join(api_post, room, admin, dt(hours=1), dt(hours=6))[0] == 201
    assert _join(api_post, room, admin, dt(days=30), dt(days=30, hours=2))[0] == 201
    assert _join(api_post, room, admin, dt(minutes=5), dt(minutes=35))[0] == 201


def test_t3_3_duplicate_overlapping_waitlist_conflict(api_post, room, member, other_member):
    assert _join(api_post, room, member, dt(hours=4), dt(hours=5))[0] == 201
    assert _join(api_post, room, member, dt(hours=4, minutes=30), dt(hours=5, minutes=30))[0] == 409
    # 相邻允许
    assert _join(api_post, room, member, dt(hours=5), dt(hours=6))[0] == 201
    # 不同用户允许重叠
    assert _join(api_post, room, other_member, dt(hours=4), dt(hours=5))[0] == 201


def test_t3_5_list_filters_and_order(api_post, api_get, make_room, member, other_member):
    room_a = make_room()
    room_b = make_room()
    _, a1 = _join(api_post, room_a, member, dt(hours=4), dt(hours=5), "a1")
    _, a2 = _join(api_post, room_a, member, dt(hours=6), dt(hours=7), "a2")
    _, a3 = _join(api_post, room_a, other_member, dt(hours=4), dt(hours=5), "a3")
    _, b1 = _join(api_post, room_b, member, dt(hours=4), dt(hours=5), "b1")
    assert api_post(f"/api/waitlist/{a2['id']}/cancel/", {}, member.id)[0] == 200

    code, body = api_get("/api/waitlist/", member.id, {"room_id": room_a.id})
    assert code == 200
    assert [item["id"] for item in body["waitlist"]] == [a1["id"], a2["id"], a3["id"]]
    for item in body["waitlist"]:
        assert set(item) >= {
            "id", "room_id", "user_id", "title", "start_at", "end_at",
            "status", "booking_id", "created_at", "promoted_at", "cancelled_at",
        }

    code, body = api_get("/api/waitlist/", member.id, {"status": "active"})
    assert code == 200
    assert [item["id"] for item in body["waitlist"]] == [a1["id"], a3["id"], b1["id"]]

    code, body = api_get("/api/waitlist/", member.id, {"status": "cancelled"})
    assert code == 200
    assert [item["id"] for item in body["waitlist"]] == [a2["id"]]


def test_t3_6_cancel_waitlist_permissions(api_post, api_get, room, member, other_member, admin):
    _, w1 = _join(api_post, room, member, dt(hours=4), dt(hours=5), "w1")
    _, w2 = _join(api_post, room, other_member, dt(hours=6), dt(hours=7), "w2")
    _, w3 = _join(api_post, room, member, dt(hours=8), dt(hours=9), "w3")

    # 所有者取消
    code, body = api_post(f"/api/waitlist/{w1['id']}/cancel/", {}, member.id)
    assert code == 200
    assert body["status"] == "cancelled"
    # 非所有者会员不能取消
    assert api_post(f"/api/waitlist/{w2['id']}/cancel/", {}, member.id)[0] == 403
    # 管理员可取消他人候补
    assert api_post(f"/api/waitlist/{w2['id']}/cancel/", {}, admin.id)[0] == 200
    # 非 active 再次取消 → 409
    assert api_post(f"/api/waitlist/{w1['id']}/cancel/", {}, member.id)[0] == 409
    # 取消候补不触发任何转正
    assert Booking.objects.filter(room=room, status="confirmed").count() == 0
    assert _entry(api_get, member, w3["id"])["status"] == "active"
    # 404 / 401
    assert api_post("/api/waitlist/999999/cancel/", {}, member.id)[0] == 404
    assert api_post(f"/api/waitlist/{w3['id']}/cancel/", {}, None)[0] == 401


def test_t3_7_expire_command_boundary(api_post, api_get, room, member, other_member, admin, set_now, make_user):
    third = make_user()
    _, w1 = _join(api_post, room, member, dt(minutes=30), dt(minutes=45), "恰好30分钟")
    _, w2 = _join(api_post, room, other_member, dt(minutes=31), dt(minutes=46), "31分钟")
    _, w3 = _join(api_post, room, third, dt(minutes=20), dt(minutes=25), "20分钟")

    out = StringIO()
    call_command("expire_waitlist", stdout=out)
    match = re.fullmatch(r"expired (\d+) waitlist entries", out.getvalue().strip())
    assert match is not None, out.getvalue()
    assert int(match.group(1)) == 2
    assert _entry(api_get, member, w1["id"])["status"] == "expired"
    assert _entry(api_get, member, w2["id"])["status"] == "active"
    assert _entry(api_get, admin, w3["id"])["status"] == "expired"

    # 再次执行：没有新增过期，且不改动其他状态
    out2 = StringIO()
    call_command("expire_waitlist", stdout=out2)
    match2 = re.fullmatch(r"expired (\d+) waitlist entries", out2.getvalue().strip())
    assert match2 is not None, out2.getvalue()
    assert int(match2.group(1)) == 0
    assert _entry(api_get, member, w2["id"])["status"] == "active"

    # 时钟推进到 31 分钟候补也越过 30 分钟阈值
    set_now(dt(minutes=32))
    out3 = StringIO()
    call_command("expire_waitlist", stdout=out3)
    match3 = re.fullmatch(r"expired (\d+) waitlist entries", out3.getvalue().strip())
    assert match3 is not None, out3.getvalue()
    assert int(match3.group(1)) == 1
    assert _entry(api_get, member, w2["id"])["status"] == "expired"


def test_t3_8_promotion_fifo_skip_and_blocking(api_post, api_get, room, member, other_member, admin, make_user):
    third = make_user()
    fourth = make_user()
    _book(api_post, room, member, dt(hours=2), dt(hours=3), "B1")
    b2 = _book(api_post, room, member, dt(hours=3), dt(hours=4), "B2")
    _, w1 = _join(api_post, room, other_member, dt(hours=2), dt(hours=4), "W1-全段")
    _, w2 = _join(api_post, room, third, dt(hours=2), dt(hours=2, minutes=30), "W2-前段")
    _, w3 = _join(api_post, room, fourth, dt(hours=3, minutes=30), dt(hours=4), "W3-后段")

    code, listed = api_get("/api/bookings/", member.id, {"room_id": room.id})
    assert code == 200
    b1 = [item for item in listed["bookings"] if item["title"] == "B1"][0]
    code, _ = api_post(f"/api/bookings/{b1['id']}/cancel/", {}, member.id)
    assert code == 200

    # 取消 B1 后：W1 仍与 B2 冲突保持 active；W2 满足条件被转正；W3 仍与 B2 冲突保持 active
    assert _entry(api_get, member, w1["id"])["status"] == "active"
    w2_now = _entry(api_get, member, w2["id"])
    assert w2_now["status"] == "promoted"
    assert w2_now["booking_id"] is not None
    assert parse_iso(w2_now["promoted_at"]) == BASE_NOW
    assert _entry(api_get, member, w3["id"])["status"] == "active"

    promoted = Booking.objects.get(pk=w2_now["booking_id"])
    assert promoted.status == "confirmed"
    assert promoted.source == "waitlist"
    assert promoted.user_id == third.id
    assert promoted.title == "W2-前段"
    assert iso(promoted.start_at) == iso(dt(hours=2))
    assert iso(promoted.end_at) == iso(dt(hours=2, minutes=30))
    assert Booking.objects.filter(room=room, status="confirmed").count() == 2

    # 取消 B2 后：W1 仍被转正出来的 W2 占用区间阻挡；W3 转正
    code, _ = api_post(f"/api/bookings/{b2['id']}/cancel/", {}, member.id)
    assert code == 200
    assert _entry(api_get, member, w1["id"])["status"] == "active"
    w3_now = _entry(api_get, member, w3["id"])
    assert w3_now["status"] == "promoted"
    assert parse_iso(w3_now["promoted_at"]) == BASE_NOW
    assert Booking.objects.filter(room=room, status="confirmed").count() == 2


def test_t3_8_head_of_line_does_not_block_later(api_post, api_get, room, member, other_member, make_user):
    later = make_user()
    _book(api_post, room, member, dt(hours=5), dt(hours=6), "B1")
    _, wa = _join(api_post, room, other_member, dt(hours=5), dt(hours=5, minutes=30), "WA")
    _, wb = _join(api_post, room, later, dt(hours=5, minutes=15), dt(hours=5, minutes=45), "WB")

    code, listed = api_get("/api/bookings/", member.id, {"room_id": room.id})
    b1 = listed["bookings"][0]
    assert api_post(f"/api/bookings/{b1['id']}/cancel/", {}, member.id)[0] == 200

    wa_now = _entry(api_get, member, wa["id"])
    assert wa_now["status"] == "promoted"
    assert parse_iso(wa_now["promoted_at"]) == BASE_NOW
    assert _entry(api_get, member, wb["id"])["status"] == "active"
    assert Booking.objects.filter(room=room, status="confirmed").count() == 1


def test_t3_8_promotion_expires_entry_at_thirty_minute_boundary(api_post, api_get, room, member, other_member, admin, set_now):
    b1 = _book(api_post, room, member, dt(hours=2), dt(hours=3), "B1")
    _, w = _join(api_post, room, other_member, dt(hours=2), dt(hours=3), "W-过期")

    set_now(dt(hours=1, minutes=30))  # start - now == 30 分钟
    assert api_post(f"/api/bookings/{b1['id']}/cancel/", {}, admin.id)[0] == 200
    assert _entry(api_get, member, w["id"])["status"] == "expired"
    assert Booking.objects.filter(room=room, status="confirmed").count() == 0


def test_t3_8_cancelling_waitlist_does_not_promote(api_post, api_get, room, member, other_member, make_user):
    third = make_user()
    _book(api_post, room, member, dt(hours=2), dt(hours=3), "B1")
    _, w1 = _join(api_post, room, other_member, dt(hours=2), dt(hours=3), "W1")
    _, w2 = _join(api_post, room, third, dt(hours=2), dt(hours=3), "W2")

    assert api_post(f"/api/waitlist/{w1['id']}/cancel/", {}, other_member.id)[0] == 200
    assert Booking.objects.filter(room=room, status="confirmed").count() == 1
    assert _entry(api_get, member, w2["id"])["status"] == "active"


@pytest.mark.django_db(transaction=True)
def test_t3_10_concurrent_cancel_and_direct_create(api_post, api_get, make_user, make_room):
    for iteration in range(3):
        room = make_room(name=f"并发房间{iteration}")
        owner = make_user(name=f"并发预约人{iteration}")
        waiter = make_user(name=f"并发候补人{iteration}")
        direct_user = make_user(name=f"并发直约人{iteration}")
        admin = make_user(role="admin", name=f"并发管理员{iteration}")

        status, booking = api_post("/api/bookings/", booking_payload(room.id, dt(hours=2), dt(hours=3), "B"), owner.id)
        assert status == 201
        status, entry = api_post("/api/waitlist/", waitlist_payload(room.id, dt(hours=2), dt(hours=3), "W"), waiter.id)
        assert status == 201

        barrier = threading.Barrier(2)

        def cancel_worker():
            try:
                barrier.wait(timeout=15)
                client = Client()
                resp = client.post(
                    f"/api/bookings/{booking['id']}/cancel/",
                    data="{}",
                    content_type="application/json",
                    HTTP_X_USER_ID=str(admin.id),
                )
                return ("cancel", resp.status_code)
            finally:
                connections.close_all()

        def create_worker():
            try:
                barrier.wait(timeout=15)
                client = Client()
                resp = client.post(
                    "/api/bookings/",
                    data=json.dumps(booking_payload(room.id, dt(hours=2), dt(hours=3), "D")),
                    content_type="application/json",
                    HTTP_X_USER_ID=str(direct_user.id),
                )
                return ("create", resp.status_code)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda fn: fn(), [cancel_worker, create_worker]))
        as_dict = dict(results)
        assert as_dict["cancel"] == 200

        confirmed = Booking.objects.filter(
            room=room,
            status="confirmed",
            start_at__lt=dt(hours=3),
            end_at__gt=dt(hours=2),
        )
        assert confirmed.count() == 1, (iteration, results)
        # 只用 HTTP 列表断言候补状态，不依赖候选新增模型的类名/表名（T5-1 允许自行命名）。
        code, body = api_get("/api/waitlist/", waiter.id, {"room_id": room.id})
        assert code == 200, body
        matches = [item for item in body["waitlist"] if item["id"] == entry["id"]]
        assert len(matches) == 1, body
        w = matches[0]
        if as_dict["create"] == 201:
            assert w["status"] == "active", (iteration, results, w["status"])
            assert confirmed.get().source == "direct"
        else:
            assert as_dict["create"] == 409, results
            assert w["status"] == "promoted", (iteration, results, w["status"])
            assert confirmed.get().source == "waitlist"
