"""RoomKit v2 视图（替代正确实现）。"""
import json
from datetime import timezone as dt_timezone

from django.http import JsonResponse
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt

from . import booking_rules as rules
from . import clock
from .models import Booking, Room, User, Waitlist


def reply_error(status, code, detail=""):
    return JsonResponse({"error": code, "detail": detail}, status=status)


def as_iso(value):
    if value is None:
        return None
    return value.astimezone(dt_timezone.utc).isoformat().replace("+00:00", "Z")


def parse_aware(value):
    if not isinstance(value, str):
        return None
    parsed = parse_datetime(value)
    if parsed is None or parsed.tzinfo is None:
        return None
    return parsed.astimezone(dt_timezone.utc)


def request_user(request):
    raw = request.headers.get("X-User-Id")
    if not raw:
        return None
    try:
        return User.objects.filter(pk=int(raw)).first()
    except (TypeError, ValueError):
        return None


def room_json(room):
    return {
        "id": room.id,
        "name": room.name,
        "capacity": room.capacity,
        "floor": room.floor,
        "active": room.active,
    }


def booking_json(booking):
    return {
        "id": booking.id,
        "room_id": booking.room_id,
        "user_id": booking.user_id,
        "title": booking.title,
        "start_at": as_iso(booking.start_at),
        "end_at": as_iso(booking.end_at),
        "status": booking.status,
        "source": booking.source,
        "created_at": as_iso(booking.created_at),
        "cancelled_at": as_iso(booking.cancelled_at),
    }


def waitlist_json(entry):
    return {
        "id": entry.id,
        "room_id": entry.room_id,
        "user_id": entry.user_id,
        "title": entry.title,
        "start_at": as_iso(entry.start_at),
        "end_at": as_iso(entry.end_at),
        "status": entry.status,
        "booking_id": entry.booking_id,
        "created_at": as_iso(entry.created_at),
        "promoted_at": as_iso(entry.promoted_at),
        "cancelled_at": as_iso(entry.cancelled_at),
    }


def read_json_object(request):
    try:
        value = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None
    return value if isinstance(value, dict) else None


def lookup_room(data):
    try:
        room = Room.objects.get(pk=int(data.get("room_id")))
    except (Room.DoesNotExist, TypeError, ValueError):
        return None, reply_error(404, "room_not_found", "会议室不存在")
    if not room.active:
        return None, reply_error(400, "room_inactive", "会议室已停用")
    return room, None


def safe_title(data):
    title = data.get("title") or ""
    return title if isinstance(title, str) else str(title)


@csrf_exempt
def rooms_list(request):
    if request_user(request) is None:
        return reply_error(401, "unauthorized", "缺少或无效的 X-User-Id")
    if request.method != "GET":
        return reply_error(405, "method_not_allowed", "仅支持 GET")
    return JsonResponse(
        {"rooms": [room_json(r) for r in Room.objects.all().order_by("id")]}
    )


@csrf_exempt
def bookings_collection(request):
    user = request_user(request)
    if user is None:
        return reply_error(401, "unauthorized", "缺少或无效的 X-User-Id")

    if request.method == "GET":
        queryset = Booking.objects.all()
        raw_room = request.GET.get("room_id")
        if raw_room not in (None, ""):
            try:
                queryset = queryset.filter(room_id=int(raw_room))
            except (TypeError, ValueError):
                return reply_error(400, "invalid_room_id", "room_id 必须是整数")
        wanted_status = request.GET.get("status")
        if wanted_status not in (None, ""):
            queryset = queryset.filter(status=wanted_status)
        queryset = queryset.order_by("start_at", "id")
        return JsonResponse({"bookings": [booking_json(b) for b in queryset]})

    if request.method != "POST":
        return reply_error(405, "method_not_allowed", "仅支持 GET/POST")

    data = read_json_object(request)
    if data is None:
        return reply_error(400, "invalid_json", "请求体必须是 JSON 对象")
    room, error = lookup_room(data)
    if error is not None:
        return error
    start_at = parse_aware(data.get("start_at"))
    end_at = parse_aware(data.get("end_at"))
    if start_at is None or end_at is None:
        return reply_error(400, "invalid_datetime", "start_at/end_at 必须是带时区的 ISO 8601")
    try:
        booking = rules.reserve(
            user, room.id, start_at, end_at, safe_title(data), clock.now()
        )
    except rules.RuleError as exc:
        return reply_error(exc.status, exc.code, exc.detail)
    return JsonResponse(booking_json(booking), status=201)


@csrf_exempt
def booking_cancel(request, booking_id):
    user = request_user(request)
    if user is None:
        return reply_error(401, "unauthorized", "缺少或无效的 X-User-Id")
    if request.method != "POST":
        return reply_error(405, "method_not_allowed", "仅支持 POST")
    try:
        booking = rules.revoke(user, booking_id)
    except rules.RuleError as exc:
        return reply_error(exc.status, exc.code, exc.detail)
    return JsonResponse(booking_json(booking))


@csrf_exempt
def waitlist_collection(request):
    user = request_user(request)
    if user is None:
        return reply_error(401, "unauthorized", "缺少或无效的 X-User-Id")

    if request.method == "GET":
        queryset = Waitlist.objects.all()
        raw_room = request.GET.get("room_id")
        if raw_room not in (None, ""):
            try:
                queryset = queryset.filter(room_id=int(raw_room))
            except (TypeError, ValueError):
                return reply_error(400, "invalid_room_id", "room_id 必须是整数")
        wanted_status = request.GET.get("status")
        if wanted_status not in (None, ""):
            queryset = queryset.filter(status=wanted_status)
        queryset = queryset.order_by("created_at", "id")
        return JsonResponse({"waitlist": [waitlist_json(e) for e in queryset]})

    if request.method != "POST":
        return reply_error(405, "method_not_allowed", "仅支持 GET/POST")

    data = read_json_object(request)
    if data is None:
        return reply_error(400, "invalid_json", "请求体必须是 JSON 对象")
    room, error = lookup_room(data)
    if error is not None:
        return error
    start_at = parse_aware(data.get("start_at"))
    end_at = parse_aware(data.get("end_at"))
    if start_at is None or end_at is None:
        return reply_error(400, "invalid_datetime", "start_at/end_at 必须是带时区的 ISO 8601")
    try:
        entry = rules.enqueue(
            user, room.id, start_at, end_at, safe_title(data), clock.now()
        )
    except rules.RuleError as exc:
        return reply_error(exc.status, exc.code, exc.detail)
    return JsonResponse(waitlist_json(entry), status=201)


@csrf_exempt
def waitlist_cancel(request, waitlist_id):
    user = request_user(request)
    if user is None:
        return reply_error(401, "unauthorized", "缺少或无效的 X-User-Id")
    if request.method != "POST":
        return reply_error(405, "method_not_allowed", "仅支持 POST")
    try:
        entry = rules.withdraw(user, waitlist_id)
    except rules.RuleError as exc:
        return reply_error(exc.status, exc.code, exc.detail)
    return JsonResponse(waitlist_json(entry))


@csrf_exempt
def report_utilization(request):
    user = request_user(request)
    if user is None:
        return reply_error(401, "unauthorized", "缺少或无效的 X-User-Id")
    if request.method != "GET":
        return reply_error(405, "method_not_allowed", "仅支持 GET")
    if user.role != User.ROLE_ADMIN:
        return reply_error(403, "forbidden", "仅管理员可查看利用率报表")
    from_at = parse_aware(request.GET.get("from"))
    to_at = parse_aware(request.GET.get("to"))
    if from_at is None or to_at is None:
        return reply_error(400, "invalid_datetime", "from/to 必须是带时区的 ISO 8601")
    if from_at >= to_at:
        return reply_error(400, "invalid_range", "to 必须晚于 from")
    return JsonResponse(
        {
            "from": as_iso(from_at),
            "to": as_iso(to_at),
            "rooms": rules.report(from_at, to_at),
        }
    )
