"""The $100 jacket: bought in week 1 (Tue Nov 3), returned in week 2 (Wed Nov 11) at the same store.

Expected (weeks start Monday):
  gross_sales        2026-11-02: 100   2026-11-09: 0
  net_sales          2026-11-02: 100   2026-11-09: -100
  net_sales_cohort   2026-11-02: 0     2026-11-09: 0
  recognized_revenue 2026-11-02: 80    2026-11-09: -80   (20% apparel reserve, 2-day GL lag)
  units_shipped      2026-11-02: 1     2026-11-09: 0     (+1 restocked in week 2)
"""
from datetime import datetime

from generator.sources.pos import add_order
from generator.sources.returns import add_return
from generator.sources.wms import add_shipment

NAME = "jacket_return"
STORES = ["S01"]
DESCRIPTION = "$100 jacket bought week 1, returned week 2"


def build(world) -> None:
    jacket = world.product("JKT-100")
    sold_at = datetime(2026, 11, 3, 14, 15)
    order = add_order(world, store_id="S01", channel_id="store", customer_id="C-SCN-JACKET",
                      order_local=sold_at, lines=[(jacket, 1)], duplicate_lines=False)
    add_shipment(world, order, sold_at, node="S01", invoiced=True)
    add_return(world, order=order, line=order.lines[0], product=jacket, quantity=1,
               store_id="S01", channel_id="store", customer_id="C-SCN-JACKET",
               refund_local=datetime(2026, 11, 11, 11, 0), with_receipt=True,
               reason_code="wrong_size")