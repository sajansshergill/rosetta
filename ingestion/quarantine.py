"""Data quality gate for incoming extracts.

Each raw file is validated against its Great Expectations-format suite (listed in
great_expectations/checkpoints/bronze_to_silver_gate.yml) before it becomes the active
bronze batch. A file that fails any expectation with meta.severity == "critical" is moved
to data/quarantine/ with a JSON report, and never reaches silver.

The validator below implements the subset of GE expectation types the suites use, so the
gate runs without a Great Expectations install. The suite files stay GE-compatible.
"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import yaml

from generator.entities import REPO_ROOT

GE_DIR = REPO_ROOT / "great_expectations"
CHECKPOINT = GE_DIR / "checkpoints" / "bronze_to_silver_gate.yml"


@dataclass
class ExpectationResult:
    expectation_type: str
    column: str | None
    success: bool
    severity: str
    unexpected_count: int = 0
    detail: str = ""


@dataclass
class ValidationReport:
    table: str
    suite: str | None
    results: list[ExpectationResult] = field(default_factory=list)

    @property
    def critical_failures(self) -> list[ExpectationResult]:
        return [r for r in self.results if not r.success and r.severity == "critical"]

    @property
    def warnings(self) -> list[ExpectationResult]:
        return [r for r in self.results if not r.success and r.severity != "critical"]

    @property
    def passed(self) -> bool:
        return not self.critical_failures

    def to_dict(self) -> dict:
        return {"table": self.table, "suite": self.suite, "passed": self.passed,
                "results": [r.__dict__ for r in self.results]}


def load_checkpoint(path: Path = CHECKPOINT) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def suite_for_table(table: str, checkpoint: dict | None = None) -> dict | None:
    checkpoint = checkpoint or load_checkpoint()
    for v in checkpoint.get("validations", []):
        if v["table"] == table:
            with open(GE_DIR / "expectations" / v["expectation_suite"]) as f:
                return json.load(f)
    return None


def _mostly_ok(bad: int, total: int, mostly: float | None) -> bool:
    if total == 0:
        return True
    return (1 - bad / total) >= (mostly if mostly is not None else 1.0)


def _check(df: pd.DataFrame, exp: dict) -> ExpectationResult:
    etype = exp["expectation_type"]
    kw = exp.get("kwargs", {})
    severity = exp.get("meta", {}).get("severity", "critical")
    col = kw.get("column")
    n = len(df)

    if col is not None and col not in df.columns:
        return ExpectationResult(etype, col, False, severity, n, "column missing")

    if etype == "expect_table_columns_to_match_set":
        expected, actual = set(kw["column_set"]), set(df.columns)
        ok = expected == actual if kw.get("exact_match", True) else expected <= actual
        return ExpectationResult(etype, None, ok, severity, 0, f"missing={sorted(expected - actual)} extra={sorted(actual - expected)}")

    if etype == "expect_table_row_count_to_be_between":
        lo, hi = kw.get("min_value"), kw.get("max_value")
        ok = (lo is None or n >= lo) and (hi is None or n <= hi)
        return ExpectationResult(etype, None, ok, severity, 0, f"rows={n}")

    series = df[col]
    blank = series.isna() | (series.astype(str).str.strip() == "")

    if etype == "expect_column_values_to_not_be_null":
        bad = int(blank.sum())
    elif etype == "expect_column_values_to_be_unique":
        bad = int(series[~blank].duplicated(keep=False).sum())
    elif etype == "expect_column_values_to_be_in_set":
        allowed = set(map(str, kw["value_set"]))
        bad = int((~blank & ~series.astype(str).isin(allowed)).sum())
    elif etype == "expect_column_values_to_match_regex":
        rx = re.compile(kw["regex"])
        bad = int((~blank & ~series.astype(str).map(lambda v: bool(rx.fullmatch(v)))).sum())
    elif etype == "expect_column_values_to_be_between":
        nums = pd.to_numeric(series[~blank], errors="coerce")
        lo, hi = kw.get("min_value"), kw.get("max_value")
        out = nums.isna()
        if lo is not None:
            out |= nums < lo
        if hi is not None:
            out |= nums > hi
        bad = int(out.sum())
    else:
        return ExpectationResult(etype, col, False, severity, 0, "unsupported expectation type")

    ok = _mostly_ok(bad, n, kw.get("mostly"))
    return ExpectationResult(etype, col, ok, severity, bad)


def validate_frame(df: pd.DataFrame, table: str, suite: dict | None) -> ValidationReport:
    report = ValidationReport(table, suite.get("expectation_suite_name") if suite else None)
    for exp in (suite or {}).get("expectations", []):
        report.results.append(_check(df, exp))
    return report


def validate_file(path: Path, table: str, checkpoint: dict | None = None) -> ValidationReport:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    return validate_frame(df, table, suite_for_table(table, checkpoint))


def quarantine_file(path: Path, report: ValidationReport, quarantine_dir: Path) -> Path:
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    dest = quarantine_dir / f"{path.stem}__{stamp}{path.suffix}"
    shutil.move(str(path), dest)
    dest.with_suffix(".report.json").write_text(json.dumps(report.to_dict(), indent=2))
    return dest