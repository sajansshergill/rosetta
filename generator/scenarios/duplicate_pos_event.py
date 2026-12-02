"""Duplicate POS event: a $25 tee sold Wed Nov 4 in Seattle; the POS retried and emitted the line twice.

Expected for week 2026-11-02 (S06): gross 25 (not 50).
"""
from datetime import datetime

from generator.sources.pos import add_order
from generator.sources.wms import add_shipment

NAME = "duplicate_pos_event"
STORES = ["S06"]
DESCRIPTION = "Same transaction emitted twice"


def build(world) -> None:
    tee = world.product("TEE-025")
    sold_at = datetime(2026, 11, 4, 12, 30)
    order = add_order(world, store_id="S06", channel_id="store", customer_id="C-SCN-DUP",
                      order_local=sold_at, lines=[(tee, 1)], duplicate_lines=True)
    add_shipment(world, order, sold_at, node="S06", invoiced=True)