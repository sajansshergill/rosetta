"""POS / OMS: orders and order lines."""
from __future__ import annotations

from datetime import datetime

from generator.entities import Order, OrderLine, Product, World
from generator.mess.timezones import format_ts


def add_order(
    world: World,
    *,
    store_id: str,
    channel_id: str,
    customer_id: str | None,
    order_local: datetime,
    lines: list[tuple[Product, int]],
    duplicate_lines: bool | None = None,
) -> Order:
    """Create an order with its lines.

    duplicate_lines: force (True) or suppress (False) duplicate emission of the lines;
    None means use the world's random duplicate_line_rate.
    """
    order = Order(world.ids.next("ORD"), store_id, channel_id, customer_id, order_local)
    tz = world.tz(store_id)
    world.add_row("pos_orders", {
        "order_id": order.order_id,
        "customer_id": customer_id,
        "store_id": store_id,
        "channel_id": channel_id,
        "order_ts": format_ts(order_local, tz, world.mess.utc_timestamp_rate, world.rng),
        "source_system": "oms" if channel_id in ("online", "bopis") else "pos",
    })
    for i, (product, qty) in enumerate(lines, start=1):
        line = OrderLine(world.ids.next("OL"), i, product, qty, product.unit_price)
        order.lines.append(line)
        row = {
            "order_line_id": line.order_line_id,
            "order_id": order.order_id,
            "line_number": i,
            "oms_sku": product.oms_sku,
            "quantity": qty,
            "unit_price": f"{line.unit_price:.2f}",
            "line_amount": f"{line.amount:.2f}",
        }
        world.add_row("pos_order_lines", row)
        dup = duplicate_lines
        if dup is None:
            dup = world.mess.duplicate_line_rate > 0 and world.rng.random() < world.mess.duplicate_line_rate
        if dup:
            world.add_row("pos_order_lines", dict(row))  # POS retry re-emits the same line
            world.manifest["duplicated_order_line_ids"].append(line.order_line_id)
    return order