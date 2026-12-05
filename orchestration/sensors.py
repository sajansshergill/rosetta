
"""Sensors that trigger when new raw extracts appear."""
from __future__ import annotations

from pathlib import Path

from generator.entities import REPO_ROOT

RAW_DIR = REPO_ROOT / "data" / "raw"
WATCH_FILES = [
    "pos_orders.csv",
    "pos_order_lines.csv",
    "returns_refunds.csv",
    "wms_shipments.csv",
    "gl_entries.csv",
]


def new_raw_files(raw_dir: Path = RAW_DIR) -> list[Path]:
    """Return raw extract paths that exist (sensor tick payload)."""
    return [raw_dir / name for name in WATCH_FILES if (raw_dir / name).exists()]


def should_trigger(raw_dir: Path = RAW_DIR) -> bool:
    return len(new_raw_files(raw_dir)) >= 3
