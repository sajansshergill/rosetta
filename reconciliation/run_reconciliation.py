"""Daily reconciliation job.

Usage: python -m reconciliation.run_reconciliation [--db data/rosetta.duckdb]
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import duckdb
import yaml

from generator.entities import REPO_ROOT
from reconciliation.report import write_breaks
from reconciliation.rules import run_all

DEFAULT_DB = Path(os.environ.get("DUCKDB_PATH", REPO_ROOT / "data" / "rosetta.duckdb"))
TOLERANCES = Path(__file__).with_name("tolerances.yml")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = p.parse_args(argv)

    with open(TOLERANCES) as f:
        tol = yaml.safe_load(f) or {}

    con = duckdb.connect(str(args.db))
    breaks = run_all(con, drift_pct=float(tol.get("gl_drift_pct", 0.005)))
    n = write_breaks(con, breaks)
    by_code: dict[str, int] = {}
    for b in breaks:
        by_code[b["break_code"]] = by_code.get(b["break_code"], 0) + 1
    print(f"Wrote {n} breaks to gold.reconciliation_breaks")
    for code, count in sorted(by_code.items()):
        print(f"  {code:<20} {count:>6,}")
    con.close()


if __name__ == "__main__":
    main()
