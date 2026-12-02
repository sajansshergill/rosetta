"""Simulate a CDC (change data capture) feed of order status changes from the OMS.

Real OMS databases expose status changes through a CDC log rather than a clean status column.
This reads the raw order, shipment and refund extracts and emits an event log:

  op=I  placed               at order_ts
  op=U  fulfilled            at the first shipment
  op=U  partially_returned   when some (not all) units are refunded
  op=U  returned             when every unit is refunded

Event timestamps are UTC ISO-8601 (CDC logs don't carry store-local time).

Usage: python -m ingestion.cdc_simulator [--raw data/raw]
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

from generator.entities import REPO_ROOT, load_stores
from generator.mess.timezones import UTC_FMT, parse_ts

OUT_COLUMNS = ["event_id", "order_id", "op", "status", "event_ts", "lsn"]


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def build_events(raw_dir: Path) -> list[dict]:
    tz = {s.store_id: s.timezone for s in load_stores()}
    orders = _read(raw_dir / "pos_orders.csv")
    lines = _read(raw_dir / "pos_order_lines.csv")
    shipments = _read(raw_dir / "wms_shipments.csv")
    refunds = _read(raw_dir / "returns_refunds.csv")

    order_store = {o["order_id"]: o["store_id"] for o in orders}
    units_ordered: dict[str, int] = defaultdict(int)
    seen_lines = set()
    for line in lines:
        if line["order_line_id"] in seen_lines:
            continue  # duplicate POS emission
        seen_lines.add(line["order_line_id"])
        units_ordered[line["order_id"]] += int(line["quantity"])

    raw_events: list[tuple] = []
    for o in orders:
        raw_events.append((parse_ts(o["order_ts"], tz[o["store_id"]]), o["order_id"], "I", "placed"))

    first_ship: dict[str, object] = {}
    for s in shipments:
        ts = parse_ts(s["shipped_ts"], tz[s["ship_node"]])
        if s["order_id"] not in first_ship or ts < first_ship[s["order_id"]]:
            first_ship[s["order_id"]] = ts
    for order_id, ts in first_ship.items():
        raw_events.append((ts, order_id, "U", "fulfilled"))

    refunded: dict[str, int] = defaultdict(int)
    linked = sorted((r for r in refunds if r["original_order_id"]),
                    key=lambda r: parse_ts(r["refund_ts"], tz[r["store_id"]]))
    for r in linked:
        oid = r["original_order_id"]
        if oid not in order_store:
            continue
        refunded[oid] += int(r["quantity"])
        status = "returned" if refunded[oid] >= units_ordered[oid] else "partially_returned"
        raw_events.append((parse_ts(r["refund_ts"], tz[r["store_id"]]), oid, "U", status))

    raw_events.sort(key=lambda e: (e[0], e[1]))
    return [
        {"event_id": f"EVT-{i:08d}", "order_id": oid, "op": op, "status": status,
         "event_ts": ts.strftime(UTC_FMT), "lsn": i}
        for i, (ts, oid, op, status) in enumerate(raw_events, start=1)
    ]


def write_events(raw_dir: Path) -> int:
    events = build_events(raw_dir)
    with open(raw_dir / "pos_order_events.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLUMNS)
        w.writeheader()
        w.writerows(events)
    return len(events)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--raw", type=Path, default=REPO_ROOT / "data" / "raw")
    args = p.parse_args(argv)
    n = write_events(args.raw)
    print(f"Wrote {n:,} CDC events to {args.raw / 'pos_order_events.csv'}")


if __name__ == "__main__":
    main()