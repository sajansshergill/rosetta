"""WMS: outbound shipments (fulfillment) and restocks of returned goods."""
from __future__ import annotations

from datetime import datetime

from generator.entities import EconomicEvent, Order, Product, World
from generator.mess.sku_drift import drift
from generator.mess.timezones import format_ts


def add_shipment(world: World, order: Order, shipped_local: datetime, node: str, invoiced: bool | None = None) -> str:
    """Fulfill every line of an order from `node`. Store sales fulfill instantly from the store node.

    invoiced: force whether the GL books this shipment; None uses the random uninvoiced rate.
    """
    if invoiced is None:
        rate = world.mess.uninvoiced_shipment_rate
        invoiced = not (rate > 0 and world.rng.random() < rate)
    if not invoiced:
        world.manifest["uninvoiced_order_ids"].append(order.order_id)

    tz = world.tz(node)
    shipment_id = world.ids.next("SHP")
    for line in order.lines:
        world.add_row("wms_shipments", {
            "shipment_id": f"{shipment_id}-{line.line_number}",
            "order_id": order.order_id,
            "ship_node": node,
            "wms_sku": drift(line.product.wms_sku, world.mess.sku_drift_rate, world.rng),
            "quantity": line.quantity,
            "shipped_ts": format_ts(shipped_local, tz, world.mess.utc_timestamp_rate, world.rng),
        })
        world.econ.append(EconomicEvent(
            kind="sale",
            event_date=shipped_local.date(),
            store_id=order.store_id,
            channel_id=order.channel_id,
            amount=line.amount,
            category=line.product.category,
            reference_type="order",
            reference_id=order.order_id,
            invoiced=invoiced,
        ))
    return shipment_id


def add_restock(world: World, *, return_receipt_id: str, node: str, product: Product, quantity: int, restocked_local: datetime) -> str:
    restock_id = world.ids.next("RST")
    world.add_row("wms_restocks", {
        "restock_id": restock_id,
        "return_receipt_id": return_receipt_id,
        "node": node,
        "wms_sku": drift(product.wms_sku, world.mess.sku_drift_rate, world.rng),
        "quantity": quantity,
        "restocked_ts": format_ts(restocked_local, world.tz(node), world.mess.utc_timestamp_rate, world.rng),
    })
    return restock_id