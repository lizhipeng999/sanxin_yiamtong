from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

CN_TZ = ZoneInfo("Asia/Shanghai")


def to_cn_naive(dt: datetime) -> datetime:
    """
    将任意 datetime 统一为“北京时间的无时区时间”用于落库。
    - 若 dt 为 aware（带 tzinfo）：转为北京时间后去 tzinfo
    - 若 dt 为 naive：视为已是北京时间，原样返回
    """
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(CN_TZ).replace(tzinfo=None)


def now_cn_naive() -> datetime:
    """当前北京时间（无 tzinfo），用于 created_at 等默认值。"""
    return datetime.now(CN_TZ).replace(tzinfo=None)


def beijing_day_start_naive(day: str) -> datetime:
    """YYYY-MM-DD 北京日历日 00:00:00（naive，按北京时间理解，与 now_cn_naive 落库一致）。"""
    return datetime.strptime(day[:10], "%Y-%m-%d")


def beijing_day_end_exclusive_naive(day: str) -> datetime:
    """北京日历日次日 00:00:00（naive），用于日期上界 [< end)。"""
    return beijing_day_start_naive(day) + timedelta(days=1)


def isoformat_cn_naive(dt: datetime | None) -> str | None:
    """将 naive datetime 视为「北京时间墙钟」格式化为带 +08:00 的 ISO8601；若已带 tzinfo 则先转为北京时间。"""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        local = dt.astimezone(CN_TZ)
    else:
        local = dt.replace(tzinfo=CN_TZ)
    return local.isoformat(timespec="seconds")

