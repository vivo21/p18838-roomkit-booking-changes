"""需求变更后的新增行为测试（参考解自带）。"""
import json
from datetime import datetime, timedelta, timezone
from io import StringIO

import pytest
from django.core.management import call_command
from django.test import Client

from bookings.models import Booking, Room, User, WaitlistEntry

BASE_NOW = datetime(2027, 3, 10, 8, 0, tzinfo=timezone.utc)


def iso(dt):
    return dt.isoformat().replace("+00:00", "Z")


def rel(**kwargs):
    return BASE_NOW + timedelta(**kwargs)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setenv("BOOKROOM_NOW", iso(BASE_NOW))
    return BASE_NOW


@pytest.fixture
def member(db):
    return User.objects.create(name="变更测试会员甲", role=User.ROLE_MEMBER)


@pytest.fixture
def other_member(db):
    return User.objects.create(name="变更测试会员乙", role=User.ROLE_MEMBER)


@pytest.fixture
def admin(db):
    return User.objects.create(name="变更测试管理员", role=User.ROLE_ADMIN)


@pytest.fixture
def room(db):
    return Room.objects.create(name="变更测试会议室", capacity=6, floor="5F", active=True)


def post(client, path, payload, user=None):
    headers = {"HTTP_X_USER_ID": str(user.id)} if user else {}
    return client.post(
        path, data=json.dumps(payload), content_type="application/json", **headers
    )


def get(client, path, user=None, params=None):
    headers = {"HTTP_X_USER_ID": str(user.id)} if user else {}
    return client.get(path, params or {}, **headers)


def payload(room, start, end, title="测试"):
    return {
        "room_id": room.id,
        "start_at": iso(start),
        "end_at": iso(end),
        "title": title,
    }


def test_member_two_hour_boundary(client, member, room):
    ok = payload(room, rel(hours=2), rel(hours=4))
    assert post(client, "/api/bookings/", ok, member).status_code == 201
    over = payload(room, rel(hours=5), rel(hours=7, seconds=1))
    assert post(client, "/api/bookings/", over, member).status_code == 400


def test_admin_exempt_but_conflict_still_applies(client, member, admin, room):
    assert post(client, "/api/bookings/", payload(room, rel(hours=2), rel(hours=3)), member).status_code == 201
    conflict = payload(room, rel(hours=2), rel(hours=3))
    assert post(client, "/api/bookings/", conflict, admin).status_code == 409
    long_booking = payload(room, rel(hours=4), rel(hours=10))
    assert post(client, "/api/bookings/", long_booking, admin).status_code == 201
    far = payload(room, rel(days=30), rel(days=30, hours=1))
    assert post(client, "/api/bookings/", far, admin).status_code == 201


def test_overlap_and_adjacent(client, member, room):
    first = payload(room, rel(hours=2), rel(hours=3))
    assert post(client, "/api/bookings/", first, member).status_code == 201
    overlap = payload(room, rel(hours=2, minutes=30), rel(hours=3, minutes=30))
    assert post(client, "/api/bookings/", overlap, member).status_code == 409
    adjacent = payload(room, rel(hours=3), rel(hours=4))
    assert post(client, "/api/bookings/", adjacent, member).status_code == 201


def test_cancel_sixty_minute_boundary(client, member, room, monkeypatch):
    response = post(client, "/api/bookings/", payload(room, rel(hours=10), rel(hours=11)), member)
    booking_id = response.json()["id"]
    monkeypatch.setenv("BOOKROOM_NOW", iso(rel(hours=9, seconds=1)))
    assert post(client, f"/api/bookings/{booking_id}/cancel/", {}, member).status_code == 403
    monkeypatch.setenv("BOOKROOM_NOW", iso(rel(hours=9)))
    assert post(client, f"/api/bookings/{booking_id}/cancel/", {}, member).status_code == 200


def test_waitlist_duplicate_and_cancel(client, member, other_member, room):
    first = post(client, "/api/waitlist/", payload(room, rel(hours=2), rel(hours=3)), member)
    assert first.status_code == 201
    duplicate = post(client, "/api/waitlist/", payload(room, rel(hours=2, minutes=30), rel(hours=3, minutes=30)), member)
    assert duplicate.status_code == 409
    other = post(client, "/api/waitlist/", payload(room, rel(hours=2), rel(hours=3)), other_member)
    assert other.status_code == 201
    response = post(client, f"/api/waitlist/{first.json()['id']}/cancel/", {}, member)
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert post(client, f"/api/waitlist/{first.json()['id']}/cancel/", {}, member).status_code == 409


def test_waitlist_promotion_fifo(client, member, other_member, admin, room):
    created = post(client, "/api/bookings/", payload(room, rel(hours=2), rel(hours=3), "占用"), member)
    assert created.status_code == 201
    first = post(client, "/api/waitlist/", payload(room, rel(hours=2), rel(hours=2, minutes=30), "先到"), other_member)
    second = post(client, "/api/waitlist/", payload(room, rel(hours=2, minutes=15), rel(hours=2, minutes=45), "后到"), member)
    assert first.status_code == 201 and second.status_code == 201

    response = post(client, f"/api/bookings/{created.json()['id']}/cancel/", {}, admin)
    assert response.status_code == 200
    entries = {item["id"]: item for item in get(client, "/api/waitlist/", admin).json()["waitlist"]}
    assert entries[first.json()["id"]]["status"] == "promoted"
    assert entries[second.json()["id"]]["status"] == "active"
    promoted = Booking.objects.get(pk=entries[first.json()["id"]]["booking_id"])
    assert promoted.source == "waitlist"
    assert promoted.status == "confirmed"


def test_expire_waitlist_command(client, member, other_member, room, monkeypatch):
    early = post(client, "/api/waitlist/", payload(room, rel(minutes=30), rel(minutes=45)), member)
    steady = post(client, "/api/waitlist/", payload(room, rel(minutes=31), rel(minutes=46)), other_member)
    assert early.status_code == 201 and steady.status_code == 201
    out = StringIO()
    call_command("expire_waitlist", stdout=out)
    assert "1" in out.getvalue()
    assert WaitlistEntry.objects.get(pk=early.json()["id"]).status == "expired"
    assert WaitlistEntry.objects.get(pk=steady.json()["id"]).status == "active"
    monkeypatch.setenv("BOOKROOM_NOW", iso(rel(minutes=2)))
    call_command("expire_waitlist", stdout=StringIO())
    assert WaitlistEntry.objects.get(pk=steady.json()["id"]).status == "expired"


def test_report_admin_only_and_intersection_seconds(client, member, admin, room, monkeypatch):
    start = datetime(2027, 3, 10, 0, 0, tzinfo=timezone.utc)
    end = datetime(2027, 3, 11, 0, 0, tzinfo=timezone.utc)
    params = {"from": iso(start), "to": iso(end)}
    # 在窗口开始前一天创建（跨窗口边界的预约必须从未来开始）
    monkeypatch.setenv("BOOKROOM_NOW", iso(datetime(2027, 3, 9, 0, 0, tzinfo=timezone.utc)))
    assert get(client, "/api/reports/utilization/", member, params).status_code == 403
    booking = post(client, "/api/bookings/", payload(room, datetime(2027, 3, 9, 23, 0, tzinfo=timezone.utc), datetime(2027, 3, 10, 1, 30, tzinfo=timezone.utc)), admin)
    assert booking.status_code == 201
    response = get(client, "/api/reports/utilization/", admin, params)
    assert response.status_code == 200
    row = response.json()["rooms"][0]
    assert row["window_seconds"] == 86400
    assert row["booked_seconds"] == 5400
    assert row["booking_count"] == 1
    assert abs(row["utilization"] - 5400 / 86400) < 1e-9
