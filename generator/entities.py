"""Shared entities (products, stores, customers) and the in-memory World that sources write into.

Products, stores and reserve rates are read from the dbt seeds so the generator and the
warehouse always agree on master data.
"""
from __future__ import annotations

import csv
import json
import random
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SEEDS_DIR = REPO_ROOT / "dbt" / "seeds"

# Column order for every raw extract. Bronze keeps these as-is (all strings).
COLUMNS: dict[str, list[str]] = {
    "pos_orders": ["order_id", "customer_id", "store_id", "channel_id", "order_ts", "source_system"],
    "pos_order_lines": ["order_line_id", "order_id", "line_number", "oms_sku", "quantity", "unit_price", "line_amount"],
    "returns_refunds": [
        "refund_id", "return_receipt_id", "original_order_id", "customer_id", "store_id", "channel_id",
        "oms_sku", "quantity", "refund_amount", "refund_ts", "is_exchange", "reason_code",
    ],
    "returns_receipts": ["return_receipt_id", "store_id", "wms_sku", "quantity", "item_condition", "received_ts"],
    "wms_shipments": ["shipment_id", "order_id", "ship_node", "wms_sku", "quantity", "shipped_ts"],
    "wms_restocks": ["restock_id", "return_receipt_id", "node", "wms_sku", "quantity", "restocked_ts"],
    "gl_entries": [
        "entry_id", "posting_date", "account", "amount", "store_id", "channel_id",
        "reference_type", "reference_id", "memo",
    ],
}


@dataclass(frozen=True)
class Product:
    product_id: str
    oms_sku: str
    wms_sku: str
    name: str
    category: str
    unit_price: float


@dataclass(frozen=True)
class Store:
    store_id: str
    name: str
    region: str
    timezone: str
    store_type: str


@dataclass
class OrderLine:
    order_line_id: str
    line_number: int
    product: Product
    quantity: int
    unit_price: float

    @property
    def amount(self) -> float:
        return round(self.unit_price * self.quantity, 2)


@dataclass
class Order:
    order_id: str
    store_id: str
    channel_id: str
    customer_id: str | None
    order_local: datetime
    lines: list[OrderLine] = field(default_factory=list)


@dataclass
class MessConfig:
    """How much deliberate mess to inject. All zero = perfectly clean sources."""

    utc_timestamp_rate: float = 0.0       # share of timestamps written as UTC ISO-Z instead of store-local
    sku_drift_rate: float = 0.0           # share of WMS SKUs written in a non-canonical format
    duplicate_line_rate: float = 0.0      # share of POS order lines emitted twice
    uninvoiced_shipment_rate: float = 0.0  # shipments the GL never books (SHIP_NO_INVOICE)
    returnless_refund_rate: float = 0.0   # refunds issued with no return receipt (REFUND_NO_RECEIPT)
    gl_lag_days: int = 2                  # ledger posts N days after the business event

    @classmethod
    def from_dict(cls, d: dict | None) -> MessConfig:
        return cls(**(d or {}))


def _read_seed(name: str) -> list[dict]:
    with open(SEEDS_DIR / f"{name}.csv", newline="") as f:
        return list(csv.DictReader(f))


def load_products() -> list[Product]:
    return [
        Product(r["product_id"], r["oms_sku"], r["wms_sku"], r["product_name"], r["category"], float(r["unit_price"]))
        for r in _read_seed("sku_mapping")
    ]


def load_stores() -> list[Store]:
    return [Store(r["store_id"], r["store_name"], r["region"], r["timezone"], r["store_type"]) for r in _read_seed("stores")]


def load_reserve_rates() -> dict[str, float]:
    return {r["category"]: float(r["reserve_rate"]) for r in _read_seed("returns_reserve_rates")}


class IdFactory:
    def __init__(self) -> None:
        self._counters: dict[str, int] = {}

    def next(self, prefix: str) -> str:
        n = self._counters.get(prefix, 0) + 1
        self._counters[prefix] = n
        return f"{prefix}-{n:07d}"


@dataclass
class EconomicEvent:
    """A business event the GL must eventually book (a fulfilled sale or an issued refund)."""

    kind: str               # "sale" | "refund"
    event_date: date        # local business date of the event
    store_id: str
    channel_id: str
    amount: float           # positive amount of goods
    category: str
    reference_type: str     # "order" | "refund"
    reference_id: str
    invoiced: bool = True   # False => the GL never books it (injected break)


class World:
    """Holds every row for every source table while a dataset is being built."""

    def __init__(self, mess: MessConfig | None = None, seed: int = 42) -> None:
        self.mess = mess or MessConfig()
        self.rng = random.Random(seed)
        self.ids = IdFactory()
        self.products = load_products()
        self.stores = {s.store_id: s for s in load_stores()}
        self.reserve_rates = load_reserve_rates()
        self.tables: dict[str, list[dict]] = {t: [] for t in COLUMNS}
        self.econ: list[EconomicEvent] = []
        # Ground truth for injected problems, so tests can measure detection precision/recall.
        self.manifest: dict[str, list[str]] = {
            "uninvoiced_order_ids": [],
            "returnless_refund_ids": [],
            "duplicated_order_line_ids": [],
            "orphan_refund_ids": [],
            "unlinked_refund_ids": [],
        }

    # ---- lookups ---------------------------------------------------------
    def product(self, oms_sku: str) -> Product:
        for p in self.products:
            if p.oms_sku == oms_sku:
                return p
        raise KeyError(oms_sku)

    def tz(self, store_id: str) -> str:
        return self.stores[store_id].timezone

    def physical_stores(self) -> list[Store]:
        return [s for s in self.stores.values() if s.store_type == "store"]

    # ---- output ----------------------------------------------------------
    def add_row(self, table: str, row: dict) -> None:
        self.tables[table].append(row)

    def write(self, out_dir: Path) -> dict[str, int]:
        out_dir.mkdir(parents=True, exist_ok=True)
        counts = {}
        for table, cols in COLUMNS.items():
            path = out_dir / f"{table}.csv"
            with open(path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=cols)
                w.writeheader()
                for row in self.tables[table]:
                    w.writerow({c: "" if row.get(c) is None else row.get(c) for c in cols})
            counts[table] = len(self.tables[table])
        (out_dir / "_manifest.json").write_text(json.dumps({"row_counts": counts, **self.manifest}, indent=2))
        return counts