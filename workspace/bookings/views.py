"""RoomKit v2 视图（参考解）。"""
import json
from datetime import datetime, timezone as dt_timezone

from django.http import JsonResponse
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt

from . import clock, services
from .models import Booking, Room, User, WaitlistEntry


def _error(status, code, detail=""):
    return JsonResponse({"error": code, "detail": detail}, status=status)


def _iso(value):
    if value is None:
        return None
    return value.astimezone(dt_timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_dt(value):
    if not isinstance(value, str):
        return None
    parsed = parse_datetime(value)
    if parsed is None or parsed.tzinfo is None:
        return None
    return parsed.astimezone(dt_timezone.utc)


def current_user(request):
    raw = request.headers.get("X-User-Id")
    if not raw:
        return None
    try:
        user_id = int(raw)
    except (TypeError, ValueError):
        return None
    return User.objects.filter(pk=user_id).first()


def serialize_room(room):
    return {
        "id": room.id,
        "name": room.name,
        "capacity": room.capacity,
        "floor": room.floor,
        "active": room.active,
    }


def serialize_booking(booking):
    return {
        "id": booking.id,
        "room_id": booking.room_id,
        "user_id": booking.user_id,
        "title": booking.title,
        "start_at": _iso(booking.start_at),
        "end_at": _iso(booking.end_at),
        "status": booking.status,
        "source": booking.source,
        "created_at": _iso(booking.created_at),
        "cancelled_at": _iso(booking.cancelled_at),
    }


def serialize_waitlist(entry):
    return {
        "id": entry.id,
        "room_id": entry.room_id,
        "user_id": entry.user_id,
        "title": entry.title,
        "start_at": _iso(entry.start_at),
        "end_at": _iso(entry.end_at),
        "status": entry.status,
        "booking_id": entry.booking_id,
        "created_at": _iso(entry.created_at),
        "promoted_at": _iso(entry.promoted_at),
        "cancelled_at": _iso(entry.cancelled_at),
    }


def _json_body(request):
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def _room_or_error(data):
    room_id = data.get("room_id")
    try:
        room = Room.objects.get(pk=int(room_id))
    except (Room.DoesNotExist, TypeError, ValueError):
        return None, _error(404, "room_not_found", "会议室不存在")
    if not room.active:
        return None, _error(400, "room_inactive", "会议室已停用")
    return room, None


def _title(data):
    title = data.get("title") or ""
    if not isinstance(title, str):
        title = str(title)
    return title


@csrf_exempt
def rooms_list(request):
    user = current_user(request)
    if user is None:
        return _error(401, "unauthorized", "缺少或无效的 X-User-Id")
    if request.method != "GET":
        return _error(405, "method_not_allowed", "仅支持 GET")
    rooms = Room.objects.all().order_by("id")
    return JsonResponse({"rooms": [serialize_room(room) for room in rooms]})


@csrf_exempt
def bookings_collection(request):
    user = current_user(request)
    if user is None:
        return _error(401, "unauthorized", "缺少或无效的 X-User-Id")

    if request.method == "GET":
        queryset = Booking.objects.all()
        room_id = request.GET.get("room_id")
        if room_id not in (None, ""):
            try:
                queryset = queryset.filter(room_id=int(room_id))
            except (TypeError, ValueError):
                return _error(400, "invalid_room_id", "room_id 必须是整数")
        status = request.GET.get("status")
        if status not in (None, ""):
            queryset = queryset.filter(status=status)
        queryset = queryset.order_by("start_at", "id")
        return JsonResponse({"bookings": [serialize_booking(b) for b in queryset]})

    if request.method != "POST":
        return _error(405, "method_not_allowed", "仅支持 GET/POST")

    data = _json_body(request)
    if data is None:
        return _error(400, "invalid_json", "请求体必须是 JSON 对象")
    room, room_error = _room_or_error(data)
    if room_error is not None:
        return room_error
    start_at = _parse_dt(data.get("start_at"))
    end_at = _parse_dt(data.get("end_at"))
    if start_at is None or end_at is None:
        return _error(400, "invalid_datetime", "start_at/end_at 必须是带时区的 ISO 8601")
    try:
        booking = services.create_booking(
            user, room, start_at, end_at, _title(data), clock.now()
        )
    except services.RuleError as exc:
        return _error(exc.status, exc.code, exc.detail)
    return JsonResponse(serialize_booking(booking), status=201)


@csrf_exempt
def booking_cancel(request, booking_id):
    user = current_user(request)
    if user is None:
        return _error(401, "unauthorized", "缺少或无效的 X-User-Id")
    if request.method != "POST":
        return _error(405, "method_not_allowed", "仅支持 POST")
    try:
        booking, _promoted_ids = services.cancel_booking(user, booking_id)
    except services.RuleError as exc:
        return _error(exc.status, exc.code, exc.detail)
    return JsonResponse(serialize_booking(booking))


@csrf_exempt
def waitlist_collection(request):
    user = current_user(request)
    if user is None:
        return _error(401, "unauthorized", "缺少或无效的 X-User-Id")

    if request.method == "GET":
        queryset = WaitlistEntry.objects.all()
        room_id = request.GET.get("room_id")
        if room_id not in (None, ""):
            try:
                queryset = queryset.filter(room_id=int(room_id))
            except (TypeError, ValueError):
                return _error(400, "invalid_room_id", "room_id 必须是整数")
        status = request.GET.get("status")
        if status not in (None, ""):
            queryset = queryset.filter(status=status)
        queryset = queryset.order_by("created_at", "id")
        return JsonResponse(
            {"waitlist": [serialize_waitlist(entry) for entry in queryset]}
        )

    if request.method != "POST":
        return _error(405, "method_not_allowed", "仅支持 GET/POST")

    data = _json_body(request)
    if data is None:
        return _error(400, "invalid_json", "请求体必须是 JSON 对象")
    room, room_error = _room_or_error(data)
    if room_error is not None:
        return room_error
    start_at = _parse_dt(data.get("start_at"))
    end_at = _parse_dt(data.get("end_at"))
    if start_at is None or end_at is None:
        return _error(400, "invalid_datetime", "start_at/end_at 必须是带时区的 ISO 8601")
    try:
        entry = services.join_waitlist(
            user, room, start_at, end_at, _title(data), clock.now()
        )
    except services.RuleError as exc:
        return _error(exc.status, exc.code, exc.detail)
    return JsonResponse(serialize_waitlist(entry), status=201)


@csrf_exempt
def waitlist_cancel(request, waitlist_id):
    user = current_user(request)
    if user is None:
        return _error(401, "unauthorized", "缺少或无效的 X-User-Id")
    if request.method != "POST":
        return _error(405, "method_not_allowed", "仅支持 POST")
    try:
        entry = services.cancel_waitlist(user, waitlist_id)
    except services.RuleError as exc:
        return _error(exc.status, exc.code, exc.detail)
    return JsonResponse(serialize_waitlist(entry))


@csrf_exempt
def report_utilization(request):
    user = current_user(request)
    if user is None:
        return _error(401, "unauthorized", "缺少或无效的 X-User-Id")
    if request.method != "GET":
        return _error(405, "method_not_allowed", "仅支持 GET")
    if user.role != User.ROLE_ADMIN:
        return _error(403, "forbidden", "仅管理员可查看利用率报表")
    from_at = _parse_dt(request.GET.get("from"))
    to_at = _parse_dt(request.GET.get("to"))
    if from_at is None or to_at is None:
        return _error(400, "invalid_datetime", "from/to 必须是带时区的 ISO 8601")
    if from_at >= to_at:
        return _error(400, "invalid_range", "to 必须晚于 from")
    rows = services.utilization_report(from_at, to_at)
    return JsonResponse({"from": _iso(from_at), "to": _iso(to_at), "rooms": rows})
