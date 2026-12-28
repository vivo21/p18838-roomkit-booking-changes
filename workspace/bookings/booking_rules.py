"""RoomKit v2 业务规则（替代正确实现）。

与参考解的差异：
- 并发控制：对 bookings_room 行做 SELECT ... FOR UPDATE（而不是 advisory lock）；
- 数据库兜底：Booking 上生成列 period tstzrange + 排他约束（见 migrations/0002）；
- 报表：用 PostgreSQL 聚合函数（Greatest/Least/Sum）在库内计算交集秒数；
- 结构与函数命名不同，但对外行为与 TASK.md 完全一致。
"""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, DurationField, ExpressionWrapper, F, Sum
from django.db.models.functions import Greatest, Least

from . import clock
from .models import Booking, Room, User, Waitlist

MEMBER_MAX_LENGTH = timedelta(hours=2)
MEMBER_MAX_ADVANCE = timedelta(days=14)
MEMBER_MIN_LEAD = timedelta(minutes=15)
OWNER_CANCEL_DEADLINE = timedelta(minutes=60)
WAITLIST_EXPIRE_BEFORE = timedelta(minutes=30)


class RuleError(Exception):
    def __init__(self, status, code, detail=""):
        super().__init__(detail or code)
        self.status = status
        self.code = code
        self.detail = detail


class Conflict(RuleError):
    def __init__(self, detail="conflict"):
        super().__init__(409, "conflict", detail)


def validate_window(user, start_at, end_at, now):
    if start_at >= end_at:
        raise RuleError(400, "invalid_interval", "end_at 必须晚于 start_at")
    if start_at <= now:
        raise RuleError(400, "start_in_past", "预约必须从未来开始")
    if user.role == User.ROLE_ADMIN:
        return
    if end_at - start_at > MEMBER_MAX_LENGTH:
        raise RuleError(400, "too_long", "会员单次预约最长 2 小时")
    if start_at > now + MEMBER_MAX_ADVANCE:
        raise RuleError(400, "too_far", "会员最多提前 14 天预约")
    if start_at < now + MEMBER_MIN_LEAD:
        raise RuleError(400, "too_soon", "会员至少提前 15 分钟预约")


def overlapping(room_id, start_at, end_at):
    return Booking.objects.filter(
        room_id=room_id,
        status=Booking.STATUS_CONFIRMED,
        start_at__lt=end_at,
        end_at__gt=start_at,
    ).exists()


def reserve(user, room_id, start_at, end_at, title, now):
    validate_window(user, start_at, end_at, now)
    with transaction.atomic():
        # 行锁串行化同一会议室的写操作
        room = Room.objects.select_for_update().get(pk=room_id)
        if overlapping(room.id, start_at, end_at):
            raise Conflict("该时段已被占用")
        try:
            return Booking.objects.create(
                room=room,
                user=user,
                title=(title or "")[:120],
                start_at=start_at,
                end_at=end_at,
                status=Booking.STATUS_CONFIRMED,
                source=Booking.SOURCE_DIRECT,
                created_at=now,
            )
        except IntegrityError as exc:
            raise Conflict("该时段已被占用") from exc


def enqueue(user, room_id, start_at, end_at, title, now):
    validate_window(user, start_at, end_at, now)
    with transaction.atomic():
        room = Room.objects.select_for_update().get(pk=room_id)
        duplicated = Waitlist.objects.filter(
            room_id=room.id,
            user=user,
            status=Waitlist.STATUS_ACTIVE,
            start_at__lt=end_at,
            end_at__gt=start_at,
        ).exists()
        if duplicated:
            raise Conflict("同一用户已有重叠的候补")
        return Waitlist.objects.create(
            room=room,
            user=user,
            title=(title or "")[:120],
            start_at=start_at,
            end_at=end_at,
            status=Waitlist.STATUS_ACTIVE,
            created_at=now,
        )


def _advance_queue(room_id, now):
    """调用方已持有 room 行锁与事务。"""
    queue = list(
        Waitlist.objects.select_for_update()
        .filter(room_id=room_id, status=Waitlist.STATUS_ACTIVE)
        .order_by("created_at", "id")
    )
    for entry in queue:
        if entry.start_at - now <= WAITLIST_EXPIRE_BEFORE:
            entry.status = Waitlist.STATUS_EXPIRED
            entry.save(update_fields=["status"])
            continue
        if overlapping(room_id, entry.start_at, entry.end_at):
            continue
        created = Booking.objects.create(
            room_id=room_id,
            user_id=entry.user_id,
            title=entry.title,
            start_at=entry.start_at,
            end_at=entry.end_at,
            status=Booking.STATUS_CONFIRMED,
            source=Booking.SOURCE_WAITLIST,
            created_at=now,
        )
        entry.status = Waitlist.STATUS_PROMOTED
        entry.booking = created
        entry.promoted_at = now
        entry.save(update_fields=["status", "booking", "promoted_at"])


def revoke(actor, booking_id):
    now = clock.now()
    snapshot = (
        Booking.objects.filter(pk=booking_id)
        .values("room_id")
        .first()
    )
    if snapshot is None:
        raise RuleError(404, "booking_not_found", "预约不存在")
    with transaction.atomic():
        Room.objects.select_for_update().get(pk=snapshot["room_id"])
        booking = Booking.objects.select_for_update().get(pk=booking_id)
        if booking.status == Booking.STATUS_CANCELLED:
            return booking
        if actor.role != User.ROLE_ADMIN:
            if booking.user_id != actor.id:
                raise RuleError(403, "forbidden", "只有所有者或管理员可以取消")
            if now > booking.start_at - OWNER_CANCEL_DEADLINE:
                raise RuleError(403, "forbidden", "距开始不足 60 分钟，不能自助取消")
        booking.status = Booking.STATUS_CANCELLED
        booking.cancelled_at = now
        booking.cancelled_by = actor
        booking.save(update_fields=["status", "cancelled_at", "cancelled_by"])
        _advance_queue(booking.room_id, now)
    return booking


def withdraw(actor, waitlist_id):
    now = clock.now()
    snapshot = (
        Waitlist.objects.filter(pk=waitlist_id)
        .values("room_id")
        .first()
    )
    if snapshot is None:
        raise RuleError(404, "waitlist_not_found", "候补不存在")
    with transaction.atomic():
        Room.objects.select_for_update().get(pk=snapshot["room_id"])
        entry = Waitlist.objects.select_for_update().get(pk=waitlist_id)
        if actor.role != User.ROLE_ADMIN and entry.user_id != actor.id:
            raise RuleError(403, "forbidden", "只有所有者或管理员可以取消候补")
        if entry.status != Waitlist.STATUS_ACTIVE:
            raise RuleError(409, "not_active", "只有等待中的候补可以取消")
        entry.status = Waitlist.STATUS_CANCELLED
        entry.cancelled_at = now
        entry.save(update_fields=["status", "cancelled_at"])
    return entry


def sweep(now=None):
    now = now or clock.now()
    cutoff = now + WAITLIST_EXPIRE_BEFORE
    room_ids = (
        Waitlist.objects.filter(status=Waitlist.STATUS_ACTIVE, start_at__lte=cutoff)
        .values_list("room_id", flat=True)
        .distinct()
        .order_by("room_id")
    )
    total = 0
    for room_id in list(room_ids):
        with transaction.atomic():
            Room.objects.select_for_update().get(pk=room_id)
            entries = list(
                Waitlist.objects.select_for_update().filter(
                    room_id=room_id,
                    status=Waitlist.STATUS_ACTIVE,
                    start_at__lte=cutoff,
                )
            )
            for entry in entries:
                entry.status = Waitlist.STATUS_EXPIRED
                entry.save(update_fields=["status"])
                total += 1
    return total


def report(from_at, to_at):
    window_seconds = int((to_at - from_at).total_seconds())
    confirmed = Booking.objects.filter(
        status=Booking.STATUS_CONFIRMED,
        start_at__lt=to_at,
        end_at__gt=from_at,
    )
    # 在数据库内计算每条预约与窗口的交集时长，再按房间聚合。
    aggregated = (
        confirmed.annotate(
            clip_start=Greatest("start_at", from_at),
            clip_end=Least("end_at", to_at),
        )
        .annotate(
            overlap=ExpressionWrapper(
                F("clip_end") - F("clip_start"), output_field=DurationField()
            )
        )
        .values("room_id")
        .annotate(total=Sum("overlap"), entries=Count("id"))
    )
    by_room = {
        row["room_id"]: (row["total"], row["entries"]) for row in aggregated
    }
    rows = []
    for room in Room.objects.filter(active=True).order_by("id"):
        total, entries = by_room.get(room.id, (None, 0))
        booked_seconds = int(total.total_seconds()) if total is not None else 0
        rows.append(
            {
                "room_id": room.id,
                "room_name": room.name,
                "window_seconds": window_seconds,
                "booked_seconds": booked_seconds,
                "booking_count": entries,
                "utilization": (
                    booked_seconds / window_seconds if window_seconds else 0.0
                ),
            }
        )
    return rows
