"""Even exchange: a $60 sweater bought Tue Nov 3 is exchanged for another size on Thu Nov 5.

The exchange is a refund of the original line plus a new $60 order the same day.
Expected for week 2026-11-02: gross 120, net 60, cohort 60, recognized 48, units shipped 2.
"""
from datetime import datetime

from generator.sources.pos import add_order
from generator.sources.returns import add_return
from generator.sources.wms import add_shipment

NAME = "exchange"
STORES = ["S02"]
DESCRIPTION = "Even exchange, same value"


def build(world) -> None:
    sweater = world.product("SWT-060")
    customer = "C-SCN-EXCH"
    sold_at = datetime(2026, 11, 3, 10, 0)
    order = add_order(world, store_id="S02", channel_id="store", customer_id=customer,
                      order_local=sold_at, lines=[(sweater, 1)], duplicate_lines=False)
    add_shipment(world, order, sold_at, node="S02", invoiced=True)

    swapped_at = datetime(2026, 11, 5, 12, 0)
    add_return(world, order=order, line=order.lines[0], product=sweater, quantity=1,
               store_id="S02", channel_id="store", customer_id=customer,
               refund_local=swapped_at, is_exchange=True, with_receipt=True)
    replacement = add_order(world, store_id="S02", channel_id="store", customer_id=customer,
                            order_local=swapped_at, lines=[(sweater, 1)], duplicate_lines=False)
    add_shipment(world, replacement, swapped_at, node="S02", invoiced=True)