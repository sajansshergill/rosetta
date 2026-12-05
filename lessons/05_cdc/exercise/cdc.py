"""Lesson 05 — reference solution."""
from __future__ import annotations


def apply_cdc(events: list[dict]) -> dict[str, str]:
    """Return {order_id: current_status} from a CDC event list.

    Each event: {"lsn": int, "order_id": str, "op": "I"|"U"|"D", "status": str}
    """
    latest: dict[str, dict] = {}
    for ev in events:
        key = ev["order_id"]
        if key not in latest or ev["lsn"] > latest[key]["lsn"]:   # highest LSN wins, regardless of arrival order
            latest[key] = ev
    return {k: ev["status"] for k, ev in latest.items() if ev["op"] != "D"}   # latest = delete -> gone


def history(events: list[dict], order_id: str) -> list[str]:
    """Statuses for one order in commit order."""
    return [ev["status"] for ev in sorted(events, key=lambda e: e["lsn"]) if ev["order_id"] == order_id]