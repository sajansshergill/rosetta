from datetime import date, datetime

from lessons._harness import load_module

NY, LA = "America/New_York", "America/Los_Angeles"


def run(d, c):
    m = load_module(d / "tz.py")

    def evening_crosses_midnight():
        got = m.to_utc(datetime(2026, 11, 4, 20, 0), NY)
        assert got == datetime(2026, 11, 5, 1, 0), f"8pm ET Nov 4 should be 01:00 UTC Nov 5, got {got}"
    c.case("8pm in New York is the next day in UTC", evening_crosses_midnight)

    def dst():
        before = m.to_utc(datetime(2026, 10, 31, 9, 0), NY)
        after = m.to_utc(datetime(2026, 11, 1, 9, 0), NY)
        assert before == datetime(2026, 10, 31, 13, 0), f"Oct 31 9am ET is UTC-4 -> 13:00, got {before}"
        assert after == datetime(2026, 11, 1, 14, 0), f"Nov 1 9am ET is UTC-5 -> 14:00, got {after}"
    c.case("handles the DST change on Nov 1", dst, "use ZoneInfo, never a fixed offset")

    def formats():
        local = datetime(2026, 10, 31, 21, 30)
        assert m.format_ts(local, LA, as_utc=False) == "2026-10-31 21:30:00"
        assert m.format_ts(local, LA, as_utc=True) == "2026-11-01T04:30:00Z"
    c.case("format_ts writes both source formats", formats)

    def parses_both():
        a = m.parse_ts("2026-11-01T04:30:00Z", LA)
        b = m.parse_ts("2026-10-31 21:30:00", LA)
        assert a == b == datetime(2026, 11, 1, 4, 30), f"both should be 2026-11-01 04:30 UTC, got {a} and {b}"
    c.case("parse_ts accepts either format and returns UTC", parses_both)

    def business_date():
        utc = m.parse_ts("2026-11-01T04:30:00Z", LA)
        got = m.local_business_date(utc, LA)
        assert got == date(2026, 10, 31), f"9:30pm PT on Oct 31 is still Oct 31 at the store, got {got}"
        assert m.local_business_date(datetime(2026, 11, 5, 1, 0), NY) == date(2026, 11, 4)
    c.case("business date comes from LOCAL time, not UTC", business_date)

    def round_trip():
        for hour in range(24):
            local = datetime(2026, 11, 4, hour, 15)
            for as_utc in (True, False):
                s = m.format_ts(local, NY, as_utc)
                assert m.local_business_date(m.parse_ts(s, NY), NY) == date(2026, 11, 4), f"hour {hour} {s}"
    c.case("round trip keeps every hour on the right business date", round_trip)