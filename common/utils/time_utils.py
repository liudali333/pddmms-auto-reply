# -*- coding: utf-8 -*-
"""
北京时间工具模块（common.utils.time_utils）
==========================================
本文件提供全链路统一的北京时间（Asia/Shanghai, UTC+8）处理能力。

Windows 兼容：如果 zoneinfo 找不到 Asia/Shanghai，使用固定的 UTC+8 时区。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

try:
    from zoneinfo import ZoneInfo
    BEIJING_TZ = ZoneInfo("Asia/Shanghai")
except Exception:
    # Windows 缺少时区数据，使用固定 UTC+8
    BEIJING_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")

UTC_TZ = timezone.utc
DEFAULT_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def now_beijing() -> datetime:
    """获取当前北京时间（带时区信息）。"""
    return datetime.now(BEIJING_TZ)


def now_beijing_naive() -> datetime:
    """获取当前北京时间（去掉时区信息）。"""
    return now_beijing().replace(tzinfo=None)


def utc_to_beijing(dt: datetime) -> datetime:
    """将 UTC 时间转换为北京时间（北京时间 = UTC + 8 小时）。"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC_TZ)
    return dt.astimezone(BEIJING_TZ)


def beijing_to_utc(dt: datetime) -> datetime:
    """将北京时间转换为 UTC 时间。"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BEIJING_TZ)
    return dt.astimezone(UTC_TZ)


def format_beijing(dt: datetime, fmt: str = DEFAULT_TIME_FORMAT) -> str:
    """将 datetime 格式化为北京时间字符串。"""
    if dt.tzinfo is not None:
        dt = dt.astimezone(BEIJING_TZ)
    return dt.strftime(fmt)


def parse_beijing(value: str, fmt: str = DEFAULT_TIME_FORMAT) -> datetime:
    """将北京时间字符串解析为带北京时区的 datetime。"""
    return datetime.strptime(value, fmt).replace(tzinfo=BEIJING_TZ)


def safe_isoformat(value: Optional[datetime]) -> Optional[str]:
    """安全地将 datetime 序列化为 ISO 8601 字符串。"""
    return value.isoformat() if value else None
