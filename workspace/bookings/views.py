"""RoomKit v1 视图。

v1 的规则（变更前）：
- 预约最长 4 小时、最多提前 30 天；不校验任何时间冲突；
- 任何已登录用户可以取消任意预约；
- 利用率报表只按 start_at 落在窗口内的预约条数统计（含已取消）。
"""
import json
from datetime import datetime, timedelta, timezone as dt_timezone

from django.http import JsonResponse
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt

from . import clock
from .models import Booking, Room, User

TRUTHY_HEADER = "X-User-Id"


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
    raw = request.headers.get(TRUTHY_HEADER)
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


def _json_body(request):
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return data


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

    room_id = data.get("room_id")
    try:
        room = Room.objects.get(pk=int(room_id))
    except (Room.DoesNotExist, TypeError, ValueError):
        return _error(404, "room_not_found", "会议室不存在")
    if not room.active:
        return _error(400, "room_inactive", "会议室已停用")

    start_at = _parse_dt(data.get("start_at"))
    end_at = _parse_dt(data.get("end_at"))
    if start_at is None or end_at is None:
        return _error(400, "invalid_datetime", "start_at/end_at 必须是带时区的 ISO 8601")
    if start_at >= end_at:
        return _error(400, "invalid_interval", "end_at 必须晚于 start_at")

    now = clock.now()
    if start_at <= now:
        return _error(400, "start_in_past", "预约必须从未来开始")
    # v1 旧规则：单次最长 4 小时、最多提前 30 天。
    if end_at - start_at > timedelta(hours=4):
        return _error(400, "too_long", "v1：单次预约最长 4 小时")
    if start_at > now + timedelta(days=30):
        return _error(400, "too_far", "v1：最多提前 30 天预约")

    title = data.get("title") or ""
    if not isinstance(title, str):
        title = str(title)
    booking = Booking.objects.create(
        room=room,
        user=user,
        title=title[:120],
        start_at=start_at,
        end_at=end_at,
        status=Booking.STATUS_CONFIRMED,
        source=Booking.SOURCE_DIRECT,
        created_at=now,
    )
    return JsonResponse(serialize_booking(booking), status=201)


@csrf_exempt
def booking_cancel(request, booking_id):
    user = current_user(request)
    if user is None:
        return _error(401, "unauthorized", "缺少或无效的 X-User-Id")
    if request.method != "POST":
        return _error(405, "method_not_allowed", "仅支持 POST")

    try:
        booking = Booking.objects.get(pk=booking_id)
    except Booking.DoesNotExist:
        return _error(404, "booking_not_found", "预约不存在")

    if booking.status == Booking.STATUS_CANCELLED:
        return JsonResponse(serialize_booking(booking))

    # v1 旧规则：任何已登录用户可随时取消任意预约。
    booking.status = Booking.STATUS_CANCELLED
    booking.cancelled_at = clock.now()
    booking.cancelled_by = user
    booking.save(update_fields=["status", "cancelled_at", "cancelled_by"])
    return JsonResponse(serialize_booking(booking))


@csrf_exempt
def report_utilization(request):
    user = current_user(request)
    if user is None:
        return _error(401, "unauthorized", "缺少或无效的 X-User-Id")
    if request.method != "GET":
        return _error(405, "method_not_allowed", "仅支持 GET")

    from_at = _parse_dt(request.GET.get("from"))
    to_at = _parse_dt(request.GET.get("to"))
    if from_at is None or to_at is None:
        return _error(400, "invalid_datetime", "from/to 必须是带时区的 ISO 8601")
    if from_at >= to_at:
        return _error(400, "invalid_range", "to 必须晚于 from")

    # v1 旧口径：按 start_at 落在窗口内的预约条数统计，不区分状态。
    rows = []
    for room in Room.objects.all().order_by("id"):
        count = Booking.objects.filter(
            room=room, start_at__gte=from_at, start_at__lt=to_at
        ).count()
        rows.append(
            {"room_id": room.id, "room_name": room.name, "booking_count": count}
        )
    return JsonResponse({"from": _iso(from_at), "to": _iso(to_at), "rooms": rows})
