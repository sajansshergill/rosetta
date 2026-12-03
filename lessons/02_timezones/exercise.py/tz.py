"""Lesson 02 — Timezones & UTC normalization.

Fill in the four TODOs, then run:  python -m lessons.run check 02
All datetimes passed around here are NAIVE (no tzinfo). "UTC" means naive-but-UTC.
"""
from __future__ import annotations

from datetime import UTC, date, datetime  # noqa: F401
from zoneinfo import ZoneInfo  # noqa: F401

LOCAL_FMT = "%Y-%m-%d %H:%M:%S"     # store-local wall time, no zone info
UTC_FMT = "%Y-%m-%dT%H:%M:%SZ"      # ISO-8601 UTC, 'Z' = Zulu = UTC


def to_utc(local_dt: datetime, tz: str) -> datetime:
    """Naive local wall time in `tz` -> naive UTC.

    TODO 1: attach the zone with .replace(tzinfo=ZoneInfo(tz)), convert with .astimezone(UTC),
            then drop the tzinfo again with .replace(tzinfo=None).
    """
    raise NotImplementedError


def format_ts(local_dt: datetime, tz: str, as_utc: bool) -> str:
    """TODO 2: if as_utc, return the UTC time formatted with UTC_FMT; else local time with LOCAL_FMT."""
    raise NotImplementedError


def parse_ts(value: str, tz: str) -> datetime:
    """TODO 3: accept EITHER format and always return naive UTC.
    A value ending in 'Z' is already UTC. Anything else is local wall time in `tz`.
    """
    raise NotImplementedError


def local_business_date(utc_dt: datetime, tz: str) -> date:
    """TODO 4: naive UTC -> the calendar date at the store (convert to tz, then .date())."""
    raise NotImplementedError