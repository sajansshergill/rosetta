"""Cross-channel return: $150 headphones ordered online Wed Nov 4 at 8pm ET, shipped from DC1 Thu Nov 5,
returned in the Denver store Thu Nov 12 without the order number (fuzzy-matched by customer + SKU + amount).

8pm ET is 1am UTC the next day, so a UTC-formatted timestamp must still land on Nov 4 locally.
Expected (stores WEB + S04): gross {11-02: 150, 11-09: 0}, net {150, -150}, cohort {0, 0},
recognized {135, -135} (10% electronics reserve), units shipped {1, 0}.
"""
from datetime import datetime

from generator.sources.pos import add_order
from generator.sources.returns import add_return
from generator.sources.wms import add_shipment

NAME = "cross_channel_return"
STORES = ["WEB", "S04"]
DESCRIPTION = "Bought online, returned in store"


def build(world) -> None:
    headphones = world.product("HPH-150")
    customer = "C-SCN-XCH"
    order = add_order(world, store_id="WEB", channel_id="online", customer_id=customer,
                      order_local=datetime(2026, 11, 4, 20, 0), lines=[(headphones, 1)],
                      duplicate_lines=False)
    add_shipment(world, order, datetime(2026, 11, 5, 9, 0), node="DC1", invoiced=True)
    add_return(world, order=order, line=order.lines[0], product=headphones, quantity=1,
               store_id="S04", channel_id="store", customer_id=customer,
               refund_local=datetime(2026, 11, 12, 15, 0), keep_order_link=False,
               with_receipt=True, reason_code="not_as_expected")