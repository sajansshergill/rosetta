"""Returns system: refunds, return receipts, exchanges."""
from __future__ import annotations

from datetime import datetime, timedelta

from generator.entities import EconomicEvent, Order, OrderLine, Product, World
from generator.mess.sku_drift import drift
from generator.mess.timezones import format_ts
from generator.sources.wms import add_restock


def add_return(
    world: World,
    *,
    product: Product,
    quantity: int,
    store_id: str,
    channel_id: str,
    customer_id: str | None,
    refund_local: datetime,
    order: Order | None = None,
    line: OrderLine | None = None,
    keep_order_link: bool = True,
    is_exchange: bool = False,
    item_condition: str = "sellable",
    with_receipt: bool | None = None,
    receiving_node: str | None = None,
    reason_code: str = "changed_mind",
) -> str:
    """Issue a refund, receive the item (unless returnless), and restock it if sellable.

    keep_order_link=False simulates a receipt-less or cross-channel return where the
    original order id is lost, so the warehouse has to fuzzy-match it back.
    """
    unit_price = line.unit_price if line else product.unit_price
    amount = round(unit_price * quantity, 2)
    refund_id = world.ids.next("RFD")

    if with_receipt is None:
        rate = world.mess.returnless_refund_rate
        with_receipt = not (rate > 0 and world.rng.random() < rate)

    receipt_id = None
    node = receiving_node or store_id
    if with_receipt:
        receipt_id = world.ids.next("RCV")
        world.add_row("returns_receipts", {
            "return_receipt_id": receipt_id,
            "store_id": node,
            "wms_sku": drift(product.wms_sku, world.mess.sku_drift_rate, world.rng),
            "quantity": quantity,
            "item_condition": item_condition,
            "received_ts": format_ts(refund_local, world.tz(node), world.mess.utc_timestamp_rate, world.rng),
        })
        if item_condition == "sellable":
            add_restock(world, return_receipt_id=receipt_id, node=node, product=product,
                        quantity=quantity, restocked_local=refund_local + timedelta(hours=3))
    else:
        world.manifest["returnless_refund_ids"].append(refund_id)

    linked_order_id = order.order_id if (order is not None and keep_order_link) else None
    if order is not None and not keep_order_link:
        world.manifest["unlinked_refund_ids"].append(refund_id)
    if linked_order_id is None and customer_id is None:
        world.manifest["orphan_refund_ids"].append(refund_id)

    world.add_row("returns_refunds", {
        "refund_id": refund_id,
        "return_receipt_id": receipt_id,
        "original_order_id": linked_order_id,
        "customer_id": customer_id,
        "store_id": store_id,
        "channel_id": channel_id,
        "oms_sku": product.oms_sku,
        "quantity": quantity,
        "refund_amount": f"{amount:.2f}",
        "refund_ts": format_ts(refund_local, world.tz(store_id), world.mess.utc_timestamp_rate, world.rng),
        "is_exchange": "Y" if is_exchange else "N",
        "reason_code": "exchange" if is_exchange else reason_code,
    })
    world.econ.append(EconomicEvent(
        kind="refund",
        event_date=refund_local.date(),
        store_id=store_id,
        channel_id=channel_id,
        amount=amount,
        category=product.category,
        reference_type="refund",
        reference_id=refund_id,
    ))
    return refund_id