"""RoomKit v2 既有测试（原 v1 回归用例已随 T2/T4 变更更新）。

保留的用例描述运维要求必须继续成立的稳定行为；与旧规则绑定的用例已按
最终口径更新期望值（2 小时、14 天、非所有者 403、报表按 confirmed 交集时长）。
"""
import json
from datetime import datetime, timedelta, timezone

import pytest
from django.test import Client

from bookings.models import Booking, Room, User

BASE_NOW = datetime(2027, 3, 10, 8, 0, tzinfo=timezone.utc)


def iso(dt):
    return dt.isoformat().replace("+00:00", "Z")


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setenv("BOOKROOM_NOW", iso(BASE_NOW))
    return BASE_NOW


@pytest.fixture
def member(db):
    return User.objects.create(name="测试会员甲", role=User.ROLE_MEMBER)


@pytest.fixture
def other_member(db):
    return User.objects.create(name="测试会员乙", role=User.ROLE_MEMBER)


@pytest.fixture
def admin(db):
    return User.objects.create(name="测试管理员", role=User.ROLE_ADMIN)


@pytest.fixture
def room(db):
    return Room.objects.create(name="测试会议室", capacity=6, floor="5F", active=True)


@pytest.fixture
def client():
    return Client()


def post(client, path, payload, user=None):
    headers = {"HTTP_X_USER_ID": str(user.id)} if user else {}
    return client.post(
        path, data=json.dumps(payload), content_type="application/json", **headers
    )


def get(client, path, user=None):
    headers = {"HTTP_X_USER_ID": str(user.id)} if user else {}
    return client.get(path, **headers)


def make_booking(user, room, start_offset_hours=2, duration_minutes=60, status="confirmed"):
    start = BASE_NOW + timedelta(hours=start_offset_hours)
    return Booking.objects.create(
        room=room,
        user=user,
        title="既有数据",
        start_at=start,
        end_at=start + timedelta(minutes=duration_minutes),
        status=status,
        created_at=BASE_NOW,
    )


def test_auth_required(client, room):
    assert client.get("/api/rooms/").status_code == 401
    assert client.post("/api/bookings/", data="{}", content_type="application/json").status_code == 401
    assert client.get("/api/reports/utilization/").status_code == 401


def test_rooms_list(client, member, room):
    response = get(client, "/api/rooms/", member)
    assert response.status_code == 200
    rooms = response.json()["rooms"]
    assert rooms == [
        {
            "id": room.id,
            "name": "测试会议室",
            "capacity": 6,
            "floor": "5F",
            "active": True,
        }
    ]


def test_create_booking_success(client, member, room):
    payload = {
        "room_id": room.id,
        "start_at": iso(BASE_NOW + timedelta(hours=2)),
        "end_at": iso(BASE_NOW + timedelta(hours=3)),
        "title": "周会",
    }
    response = post(client, "/api/bookings/", payload, member)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "confirmed"
    assert body["source"] == "direct"
    assert body["user_id"] == member.id
    assert body["room_id"] == room.id
    assert body["title"] == "周会"
    assert Booking.objects.filter(pk=body["id"]).exists()


def test_create_booking_invalid_interval(client, member, room):
    payload = {
        "room_id": room.id,
        "start_at": iso(BASE_NOW + timedelta(hours=3)),
        "end_at": iso(BASE_NOW + timedelta(hours=2)),
    }
    assert post(client, "/api/bookings/", payload, member).status_code == 400


def test_create_booking_past_start(client, member, room):
    payload = {
        "room_id": room.id,
        "start_at": iso(BASE_NOW - timedelta(hours=1)),
        "end_at": iso(BASE_NOW + timedelta(hours=1)),
    }
    assert post(client, "/api/bookings/", payload, member).status_code == 400


def test_create_booking_unknown_room(client, member):
    payload = {
        "room_id": 999999,
        "start_at": iso(BASE_NOW + timedelta(hours=2)),
        "end_at": iso(BASE_NOW + timedelta(hours=3)),
    }
    assert post(client, "/api/bookings/", payload, member).status_code == 404


def test_create_booking_inactive_room(client, member):
    inactive = Room.objects.create(name="停用房间", active=False)
    payload = {
        "room_id": inactive.id,
        "start_at": iso(BASE_NOW + timedelta(hours=2)),
        "end_at": iso(BASE_NOW + timedelta(hours=3)),
    }
    assert post(client, "/api/bookings/", payload, member).status_code == 400


def test_member_duration_over_two_hours_rejected(client, member, room):
    payload = {
        "room_id": room.id,
        "start_at": iso(BASE_NOW + timedelta(hours=2)),
        "end_at": iso(BASE_NOW + timedelta(hours=5)),
    }
    assert post(client, "/api/bookings/", payload, member).status_code == 400


def test_member_duration_far_over_limit_rejected(client, member, room):
    payload = {
        "room_id": room.id,
        "start_at": iso(BASE_NOW + timedelta(hours=2)),
        "end_at": iso(BASE_NOW + timedelta(hours=6, minutes=1)),
    }
    assert post(client, "/api/bookings/", payload, member).status_code == 400


def test_member_advance_over_fourteen_days_rejected(client, member, room):
    start = BASE_NOW + timedelta(days=20)
    payload = {
        "room_id": room.id,
        "start_at": iso(start),
        "end_at": iso(start + timedelta(hours=1)),
    }
    assert post(client, "/api/bookings/", payload, member).status_code == 400


def test_member_advance_far_over_limit_rejected(client, member, room):
    start = BASE_NOW + timedelta(days=30, hours=1)
    payload = {
        "room_id": room.id,
        "start_at": iso(start),
        "end_at": iso(start + timedelta(hours=1)),
    }
    assert post(client, "/api/bookings/", payload, member).status_code == 400


def test_list_bookings_filters(client, member, other_member, room):
    first = make_booking(member, room, start_offset_hours=2)
    second = make_booking(other_member, room, start_offset_hours=5)
    cancelled = make_booking(member, room, start_offset_hours=8, status="cancelled")

    response = get(client, f"/api/bookings/?room_id={room.id}", member)
    assert response.status_code == 200
    ids = {item["id"] for item in response.json()["bookings"]}
    assert ids == {first.id, second.id, cancelled.id}

    response = get(client, "/api/bookings/?status=cancelled", member)
    assert [item["id"] for item in response.json()["bookings"]] == [cancelled.id]


def test_cancel_own_booking(client, member, room):
    booking = make_booking(member, room, start_offset_hours=5)
    response = post(client, f"/api/bookings/{booking.id}/cancel/", {}, member)
    assert response.status_code == 200
    booking.refresh_from_db()
    assert booking.status == "cancelled"
    assert booking.cancelled_at == BASE_NOW
    assert booking.cancelled_by_id == member.id


def test_cancel_idempotent(client, member, room):
    booking = make_booking(member, room, start_offset_hours=5)
    assert post(client, f"/api/bookings/{booking.id}/cancel/", {}, member).status_code == 200
    assert post(client, f"/api/bookings/{booking.id}/cancel/", {}, member).status_code == 200


def test_non_owner_member_cancel_forbidden(client, member, other_member, room):
    booking = make_booking(member, room, start_offset_hours=5)
    response = post(client, f"/api/bookings/{booking.id}/cancel/", {}, other_member)
    assert response.status_code == 403
    booking.refresh_from_db()
    assert booking.status == "confirmed"


def test_admin_can_cancel(client, member, admin, room):
    booking = make_booking(member, room, start_offset_hours=1)
    response = post(client, f"/api/bookings/{booking.id}/cancel/", {}, admin)
    assert response.status_code == 200
    booking.refresh_from_db()
    assert booking.status == "cancelled"


def test_report_counts_confirmed_overlap_seconds(client, member, admin, room):
    make_booking(member, room, start_offset_hours=2)
    make_booking(member, room, start_offset_hours=8, status="cancelled")
    params = "from=%s&to=%s" % (
        iso(BASE_NOW).replace(":", "%3A").replace("+", "%2B"),
        iso(BASE_NOW + timedelta(days=1)).replace(":", "%3A").replace("+", "%2B"),
    )
    response = get(client, "/api/reports/utilization/?" + params, admin)
    assert response.status_code == 200
    rows = response.json()["rooms"]
    assert rows[0]["room_id"] == room.id
    assert rows[0]["booking_count"] == 2
    assert rows[0]["window_seconds"] == 86400
    assert rows[0]["booked_seconds"] == 7200
    assert abs(rows[0]["utilization"] - 7200 / 86400) < 1e-9
