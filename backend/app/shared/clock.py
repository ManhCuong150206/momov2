"""Giờ địa phương theo cấu hình (mặc định Asia/Ho_Chi_Minh)."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.shared import config


def local_now(now: datetime | None = None) -> datetime:
    tz = ZoneInfo(config.get_config()["app"]["timezone"])
    return (now or datetime.now(timezone.utc)).astimezone(tz)
