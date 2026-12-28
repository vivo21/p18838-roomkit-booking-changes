"""T5：错误响应 JSON、超长标题截断、未知用户 401（第 2 轮补充的确定性断言）。"""
import json

import pytest
from django.test import Client

from bookings.models import Booking
from helpers import booking_payload, dt, iso, waitlist_payload


def _request(client, method, path, payload=None, user_id=None, content_type="application/json"):
    headers = {}
    if user_id is not None:
        headers["HTTP_X_USER_ID"] = str(user_id)
    if method == "POST":
        data = payload if isinstance(payload, str) else json.dumps(payload or {}, ensure_ascii=False)
        return client.post(path, data=data, content_type=content_type, **headers)
    return client.get(path, payload or {}, **headers)


def _assert_json(response, status=None):
    if status is not None:
        assert response.status_code == status, response.content[:200]
    content_type = response.get("Content-Type", "")
    assert content_type.startswith("application/json"), (response.status_code, content_type)
    parsed = json.loads(response.content.decode("utf-8"))
    assert isinstance(parsed, (dict, list))


def test_t5_7_error_responses_are_json(member, other_member, admin, room):
    client = Client()
    # 401：缺少身份 / 未知用户
    _assert_json(_request(client, "GET", "/api/rooms/"), 401)
    _assert_json(_request(client, "GET", "/api/rooms/", user_id=999999), 401)
    # 400：非法区间 / 无时区时间
    _assert_json(_request(client, "POST", "/api/bookings/", booking_payload(room.id, dt(hours=3), dt(hours=2)), member.id), 400)
    naive = {"room_id": room.id, "start_at": "2027-03-10T12:00:00", "end_at": "2027-03-10T13:00:00"}
    _assert_json(_request(client, "POST", "/api/bookings/", naive, member.id), 400)
    # 404：未知会议室（预约/候补）
    _assert_json(_request(client, "POST", "/api/bookings/", booking_payload(999999, dt(hours=2), dt(hours=3)), member.id), 404)
    _assert_json(_request(client, "POST", "/api/waitlist/", waitlist_payload(999999, dt(hours=2), dt(hours=3)), member.id), 404)

    created = _request(client, "POST", "/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=5)), member.id)
    assert created.status_code == 201
    booking_id = created.json()["id"]
    # 409：重叠冲突
    _assert_json(_request(client, "POST", "/api/bookings/", booking_payload(room.id, dt(hours=4), dt(hours=5)), other_member.id), 409)
    # 403：非所有者取消 / 会员读报表
    _assert_json(_request(client, "POST", f"/api/bookings/{booking_id}/cancel/", {}, other_member.id), 403)
    report_params = {"from": iso(dt(days=1)), "to": iso(dt(days=2))}
    _assert_json(_request(client, "GET", "/api/reports/utilization/", report_params, member.id), 403)
    # 404：未知预约取消
    _assert_json(_request(client, "POST", "/api/bookings/999999/cancel/", {}, member.id), 404)


def test_t5_6_long_title_truncated_to_120(member, room, api_get, api_post):
    long_title = "标" * 150
    status, body = api_post("/api/bookings/", booking_payload(room.id, dt(hours=2), dt(hours=3), long_title), member.id)
    assert status == 201
    assert body["title"] == long_title[:120]
    assert len(body["title"]) == 120
    stored = Booking.objects.get(pk=body["id"])
    assert stored.title == long_title[:120]
    code, listed = api_get("/api/bookings/", member.id, {"room_id": room.id})
    assert code == 200
    assert listed["bookings"][0]["title"] == long_title[:120]

    status, entry = api_post("/api/waitlist/", waitlist_payload(room.id, dt(hours=4), dt(hours=5), long_title), member.id)
    assert status == 201
    assert entry["title"] == long_title[:120]
    code, wl = api_get("/api/waitlist/", member.id, {"room_id": room.id})
    assert code == 200
    assert wl["waitlist"][0]["title"] == long_title[:120]


def test_t5_1_unknown_user_id_is_401(room, member):
    client = Client()
    uid = 999999
    payload = booking_payload(room.id, dt(hours=2), dt(hours=3))
    _assert_json(_request(client, "GET", "/api/rooms/", user_id=uid), 401)
    _assert_json(_request(client, "GET", "/api/bookings/", user_id=uid), 401)
    _assert_json(_request(client, "POST", "/api/bookings/", payload, uid), 401)
    _assert_json(_request(client, "POST", "/api/bookings/999999/cancel/", {}, uid), 401)
    _assert_json(_request(client, "GET", "/api/waitlist/", user_id=uid), 401)
    _assert_json(_request(client, "POST", "/api/waitlist/", waitlist_payload(room.id, dt(hours=2), dt(hours=3)), uid), 401)
    _assert_json(_request(client, "GET", "/api/reports/utilization/", {"from": iso(dt(days=1)), "to": iso(dt(days=2))}, uid), 401)
