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
        # TODO 1: return unit price x quantity, rounded to 2 decimal places (cents).
        raise NotImplementedError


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
        # TODO 2: keep a separate counter per prefix and return e.g. "ORD-0000001",
        #         then "ORD-0000002". "RFD" starts its own count at 1.
        #         Hint: f"{prefix}-{n:07d}" zero-pads to 7 digits.
        raise NotImplementedError


CATALOG = [
    Product("P001", "JKT-100", "apparel", 100.00),
    Product("P002", "SWT-060", "apparel", 60.00),
    Product("P003", "SCK-010", "accessories", 10.00),
    Product("P004", "HPH-150", "electronics", 150.00),
]


def generate_orders(n: int, seed: int) -> list[Order]:
    # TODO 3: build n orders.
    #   - Create ONE local generator: rng = random.Random(seed). Never call random.random()/random.seed().
    #   - Use an IdFactory for order ids ("ORD").
    #   - customer_id: f"C{rng.randint(1, 500):05d}"
    #   - each order gets 1-3 distinct products (rng.sample(CATALOG, k=rng.randint(1, 3)))
    #     each with quantity rng.randint(1, 3)
    raise NotImplementedError