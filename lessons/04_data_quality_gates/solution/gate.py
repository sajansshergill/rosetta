"""Lesson 04 — reference solution."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

# A suite in Great Expectations format. meta.severity drives the routing decision.
ORDERS_SUITE = {
    "expectation_suite_name": "orders",
    "expectations": [
        {"expectation_type": "expect_column_values_to_not_be_null", "kwargs": {"column": "order_id"},
         "meta": {"severity": "critical"}},
        {"expectation_type": "expect_column_values_to_be_unique", "kwargs": {"column": "order_id"},
         "meta": {"severity": "critical"}},
        {"expectation_type": "expect_column_values_to_be_in_set",
         "kwargs": {"column": "channel_id", "value_set": ["store", "online", "bopis"]}, "meta": {"severity": "critical"}},
        {"expectation_type": "expect_column_values_to_match_regex",
         "kwargs": {"column": "order_ts", "regex": r"\d{4}-\d{2}-\d{2}( \d{2}:\d{2}:\d{2}|T\d{2}:\d{2}:\d{2}Z)"},
         "meta": {"severity": "critical"}},
        {"expectation_type": "expect_column_values_to_be_between",
         "kwargs": {"column": "amount", "min_value": 0.01, "max_value": 10000}, "meta": {"severity": "critical"}},
        {"expectation_type": "expect_column_values_to_not_be_null", "kwargs": {"column": "customer_id", "mostly": 0.7},
         "meta": {"severity": "warning"}},
    ],
}


def _blank(s: pd.Series) -> pd.Series:
    return s.isna() | (s.astype(str).str.strip() == "")


def check_not_null(s: pd.Series) -> int:
    return int(_blank(s).sum())


def check_unique(s: pd.Series) -> int:
    present = s[~_blank(s)]
    return int(present.duplicated(keep=False).sum())     # every row involved in a duplicate


def check_in_set(s: pd.Series, value_set: list) -> int:
    return int((~_blank(s) & ~s.astype(str).isin(set(map(str, value_set)))).sum())


def check_regex(s: pd.Series, regex: str) -> int:
    rx = re.compile(regex)
    return int((~_blank(s) & ~s.astype(str).map(lambda v: bool(rx.fullmatch(v)))).sum())


def check_between(s: pd.Series, min_value=None, max_value=None) -> int:
    nums = pd.to_numeric(s[~_blank(s)], errors="coerce")
    bad = nums.isna()                                    # not a number at all
    if min_value is not None:
        bad |= nums < min_value
    if max_value is not None:
        bad |= nums > max_value
    return int(bad.sum())


@dataclass
class Result:
    expectation: str
    column: str
    severity: str
    unexpected: int
    success: bool


@dataclass
class Report:
    results: list[Result] = field(default_factory=list)

    @property
    def critical_failures(self) -> list[Result]:
        return [r for r in self.results if not r.success and r.severity == "critical"]

    @property
    def warnings(self) -> list[Result]:
        return [r for r in self.results if not r.success and r.severity != "critical"]

    @property
    def passed(self) -> bool:
        return not self.critical_failures


CHECKS = {
    "expect_column_values_to_not_be_null": lambda s, kw: check_not_null(s),
    "expect_column_values_to_be_unique": lambda s, kw: check_unique(s),
    "expect_column_values_to_be_in_set": lambda s, kw: check_in_set(s, kw["value_set"]),
    "expect_column_values_to_match_regex": lambda s, kw: check_regex(s, kw["regex"]),
    "expect_column_values_to_be_between": lambda s, kw: check_between(s, kw.get("min_value"), kw.get("max_value")),
}


def validate(df: pd.DataFrame, suite: dict) -> Report:
    report = Report()
    for exp in suite["expectations"]:
        kw, etype = exp["kwargs"], exp["expectation_type"]
        severity = exp.get("meta", {}).get("severity", "critical")
        col = kw["column"]
        if col not in df.columns:                         # schema drift is always a failure
            report.results.append(Result(etype, col, severity, len(df), False))
            continue
        bad = CHECKS[etype](df[col], kw)
        mostly = kw.get("mostly", 1.0)
        ok = len(df) == 0 or (1 - bad / len(df)) >= mostly
        report.results.append(Result(etype, col, severity, bad, ok))
    return report


def route(df: pd.DataFrame, suite: dict) -> str:
    """'load' if no critical failures, else 'quarantine'."""
    return "load" if validate(df, suite).passed else "quarantine"