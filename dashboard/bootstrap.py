"""Build a demo warehouse on first launch (Streamlit Community Cloud has no checked-in DuckDB)."""
from __future__ import annotations

from pathlib import Path

from dashboard.data_access import db_path, ready
from generator.entities import REPO_ROOT
from generator.generate import main as generate_main
from ingestion.cdc_simulator import write_events
from ingestion.load_bronze import load
from orchestration.build_gold import build as build_gold
from reconciliation.run_reconciliation import main as reconcile_main


def ensure_warehouse(force: bool = False) -> Path:
    """Generate a compact scenario-rich dataset if metrics.weekly_board is missing."""
    path = db_path()
    if ready() and not force:
        return path

    raw = REPO_ROOT / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Compact cloud-friendly build: scenarios + a short scaled history for trend charts.
    generate_main(["--scale", "0.15", "--out", str(raw)])
    write_events(raw)
    if path.exists():
        path.unlink()
    load(raw, path)
    build_gold(path)
    reconcile_main(["--db", str(path)])
    return path
