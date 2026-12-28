"""把距开始不足 30 分钟的 active 候补标记为 expired（T3-7）。"""
from django.core.management.base import BaseCommand

from bookings import services


class Command(BaseCommand):
    help = "将开始前 30 分钟内的等待中候补标记为过期"

    def handle(self, *args, **options):
        expired = services.expire_waitlist()
        self.stdout.write(f"expired {expired} waitlist entries")
