"""Only path from the assistant to data. No raw SQL against bronze/silver tables."""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import duckdb
import yaml

from generator.entities import REPO_ROOT

METRICS_DIR = REPO_ROOT / "metrics"
DEFAULT_DB = Path(os.environ.get("DUCKDB_PATH", REPO_ROOT / "data" / "rosetta.duckdb"))

METRIC_COLUMNS = {
    "gross_sales": "gross_sales",
    "net_sales": "net_sales",
    "net_sales_cohort": "net_sales_cohort",
    "recognized_revenue": "recognized_revenue",
    "units_shipped": "units_shipped",
}


class SemanticClient:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path or DEFAULT_DB)
        self._contracts = self._load_contracts()

    def _load_contracts(self) -> dict[str, dict]:
        out = {}
        for path in METRICS_DIR.glob("*.yml"):
            with open(path) as f:
                data = yaml.safe_load(f)
            if data and "name" in data:
                out[data["name"]] = data
        return out

    def _con(self) -> duckdb.DuckDBPyConnection:
        return duckdb.connect(str(self.db_path), read_only=True)

    def list_metrics(self) -> list[dict]:
        return [
            {
                "name": c["name"],
                "owner": c["owner"],
                "version": c["version"],
                "description": c["description"],
            }
            for c in self._contracts.values()
        ]

    def describe_metric(self, name: str) -> dict:
        if name not in self._contracts:
            raise KeyError(f"Unknown metric '{name}'. Known: {sorted(self._contracts)}")
        return self._contracts[name]

    def freshness(self) -> str:
        con = self._con()
        try:
            ts = con.execute("select max(loaded_at) from bronze._load_log where status = 'loaded'").fetchone()[0]
        except duckdb.Error:
            ts = None
        finally:
            con.close()
        return str(ts) if ts else "unknown"

    def query_metric(self, name: str, week_start: date | None = None) -> dict:
        if name not in METRIC_COLUMNS:
            raise KeyError(f"Unknown metric '{name}'")
        col = METRIC_COLUMNS[name]
        contract = self.describe_metric(name)
        con = self._con()
        try:
            if week_start is None:
                week_start = con.execute("select max(week_start) from metrics.weekly_board").fetchone()[0]
            total = con.execute(
                f"select round(coalesce(sum({col}), 0), 2) from metrics.weekly_board where week_start = ?",
                [week_start],
            ).fetchone()[0]
            by_channel = con.execute(
                f"""select channel_id, round(sum({col}), 2) as value
                    from metrics.weekly_board where week_start = ?
                    group by 1 order by 1""",
                [week_start],
            ).fetchdf()
        finally:
            con.close()
        return {
            "metric": name,
            "version": contract["version"],
            "owner": contract["owner"],
            "week_start": str(week_start),
            "value": float(total),
            "by_channel": by_channel.to_dict(orient="records"),
            "fresh_as_of": self.freshness(),
        }

    def explain_gap(self, week_start: date | None = None) -> dict:
        con = self._con()
        try:
            if week_start is None:
                week_start = con.execute("select max(week_start) from metrics.weekly_board").fetchone()[0]
            row = con.execute(
                """
                select
                  round(sum(gross_sales), 2) as gross_sales,
                  round(sum(net_sales), 2) as net_sales,
                  round(sum(recognized_revenue), 2) as recognized_revenue,
                  round(sum(gross_sales) - sum(net_sales), 2) as returns_timing,
                  round(sum(net_sales) - sum(recognized_revenue), 2) as recognition_gap
                from metrics.weekly_board where week_start = ?
                """,
                [week_start],
            ).fetchone()
        finally:
            con.close()
        return {
            "week_start": str(week_start),
            "gross_sales": float(row[0]),
            "net_sales": float(row[1]),
            "recognized_revenue": float(row[2]),
            "returns_timing": float(row[3]),
            "recognition_gap": float(row[4]),
            "fresh_as_of": self.freshness(),
        }
