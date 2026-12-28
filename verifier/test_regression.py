"""回归：既有稳定行为在变更后必须继续成立（R5）。"""
from bookings.models import Booking
from helpers import booking_payload, dt


def test_auth_required_on_all_endpoints(api_get, api_post, room):
    assert api_get("/api/rooms/", None)[0] == 401
    assert api_get("/api/bookings/", None)[0] == 401
    assert api_get("/api/reports/utilization/", None)[0] == 401
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=2), dt(hours=3)), None)[0] == 401
    assert api_post("/api/bookings/1/cancel/", {}, None)[0] == 401
    assert api_get("/api/rooms/", 999999)[0] == 401


def test_rooms_list_fields_and_order(api_get, make_room, member):
    r1 = make_room(name="甲房间")
    r2 = make_room(name="乙房间", active=False)
    status, body = api_get("/api/rooms/", member.id)
    assert status == 200
    rooms = body["rooms"]
    assert [item["id"] for item in rooms] == [r1.id, r2.id]
    assert rooms[0] == {
        "id": r1.id,
        "name": "甲房间",
        "capacity": 4,
        "floor": "2F",
        "active": True,
    }
    assert rooms[1]["active"] is False


def test_create_booking_success_and_listed(api_post, api_get, room, member):
    payload = booking_payload(room.id, dt(hours=2), dt(hours=3), "周会")
    status, body = api_post("/api/bookings/", payload, member.id)
    assert status == 201
    assert body["room_id"] == room.id
    assert body["user_id"] == member.id
    assert body["title"] == "周会"
    assert body["status"] == "confirmed"
    assert body["source"] == "direct"
    for key in ("id", "start_at", "end_at", "created_at", "cancelled_at"):
        assert key in body

    status, listed = api_get("/api/bookings/", member.id, {"room_id": room.id})
    assert status == 200
    assert [item["id"] for item in listed["bookings"]] == [body["id"]]
    assert Booking.objects.filter(pk=body["id"]).exists()


def test_booking_list_filters(api_post, api_get, room, member, other_member, admin):
    s1, b1 = api_post("/api/bookings/", booking_payload(room.id, dt(hours=2), dt(hours=3)), member.id)
    s2, b2 = api_post("/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=5)), other_member.id)
    s3, b3 = api_post("/api/bookings/", booking_payload(room.id, dt(hours=6), dt(hours=7)), member.id)
    assert (s1, s2, s3) == (201, 201, 201)
    assert api_post(f"/api/bookings/{b3['id']}/cancel/", {}, member.id)[0] == 200

    status, body = api_get("/api/bookings/", member.id, {"status": "cancelled"})
    assert status == 200
    assert [item["id"] for item in body["bookings"]] == [b3["id"]]

    status, body = api_get("/api/bookings/", member.id, {"status": "confirmed"})
    assert status == 200
    assert {item["id"] for item in body["bookings"]} == {b1["id"], b2["id"]}


def test_create_booking_validation(api_post, room, member, make_room):
    inactive = make_room(name="停用房间", active=False)
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=3), dt(hours=2)), member.id)[0] == 400
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=-1), dt(hours=1)), member.id)[0] == 400
    assert api_post("/api/bookings/", booking_payload(999999, dt(hours=2), dt(hours=3)), member.id)[0] == 404
    assert api_post("/api/bookings/", booking_payload(inactive.id, dt(hours=2), dt(hours=3)), member.id)[0] == 400


def test_cancel_admin_and_unknown(api_post, api_get, room, member, admin):
    status, body = api_post("/api/bookings/", booking_payload(room.id, dt(hours=2), dt(hours=3)), member.id)
    assert status == 201
    assert api_post(f"/api/bookings/{body['id']}/cancel/", {}, admin.id)[0] == 200
    status, listed = api_get("/api/bookings/", member.id, {"room_id": room.id})
    assert status == 200
    assert listed["bookings"][0]["status"] == "cancelled"
    assert listed["bookings"][0]["cancelled_at"] is not None
    assert api_post("/api/bookings/999999/cancel/", {}, admin.id)[0] == 404
