
"""Pipeline assets: generate -> cdc -> bronze -> gold -> reconcile.

Works without Dagster installed; Definitions wraps these when dagster is present.
"""
from __future__ import annotations

from pathlib import Path

from generator.entities import REPO_ROOT
from generator.generate import main as generate_main
from ingestion.cdc_simulator import write_events
from ingestion.load_bronze import default_db_path, load
from orchestration.build_gold import build as build_gold
from reconciliation import run_reconciliation


def asset_generate(scale: float = 0.3) -> Path:
    raw = REPO_ROOT / "data" / "raw"
    generate_main(["--scale", str(scale), "--out", str(raw)])
    return raw


def asset_cdc(raw: Path | None = None) -> int:
    raw = raw or REPO_ROOT / "data" / "raw"
    return write_events(raw)


def asset_bronze(raw: Path | None = None, db: Path | None = None) -> list[dict]:
    raw = raw or REPO_ROOT / "data" / "raw"
    db = db or default_db_path()
    return load(raw, db)


def asset_gold(db: Path | None = None) -> dict[str, int]:
    return build_gold(db or default_db_path())


def asset_reconcile(db: Path | None = None) -> None:
    args = ["--db", str(db)] if db else None
    run_reconciliation.main(args)


def run_pipeline(scale: float = 0.3) -> None:
    print("== generate ==")
    raw = asset_generate(scale)
    print("== cdc ==")
    n = asset_cdc(raw)
    print(f"  {n:,} events")
    print("== bronze ==")
    for row in asset_bronze(raw):
        print(f"  {row['table']:<18} {row['status']:<26} {row.get('rows', 0):>7,}")
    print("== gold ==")
    for k, v in asset_gold().items():
        print(f"  {k:<42} {v:>8,}")
    print("== reconcile ==")
    asset_reconcile()
