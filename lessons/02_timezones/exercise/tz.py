"""Lesson 02 — Timezones & UTC normalization."""
from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

LOCAL_FMT = "%Y-%m-%d %H:%M:%S"
UTC_FMT = "%Y-%m-%dT%H:%M:%SZ"


def to_utc(local_dt: datetime, tz: str) -> datetime:
    aware = local_dt.replace(tzinfo=ZoneInfo(tz))
    return aware.astimezone(UTC).replace(tzinfo=None)


def format_ts(local_dt: datetime, tz: str, as_utc: bool) -> str:
    if as_utc:
        return to_utc(local_dt, tz).strftime(UTC_FMT)
    return local_dt.strftime(LOCAL_FMT)


def parse_ts(value: str, tz: str) -> datetime:
    value = value.strip()
    if value.endswith("Z"):
        return datetime.strptime(value, UTC_FMT)
    return to_utc(datetime.strptime(value, LOCAL_FMT), tz)


def local_business_date(utc_dt: datetime, tz: str) -> date:
    return utc_dt.replace(tzinfo=UTC).astimezone(ZoneInfo(tz)).date()
