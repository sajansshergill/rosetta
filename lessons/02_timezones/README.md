# 02 · Timezones & UTC normalization

> **Say it in an interview (30 sec):** "Store every timestamp in UTC and convert to local time only
> to derive a *business date*. Sources often mix formats, so in staging I detect each format,
> normalize to UTC, then compute the local date in the store's own timezone. Using the IANA zone
> name (America/New_York) rather than a fixed offset handles daylight saving automatically."

## Why this matters

A sale at 8pm in New York on Nov 4 is 1am UTC on **Nov 5**. If you group by the UTC date, that
sale lands on the wrong day, the wrong week, maybe the wrong month. Finance will notice. This bug
is one of the most common causes of "the dashboard doesn't match the report".

## The theory

- **UTC** is the one unambiguous clock. Store and compare in UTC.
- A **naive** datetime has no timezone attached (`2026-11-04 20:00`). An **aware** one does.
  Naive values are only meaningful if you know which zone they were written in.
- **Business date** = the calendar date *where the business happened*. You get it by converting
  UTC → the store's local zone, then taking `.date()`.
- **IANA zone names** (`America/Los_Angeles`) know the DST rules. Fixed offsets (`-08:00`) are
  wrong for half the year.
- **DST fall back:** on 2026-11-01 New York goes from UTC−4 to UTC−5. 9am on Oct 31 is 13:00 UTC,
  9am on Nov 1 is 14:00 UTC. Your code must get both right without special-casing.

Python (3.9+):

```python
from zoneinfo import ZoneInfo
from datetime import UTC
aware = naive.replace(tzinfo=ZoneInfo("America/New_York"))  # "this wall time was in NY"
utc = aware.astimezone(UTC)                                  # convert
```

SQL (DuckDB) does the same thing:

```sql
timezone('UTC', timezone(store_tz, local_ts))        -- local wall time -> UTC
cast(timezone(store_tz, timezone('UTC', utc_ts)) as date)  -- UTC -> local business date
```

## How Rosetta uses it

- `generator/mess/timezones.py` writes ~30% of timestamps as UTC `...Z` and the rest as store-local.
- `dbt/macros/tz_normalize.sql`: `tz_normalize()` detects the format and returns UTC;
  `to_local_date()` gives the business date. Every staging model uses both.
- The `late_refund` scenario is a refund at 9:30pm PT on Oct 31, which is Nov 1 in UTC. The test
  `test_late_refund_dated_in_local_october` proves it lands in October.

## Your exercise

Open `exercise/tz.py` and implement `to_utc`, `format_ts`, `parse_ts` and `local_business_date`.

## Gotchas

- `datetime.replace(tzinfo=...)` *labels* a time; `astimezone()` *converts* it. Mixing them up
  shifts times by hours.
- Never compute a business date from a UTC timestamp directly.
- Ambiguous times exist: 1:30am on DST fall-back day happens twice. Python's `fold` attribute
  handles it; most pipelines accept the default.
- Keep timestamps naive-UTC or aware everywhere, not a mix, or comparisons will fail.

## Interview questions

**Q: A daily revenue report is off near midnight. What do you check first?**
A: Whether we group by UTC date instead of the local business date, and whether the source mixes
timestamp formats or zones.

**Q: Why not store local time?**
A: Local time is ambiguous across zones and during DST changes. UTC is monotonic and comparable;
local time is a presentation concern.

**Q: Fixed offset vs IANA timezone?**
A: An offset is a moment's relationship to UTC; a zone is the rules over time (including DST and
historical changes). Store the zone name.

**Q: How would you detect mixed timestamp formats in a source?**
A: A regex expectation on the column in the data quality gate (Rosetta's `bronze_pos_orders.json`
accepts exactly two formats), plus normalization in staging.