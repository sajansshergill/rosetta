"""Ledger timing: the GL posts business events N days late, and finance accrues across month close.

If an event happens on Oct 31 but posts on Nov 2, finance books a close_adjustment accrual on
Oct 31 (same sign as the postings) and reverses it on Nov 1, so each closed month reflects
its own events.
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta


def posting_date(event_date: date, lag_days: int) -> date:
    return event_date + timedelta(days=lag_days)


def month_end(d: date) -> date:
    return date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def first_of_next_month(d: date) -> date:
    return month_end(d) + timedelta(days=1)


def crosses_close(event_date: date, post_date: date) -> bool:
    return (event_date.year, event_date.month) != (post_date.year, post_date.month)