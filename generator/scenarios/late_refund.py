"""Late refund: $80 boots sold Oct 20 in Los Angeles, refunded Sat Oct 31 at 9:30pm PT.

9:30pm PT on Oct 31 is Nov 1 in UTC, and the GL posts the refund on Nov 2 (after October close).
Finance accrues it on Oct 31 and reverses on Nov 1, so:
  recognized_revenue for S05: October 0, November 0
  net_sales for S05:          October 0
"""
from datetime import datetime

from generator.sources.pos import add_order
from generator.sources.returns import add_return
from generator.sources.wms import add_shipment

NAME = "late_refund"
STORES = ["S05"]
DESCRIPTION = "Refund lands after month close"


def build(world) -> None:
    boots = world.product("BTS-080")
    sold_at = datetime(2026, 10, 20, 13, 0)
    order = add_order(world, store_id="S05", channel_id="store", customer_id="C-SCN-LATE",
                      order_local=sold_at, lines=[(boots, 1)], duplicate_lines=False)
    add_shipment(world, order, sold_at, node="S05", invoiced=True)
    add_return(world, order=order, line=order.lines[0], product=boots, quantity=1,
               store_id="S05", channel_id="store", customer_id="C-SCN-LATE",
               refund_local=datetime(2026, 10, 31, 21, 30), with_receipt=True)