"""Partial return: 3 pairs of $10 socks bought Tue Nov 3, 1 pair returned Fri Nov 6.

Expected for week 2026-11-02: gross 30, net 20, cohort 20.
"""
from datetime import datetime

from generator.sources.pos import add_order
from generator.sources.returns import add_return
from generator.sources.wms import add_shipment

NAME = "partial_return"
STORES = ["S03"]
DESCRIPTION = "1 of 3 units returned"


def build(world) -> None:
    socks = world.product("SCK-010")
    sold_at = datetime(2026, 11, 3, 17, 45)
    order = add_order(world, store_id="S03", channel_id="store", customer_id="C-SCN-PARTIAL",
                      order_local=sold_at, lines=[(socks, 3)], duplicate_lines=False)
    add_shipment(world, order, sold_at, node="S03", invoiced=True)
    add_return(world, order=order, line=order.lines[0], product=socks, quantity=1,
               store_id="S03", channel_id="store", customer_id="C-SCN-PARTIAL",
               refund_local=datetime(2026, 11, 6, 16, 0), with_receipt=True)