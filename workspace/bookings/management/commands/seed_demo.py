"""写入一组虚构的演示数据（可重复执行）。"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from bookings import clock
from bookings.models import Booking, Room, User

USERS = [
    ("林晓", User.ROLE_MEMBER),
    ("陈一", User.ROLE_MEMBER),
    ("周然", User.ROLE_MEMBER),
    ("苏禾", User.ROLE_ADMIN),
]
ROOMS = [
    ("松林厅", 8, "3F", True),
    ("竹影厅", 6, "3F", True),
    ("听泉厅", 4, "2F", True),
    ("旧档案室", 2, "1F", False),
]


class Command(BaseCommand):
    help = "写入虚构的演示用户、会议室与预约（幂等）"

    def handle(self, *args, **options):
        users = {}
        for name, role in USERS:
            user, _ = User.objects.get_or_create(name=name, defaults={"role": role})
            users[name] = user
        rooms = {}
        for name, capacity, floor, active in ROOMS:
            room, _ = Room.objects.get_or_create(
                name=name,
                defaults={"capacity": capacity, "floor": floor, "active": active},
            )
            rooms[name] = room

        now = clock.now()
        day = (now + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        demo_bookings = [
            ("演示-晨会", "松林厅", "林晓", day + timedelta(hours=9), 60),
            ("演示-评审", "松林厅", "陈一", day + timedelta(hours=14), 60),
            ("演示-访谈", "竹影厅", "周然", day + timedelta(hours=10), 90),
            ("演示-已取消", "听泉厅", "林晓", day + timedelta(hours=16), 30),
        ]
        created = 0
        for title, room_name, user_name, start, minutes in demo_bookings:
            booking, was_created = Booking.objects.get_or_create(
                title=title,
                defaults={
                    "room": rooms[room_name],
                    "user": users[user_name],
                    "start_at": start,
                    "end_at": start + timedelta(minutes=minutes),
                    "status": (
                        Booking.STATUS_CANCELLED
                        if title == "演示-已取消"
                        else Booking.STATUS_CONFIRMED
                    ),
                    "source": Booking.SOURCE_DIRECT,
                    "created_at": now,
                },
            )
            if was_created:
                created += 1
        self.stdout.write(
            f"seed_demo: users={len(USERS)} rooms={len(ROOMS)} new_bookings={created}"
        )
        # 避免 timezone 导入被 lint 视为未使用；也保证 USE_TZ 下时间对象是 aware。
        assert timezone.is_aware(now)
