"""Lesson 02 — reference solution."""
from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

LOCAL_FMT = "%Y-%m-%d %H:%M:%S"     # store-local wall time, no zone info
UTC_FMT = "%Y-%m-%dT%H:%M:%SZ"      # ISO-8601 UTC, 'Z' = Zulu = UTC


def to_utc(local_dt: datetime, tz: str) -> datetime:
    """Naive local wall time in `tz` -> naive UTC."""
    aware = local_dt.replace(tzinfo=ZoneInfo(tz))      # LABEL: this wall time happened in tz
    return aware.astimezone(UTC).replace(tzinfo=None)  # CONVERT to UTC, then drop the label


def format_ts(local_dt: datetime, tz: str, as_utc: bool) -> str:
    """Write a timestamp the way a source system would: local wall time or UTC with a Z."""
    if as_utc:
        return to_utc(local_dt, tz).strftime(UTC_FMT)
    return local_dt.strftime(LOCAL_FMT)


def parse_ts(value: str, tz: str) -> datetime:
    """Accept either format and always return naive UTC."""
    value = value.strip()
    if value.endswith("Z"):
        return datetime.strptime(value, UTC_FMT)
    return to_utc(datetime.strptime(value, LOCAL_FMT), tz)


def local_business_date(utc_dt: datetime, tz: str) -> date:
    """Naive UTC -> the calendar date at the store."""
    return utc_dt.replace(tzinfo=UTC).astimezone(ZoneInfo(tz)).date()