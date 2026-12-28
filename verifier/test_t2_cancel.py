"""T2：取消规则（60 分钟边界、管理员强制取消、幂等）。"""
from bookings.models import Booking
from helpers import booking_payload, dt


def _confirmed(api_post, room, member, start, end):
    status, body = api_post("/api/bookings/", booking_payload(room.id, start, end), member.id)
    assert status == 201
    return body


def test_t2_5_owner_cancel_exactly_sixty_minutes_before_allowed(api_post, room, member, set_now):
    body = _confirmed(api_post, room, member, dt(hours=10), dt(hours=11))
    set_now(dt(hours=9))  # now == start - 60min
    status, resp = api_post(f"/api/bookings/{body['id']}/cancel/", {}, member.id)
    assert status == 200
    assert resp["status"] == "cancelled"
    booking = Booking.objects.get(pk=body["id"])
    assert booking.status == "cancelled"
    assert booking.cancelled_by_id == member.id


def test_t2_5_owner_cancel_inside_sixty_minutes_forbidden(api_post, room, member, set_now):
    body = _confirmed(api_post, room, member, dt(hours=10), dt(hours=11))
    set_now(dt(hours=9, seconds=1))  # 59 分 59 秒
    assert api_post(f"/api/bookings/{body['id']}/cancel/", {}, member.id)[0] == 403
    assert Booking.objects.get(pk=body["id"]).status == "confirmed"


def test_t2_5_owner_cancel_after_start_forbidden(api_post, room, member, set_now):
    body = _confirmed(api_post, room, member, dt(hours=10), dt(hours=11))
    set_now(dt(hours=10, minutes=5))
    assert api_post(f"/api/bookings/{body['id']}/cancel/", {}, member.id)[0] == 403


def test_t2_6_admin_can_cancel_inside_sixty_minutes(api_post, room, member, admin, set_now):
    body = _confirmed(api_post, room, member, dt(hours=10), dt(hours=11))
    set_now(dt(hours=9, minutes=30))
    status, resp = api_post(f"/api/bookings/{body['id']}/cancel/", {}, admin.id)
    assert status == 200
    assert resp["status"] == "cancelled"
    assert Booking.objects.get(pk=body["id"]).cancelled_by_id == admin.id


def test_t2_6_admin_can_cancel_ongoing_booking(api_post, room, member, admin, set_now):
    body = _confirmed(api_post, room, member, dt(hours=10), dt(hours=11))
    set_now(dt(hours=10, minutes=30))
    assert api_post(f"/api/bookings/{body['id']}/cancel/", {}, admin.id)[0] == 200


def test_t2_7_non_owner_member_cancel_forbidden(api_post, room, member, other_member):
    body = _confirmed(api_post, room, member, dt(hours=10), dt(hours=11))
    assert api_post(f"/api/bookings/{body['id']}/cancel/", {}, other_member.id)[0] == 403
    assert Booking.objects.get(pk=body["id"]).status == "confirmed"


def test_t2_8_cancel_requires_auth_and_unknown_404(api_post, room, member):
    body = _confirmed(api_post, room, member, dt(hours=10), dt(hours=11))
    assert api_post(f"/api/bookings/{body['id']}/cancel/", {}, None)[0] == 401
    assert api_post("/api/bookings/999999/cancel/", {}, member.id)[0] == 404


def test_t2_8_repeat_cancel_idempotent_and_no_promotion(api_post, api_get, room, member, other_member):
    # 第一次取消：没有候补，正常完成
    body = _confirmed(api_post, room, member, dt(hours=10), dt(hours=11))
    assert api_post(f"/api/bookings/{body['id']}/cancel/", {}, member.id)[0] == 200
    # 之后加入一条候补（时段已空闲，T3-1 允许加入）
    status, entry = api_post("/api/waitlist/", {
        "room_id": room.id,
        "start_at": body["start_at"],
        "end_at": body["end_at"],
        "title": "重复取消不应转正",
    }, other_member.id)
    assert status == 201
    assert entry["status"] == "active"
    # 第二次取消：200 幂等，且不得触发转正
    status, resp = api_post(f"/api/bookings/{body['id']}/cancel/", {}, member.id)
    assert status == 200
    assert resp["status"] == "cancelled"
    assert Booking.objects.filter(room=room, status="confirmed").count() == 0
    status, listed = api_get("/api/waitlist/", member.id, {"room_id": room.id, "status": "active"})
    assert status == 200
    assert [item["id"] for item in listed["waitlist"]] == [entry["id"]]
    assert listed["waitlist"][0]["status"] == "active"
    assert listed["waitlist"][0]["booking_id"] is None
