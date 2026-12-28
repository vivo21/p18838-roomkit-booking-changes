"""RoomKit v2 业务规则（参考解）。

并发策略：同一会议室的写操作（创建预约、加入候补、取消、候补转正、过期扫描）
先获取以 room_id 为键的事务级 advisory lock，再在事务内完成检查与写入。
数据库层的排他约束是最终兜底（见 migrations/0002）。
"""
from datetime import timedelta

from django.db import IntegrityError, connection, transaction

from . import clock
from .models import Booking, Room, User, WaitlistEntry

MAX_MEMBER_DURATION = timedelta(hours=2)
MAX_ADVANCE = timedelta(days=14)
MIN_LEAD = timedelta(minutes=15)
CANCEL_CUTOFF = timedelta(minutes=60)
WAITLIST_EXPIRY_CUTOFF = timedelta(minutes=30)

_ADVISORY_LOCK_BASE = 740000


class RuleError(Exception):
    def __init__(self, status, code, detail=""):
        super().__init__(detail or code)
        self.status = status
        self.code = code
        self.detail = detail


class Conflict(RuleError):
    def __init__(self, detail="conflict"):
        super().__init__(409, "conflict", detail)


def lock_room(room_id):
    """事务级排它锁：同一会议室串行化，事务结束后自动释放。"""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(%s)", [_ADVISORY_LOCK_BASE + int(room_id)]
        )


def check_time_rules(user, start_at, end_at, now):
    if start_at >= end_at:
        raise RuleError(400, "invalid_interval", "end_at 必须晚于 start_at")
    if start_at <= now:
        raise RuleError(400, "start_in_past", "预约必须从未来开始")
    if user.role == User.ROLE_ADMIN:
        return
    if end_at - start_at > MAX_MEMBER_DURATION:
        raise RuleError(400, "too_long", "会员单次预约最长 2 小时")
    if start_at > now + MAX_ADVANCE:
        raise RuleError(400, "too_far", "会员最多提前 14 天预约")
    if start_at < now + MIN_LEAD:
        raise RuleError(400, "too_soon", "会员至少提前 15 分钟预约")


def has_conflict(room_id, start_at, end_at, exclude_booking_id=None):
    queryset = Booking.objects.filter(
        room_id=room_id,
        status=Booking.STATUS_CONFIRMED,
        start_at__lt=end_at,
        end_at__gt=start_at,
    )
    if exclude_booking_id is not None:
        queryset = queryset.exclude(pk=exclude_booking_id)
    return queryset.exists()


def create_booking(user, room, start_at, end_at, title, now):
    check_time_rules(user, start_at, end_at, now)
    with transaction.atomic():
        lock_room(room.id)
        if has_conflict(room.id, start_at, end_at):
            raise Conflict("该时段已被占用")
        try:
            with transaction.atomic():
                booking = Booking.objects.create(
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
    return booking


def join_waitlist(user, room, start_at, end_at, title, now):
    check_time_rules(user, start_at, end_at, now)
    with transaction.atomic():
        lock_room(room.id)
        duplicate = WaitlistEntry.objects.filter(
            room_id=room.id,
            user=user,
            status=WaitlistEntry.STATUS_ACTIVE,
            start_at__lt=end_at,
            end_at__gt=start_at,
        ).exists()
        if duplicate:
            raise Conflict("同一用户已有重叠的候补")
        entry = WaitlistEntry.objects.create(
            room=room,
            user=user,
            title=(title or "")[:120],
            start_at=start_at,
            end_at=end_at,
            status=WaitlistEntry.STATUS_ACTIVE,
            created_at=now,
        )
    return entry


def promote_waitlist_locked(room_id, now):
    """调用方必须已持有该会议室的事务级锁与事务。按 created_at, id 升序转正。"""
    promoted_ids = []
    entries = list(
        WaitlistEntry.objects.select_for_update()
        .filter(room_id=room_id, status=WaitlistEntry.STATUS_ACTIVE)
        .order_by("created_at", "id")
    )
    for entry in entries:
        if entry.start_at - now <= WAITLIST_EXPIRY_CUTOFF:
            entry.status = WaitlistEntry.STATUS_EXPIRED
            entry.save(update_fields=["status"])
            continue
        if has_conflict(room_id, entry.start_at, entry.end_at):
            continue
        booking = Booking.objects.create(
            room_id=room_id,
            user_id=entry.user_id,
            title=entry.title,
            start_at=entry.start_at,
            end_at=entry.end_at,
            status=Booking.STATUS_CONFIRMED,
            source=Booking.SOURCE_WAITLIST,
            created_at=now,
        )
        entry.status = WaitlistEntry.STATUS_PROMOTED
        entry.booking = booking
        entry.promoted_at = now
        entry.save(update_fields=["status", "booking", "promoted_at"])
        promoted_ids.append(entry.id)
    return promoted_ids


def cancel_booking(actor, booking_id):
    now = clock.now()
    existing = Booking.objects.filter(pk=booking_id).only("room_id").first()
    if existing is None:
        raise RuleError(404, "booking_not_found", "预约不存在")
    room_id = existing.room_id
    promoted_ids = []
    with transaction.atomic():
        lock_room(room_id)
        booking = Booking.objects.select_for_update().get(pk=booking_id)
        if booking.status == Booking.STATUS_CANCELLED:
            return booking, promoted_ids
        is_admin = actor.role == User.ROLE_ADMIN
        is_owner = booking.user_id == actor.id
        if not is_admin:
            if not is_owner:
                raise RuleError(403, "forbidden", "只有所有者或管理员可以取消")
            if now > booking.start_at - CANCEL_CUTOFF:
                raise RuleError(403, "forbidden", "距开始不足 60 分钟，不能自助取消")
        booking.status = Booking.STATUS_CANCELLED
        booking.cancelled_at = now
        booking.cancelled_by = actor
        booking.save(update_fields=["status", "cancelled_at", "cancelled_by"])
        promoted_ids = promote_waitlist_locked(room_id, now)
    return booking, promoted_ids


def cancel_waitlist(actor, entry_id):
    now = clock.now()
    existing = WaitlistEntry.objects.filter(pk=entry_id).only("room_id").first()
    if existing is None:
        raise RuleError(404, "waitlist_not_found", "候补不存在")
    room_id = existing.room_id
    with transaction.atomic():
        lock_room(room_id)
        entry = WaitlistEntry.objects.select_for_update().get(pk=entry_id)
        if actor.role != User.ROLE_ADMIN and entry.user_id != actor.id:
            raise RuleError(403, "forbidden", "只有所有者或管理员可以取消候补")
        if entry.status != WaitlistEntry.STATUS_ACTIVE:
            raise RuleError(409, "not_active", "只有等待中的候补可以取消")
        entry.status = WaitlistEntry.STATUS_CANCELLED
        entry.cancelled_at = now
        entry.save(update_fields=["status", "cancelled_at"])
    return entry


def expire_waitlist(now=None):
    now = now or clock.now()
    threshold = now + WAITLIST_EXPIRY_CUTOFF
    room_ids = list(
        WaitlistEntry.objects.filter(status=WaitlistEntry.STATUS_ACTIVE, start_at__lte=threshold)
        .values_list("room_id", flat=True)
        .distinct()
        .order_by("room_id")
    )
    expired = 0
    for room_id in room_ids:
        with transaction.atomic():
            lock_room(room_id)
            entries = list(
                WaitlistEntry.objects.select_for_update().filter(
                    room_id=room_id,
                    status=WaitlistEntry.STATUS_ACTIVE,
                    start_at__lte=threshold,
                )
            )
            for entry in entries:
                entry.status = WaitlistEntry.STATUS_EXPIRED
                entry.save(update_fields=["status"])
                expired += 1
    return expired


def utilization_report(from_at, to_at):
    window_seconds = int((to_at - from_at).total_seconds())
    rows = []
    for room in Room.objects.filter(active=True).order_by("id"):
        booked_seconds = 0
        booking_count = 0
        bookings = Booking.objects.filter(
            room=room,
            status=Booking.STATUS_CONFIRMED,
            start_at__lt=to_at,
            end_at__gt=from_at,
        )
        for booking in bookings:
            overlap_start = max(booking.start_at, from_at)
            overlap_end = min(booking.end_at, to_at)
            if overlap_end > overlap_start:
                booked_seconds += int((overlap_end - overlap_start).total_seconds())
                booking_count += 1
        rows.append(
            {
                "room_id": room.id,
                "room_name": room.name,
                "window_seconds": window_seconds,
                "booked_seconds": booked_seconds,
                "booking_count": booking_count,
                "utilization": (
                    booked_seconds / window_seconds if window_seconds else 0.0
                ),
            }
        )
    return rows
