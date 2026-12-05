from __future__ import annotations

import random
from datetime import date, datetime

from generator.mess.gl_lag import crosses_close, posting_date
from generator.mess.sku_drift import drift, normalize
from generator.mess.timezones import format_ts, parse_ts, to_utc


def test_sku_normalize_and_drift():
    assert normalize("  wms-jkt-100 ") == "WMSJKT100"
    drifted = drift("WMS-JKT-100", 1.0, random.Random(0))
    assert drifted != "WMS-JKT-100"
    assert normalize(drifted) == "WMSJKT100"


def test_timezone_formats():
    local = datetime(2026, 11, 4, 20, 0)
    s = format_ts(local, "America/New_York", utc_rate=1.0, rng=random.Random(0))
    assert s.endswith("Z")
    assert parse_ts(s, "America/New_York") == to_utc(local, "America/New_York")
    local_s = format_ts(local, "America/New_York", utc_rate=0.0, rng=random.Random(0))
    assert local_s == "2026-11-04 20:00:00"


def test_gl_lag_crosses_month():
    assert posting_date(date(2026, 10, 31), 2) == date(2026, 11, 2)
    assert crosses_close(date(2026, 10, 31), date(2026, 11, 2))
