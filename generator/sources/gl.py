"""General Ledger: derived from fulfilled sales and issued refunds, with posting lag and close accruals.

Accounts (amounts are signed revenue impact):
  sales_revenue     +amount at fulfillment
  returns_reserve   -amount * reserve_rate at fulfillment; +refund * reserve_rate when a refund releases it
  sales_returns     -refund at refund
  close_adjustment  month-end accrual of sales/returns whose postings land next month, reversed on day 1
                    (the reserve part of that accrual is booked to returns_reserve, so accounts stay pure)
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from generator.entities import World
from generator.mess.gl_lag import crosses_close, first_of_next_month, month_end, posting_date


def _post(world: World, rows: list, *, posting: date, account: str, amount: float, store_id: str,
          channel_id: str, reference_type: str, reference_id: str, memo: str) -> None:
    rows.append({
        "entry_id": None,
        "posting_date": posting.isoformat(),
        "account": account,
        "amount": f"{round(amount, 2):.2f}",
        "store_id": store_id,
        "channel_id": channel_id,
        "reference_type": reference_type,
        "reference_id": reference_id,
        "memo": memo,
    })


def build_gl(world: World, as_of: date | None = None) -> int:
    """Generate GL entries for all economic events. Postings after `as_of` are not in the extract yet,
    and a month only gets close accruals once its month-end is on or before `as_of`."""
    lag = world.mess.gl_lag_days
    rows: list[dict] = []
    accruals: dict[tuple, float] = defaultdict(float)

    for ev in sorted(world.econ, key=lambda e: (e.event_date, e.reference_id)):
        if not ev.invoiced:
            continue
        post = posting_date(ev.event_date, lag)
        rate = world.reserve_rates[ev.category]
        reserve = round(ev.amount * rate, 2)
        if ev.kind == "sale":
            entries = [("sales_revenue", ev.amount, "Revenue recognized at fulfillment"),
                       ("returns_reserve", -reserve, "Expected returns reserve")]
        else:
            entries = [("sales_returns", -ev.amount, "Refund issued"),
                       ("returns_reserve", reserve, "Reserve released by refund")]
        for account, amount, memo in entries:
            if as_of is None or post <= as_of:
                _post(world, rows, posting=post, account=account, amount=amount, store_id=ev.store_id,
                      channel_id=ev.channel_id, reference_type=ev.reference_type,
                      reference_id=ev.reference_id, memo=memo)
            if crosses_close(ev.event_date, post):
                accrual_account = "returns_reserve" if account == "returns_reserve" else "close_adjustment"
                accruals[(month_end(ev.event_date), ev.store_id, ev.channel_id, accrual_account)] += amount

    for (m_end, store_id, channel_id, account), amount in sorted(accruals.items()):
        if as_of is not None and m_end > as_of:
            continue  # month not closed yet
        period = m_end.strftime("%Y-%m")
        _post(world, rows, posting=m_end, account=account, amount=amount, store_id=store_id,
              channel_id=channel_id, reference_type="close", reference_id=f"CLOSE-{period}",
              memo="Accrual for events posting after close")
        reversal = first_of_next_month(m_end)
        if as_of is None or reversal <= as_of:
            _post(world, rows, posting=reversal, account=account, amount=-amount, store_id=store_id,
                  channel_id=channel_id, reference_type="close", reference_id=f"CLOSE-{period}",
                  memo="Reversal of prior-month close accrual")

    rows.sort(key=lambda r: (r["posting_date"], r["reference_id"], r["account"]))
    for row in rows:
        row["entry_id"] = world.ids.next("GL")
        world.add_row("gl_entries", row)
    return len(rows)