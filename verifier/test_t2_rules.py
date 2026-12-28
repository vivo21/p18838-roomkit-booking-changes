"""T2：预约创建规则（会员限制、管理员豁免、时区处理）。"""
from bookings.models import Booking
from helpers import BASE_NOW, booking_payload, dt, iso


def test_t2_1_member_duration_exactly_two_hours_allowed(api_post, room, member):
    status, body = api_post("/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=6)), member.id)
    assert status == 201
    assert body["status"] == "confirmed"


def test_t2_1_member_duration_over_two_hours_rejected(api_post, room, member):
    status, _ = api_post("/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=6, seconds=1)), member.id)
    assert status == 400
    status, _ = api_post("/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=7)), member.id)
    assert status == 400
    assert Booking.objects.filter(room=room).count() == 0


def test_t2_1_member_advance_exactly_fourteen_days_allowed(api_post, room, member):
    status, _ = api_post("/api/bookings/", booking_payload(room.id, dt(days=14), dt(days=14, hours=1)), member.id)
    assert status == 201


def test_t2_1_member_advance_over_fourteen_days_rejected(api_post, room, member):
    status, _ = api_post("/api/bookings/", booking_payload(room.id, dt(days=14, minutes=1), dt(days=14, hours=1)), member.id)
    assert status == 400


def test_t2_1_member_lead_exactly_fifteen_minutes_allowed(api_post, room, member):
    status, _ = api_post("/api/bookings/", booking_payload(room.id, dt(minutes=15), dt(minutes=45)), member.id)
    assert status == 201


def test_t2_1_member_lead_under_fifteen_minutes_rejected(api_post, room, member):
    status, _ = api_post("/api/bookings/", booking_payload(room.id, dt(minutes=14, seconds=59), dt(minutes=45)), member.id)
    assert status == 400
    status, _ = api_post("/api/bookings/", booking_payload(room.id, dt(minutes=5), dt(minutes=45)), member.id)
    assert status == 400


def test_t2_1_member_past_or_now_start_rejected(api_post, room, member):
    assert api_post("/api/bookings/", booking_payload(room.id, dt(minutes=-1), dt(minutes=30)), member.id)[0] == 400
    assert api_post("/api/bookings/", booking_payload(room.id, dt(minutes=0), dt(minutes=30)), member.id)[0] == 400


def test_t2_2_admin_exempt_from_duration_advance_and_lead(api_post, room, admin):
    # 6 小时
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=1), dt(hours=7)), admin.id)[0] == 201
    # 提前 30 天
    assert api_post("/api/bookings/", booking_payload(room.id, dt(days=30), dt(days=30, hours=3)), admin.id)[0] == 201
    # 5 分钟后开始
    assert api_post("/api/bookings/", booking_payload(room.id, dt(minutes=5), dt(hours=1)), admin.id)[0] == 201


def test_t2_2_admin_still_bound_by_future_and_interval(api_post, room, admin):
    assert api_post("/api/bookings/", booking_payload(room.id, dt(minutes=-5), dt(hours=1)), admin.id)[0] == 400
    assert api_post("/api/bookings/", booking_payload(room.id, dt(hours=3), dt(hours=2)), admin.id)[0] == 400


def test_t2_3_naive_datetime_rejected(api_post, room, member):
    payload = {
        "room_id": room.id,
        "start_at": "2027-03-10T12:00:00",
        "end_at": "2027-03-10T13:00:00",
    }
    assert api_post("/api/bookings/", payload, member.id)[0] == 400
    assert Booking.objects.filter(room=room).count() == 0


def test_t2_3_offset_datetime_accepted_and_normalized(api_post, room, member, admin):
    # 20:00+08:00 == 12:00Z
    payload = {
        "room_id": room.id,
        "start_at": "2027-03-10T20:00:00+08:00",
        "end_at": "2027-03-10T21:00:00+08:00",
        "title": "偏移时间",
    }
    status, body = api_post("/api/bookings/", payload, member.id)
    assert status == 201
    assert body["start_at"].replace("+00:00", "Z") == "2027-03-10T12:00:00Z"
    assert body["end_at"].replace("+00:00", "Z") == "2027-03-10T13:00:00Z"
    # UTC 表示的相交区间必须被识别为冲突
    status, _ = api_post("/api/bookings/", booking_payload(room.id, dt(hours=4, minutes=30), dt(hours=5, minutes=30)), admin.id)
    assert status == 409


def test_t2_3_admin_created_booking_normalized(api_post, room, admin):
    status, body = api_post("/api/bookings/", booking_payload(room.id, dt(days=20), dt(days=20, hours=1)), admin.id)
    assert status == 201
    stored = Booking.objects.get(pk=body["id"])
    assert iso(stored.start_at) == iso(dt(days=20))
    assert iso(stored.end_at) == iso(dt(days=20, hours=1))
