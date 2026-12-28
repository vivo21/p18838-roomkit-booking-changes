"""RoomKit v1 数据模型：用户、会议室、预约。"""
from django.db import models
from django.utils import timezone


class User(models.Model):
    ROLE_MEMBER = "member"
    ROLE_ADMIN = "admin"
    ROLE_CHOICES = [
        (ROLE_MEMBER, "会员"),
        (ROLE_ADMIN, "管理员"),
    ]

    name = models.CharField(max_length=80, unique=True)
    role = models.CharField(max_length=16, choices=ROLE_CHOICES, default=ROLE_MEMBER)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class Room(models.Model):
    name = models.CharField(max_length=80, unique=True)
    capacity = models.PositiveIntegerField(default=4)
    floor = models.CharField(max_length=16, blank=True, default="")
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class Booking(models.Model):
    STATUS_CONFIRMED = "confirmed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_CONFIRMED, "已确认"),
        (STATUS_CANCELLED, "已取消"),
    ]
    SOURCE_DIRECT = "direct"
    SOURCE_WAITLIST = "waitlist"
    SOURCE_CHOICES = [
        (SOURCE_DIRECT, "直接预约"),
        (SOURCE_WAITLIST, "候补转正"),
    ]

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="bookings")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="bookings")
    title = models.CharField(max_length=120, blank=True, default="")
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default=STATUS_CONFIRMED, db_index=True
    )
    source = models.CharField(
        max_length=16, choices=SOURCE_CHOICES, default=SOURCE_DIRECT
    )
    created_at = models.DateTimeField(default=timezone.now)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cancelled_bookings",
    )

    class Meta:
        ordering = ["start_at", "id"]
        indexes = [
            models.Index(fields=["room", "start_at"], name="booking_room_start_idx"),
            models.Index(fields=["status"], name="booking_status_idx"),
        ]

    def __str__(self):
        return f"{self.room_id}:{self.start_at}-{self.end_at}:{self.status}"
