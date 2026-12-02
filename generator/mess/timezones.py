"""Timestamp mess: some source rows are written in store-local wall time, others in UTC ISO-8601 'Z' format.

Staging has to detect the format and normalize both to UTC, then derive the local business date.
"""
from __future__ import annotations

import random
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

LOCAL_FMT = "%Y-%m-%d %H:%M:%S"
UTC_FMT = "%Y-%m-%dT%H:%M:%SZ"


def to_utc(local_dt: datetime, tz: str) -> datetime:
    """Interpret a naive local datetime in `tz` and return a naive UTC datetime."""
    aware = local_dt.replace(tzinfo=ZoneInfo(tz))
    return aware.astimezone(UTC).replace(tzinfo=None)


def format_ts(local_dt: datetime, tz: str, utc_rate: float = 0.0, rng: random.Random | None = None) -> str:
    """Render a timestamp the way a messy source system would."""
    if rng is not None and utc_rate > 0 and rng.random() < utc_rate:
        return to_utc(local_dt, tz).strftime(UTC_FMT)
    return local_dt.strftime(LOCAL_FMT)


def parse_ts(value: str, tz: str) -> datetime:
    """Inverse of format_ts: returns naive UTC. Used by the CDC simulator and tests."""
    if value.endswith("Z"):
        return datetime.strptime(value, UTC_FMT)
    return to_utc(datetime.strptime(value, LOCAL_FMT), tz)