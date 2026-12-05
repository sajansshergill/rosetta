"""Lesson 01 — Python data modeling & deterministic data.

Fill in the three TODOs, then run:  python -m lessons.run check 01
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Product:
    product_id: str
    sku: str
    category: str
    unit_price: float


@dataclass
class OrderLine:
    product: Product
    quantity: int

    @property
    def amount(self) -> float:
        return round(self.product.unit_price * self.quantity, 2)


@dataclass
class Order:
    order_id: str
    customer_id: str
    lines: list[OrderLine] = field(default_factory=list)

    @property
    def total(self) -> float:
        return round(sum(line.amount for line in self.lines), 2)


class IdFactory:
    def __init__(self) -> None:
        self._counters: dict[str, int] = {}

    def next(self, prefix: str) -> str:
        n = self._counters.get(prefix, 0) + 1
        self._counters[prefix] = n
        return f"{prefix}-{n:07d}"


CATALOG = [
    Product("P001", "JKT-100", "apparel", 100.00),
    Product("P002", "SWT-060", "apparel", 60.00),
    Product("P003", "SCK-010", "accessories", 10.00),
    Product("P004", "HPH-150", "electronics", 150.00),
]


def generate_orders(n: int, seed: int) -> list[Order]:
    rng = random.Random(seed)
    ids = IdFactory()
    orders: list[Order] = []
    for _ in range(n):
        order = Order(order_id=ids.next("ORD"), customer_id=f"C{rng.randint(1, 500):05d}")
        picks = rng.sample(CATALOG, k=rng.randint(1, 3))
        order.lines = [OrderLine(product=p, quantity=rng.randint(1, 3)) for p in picks]
        orders.append(order)
    return orders