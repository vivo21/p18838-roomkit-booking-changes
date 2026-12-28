"""统一时钟入口。

所有业务规则里的“当前时间”必须通过 ``bookings.clock.now()`` 获取。
测试与判分可以通过环境变量 ``BOOKROOM_NOW``（带时区的 ISO 8601 字符串）
固定时钟，因此不要在业务代码里直接调用 ``timezone.now()`` 或 ``datetime.now()``。
"""
import os
from datetime import datetime, timezone as dt_timezone

from django.utils import timezone


def now() -> datetime:
    override = os.environ.get("BOOKROOM_NOW")
    if override:
        parsed = datetime.fromisoformat(override.strip().replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("BOOKROOM_NOW 必须带时区信息")
        return parsed.astimezone(dt_timezone.utc)
    return timezone.now()
