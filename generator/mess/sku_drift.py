"""SKU mess: the WMS doesn't always write its own SKU in canonical form.

Variants: lower-cased, padded with whitespace, or a legacy format with the dashes stripped.
Staging normalizes with upper(trim()) and dash removal before joining to the crosswalk.
"""
from __future__ import annotations

import random

VARIANTS = ("lower", "padded", "legacy")


def drift(wms_sku: str, rate: float = 0.0, rng: random.Random | None = None) -> str:
    if rng is None or rate <= 0 or rng.random() >= rate:
        return wms_sku
    variant = rng.choice(VARIANTS)
    if variant == "lower":
        return wms_sku.lower()
    if variant == "padded":
        return f"  {wms_sku} "
    return wms_sku.replace("-", "")


def normalize(sku: str) -> str:
    """Python mirror of the staging normalization, used in tests."""
    return sku.strip().upper().replace("-", "")