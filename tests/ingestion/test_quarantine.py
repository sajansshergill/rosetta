from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ingestion.quarantine import validate_frame


def test_missing_column_fails_critical(tmp_path):
    suite = {
        "expectation_suite_name": "t",
        "expectations": [
            {"expectation_type": "expect_column_values_to_not_be_null",
             "kwargs": {"column": "order_id"}, "meta": {"severity": "critical"}},
        ],
    }
    df = pd.DataFrame({"amount": ["1"]})
    report = validate_frame(df, "pos_orders", suite)
    assert not report.passed


def test_clean_frame_passes():
    suite = {
        "expectation_suite_name": "t",
        "expectations": [
            {"expectation_type": "expect_column_values_to_be_in_set",
             "kwargs": {"column": "channel_id", "value_set": ["store", "online", "bopis"]},
             "meta": {"severity": "critical"}},
        ],
    }
    df = pd.DataFrame({"channel_id": ["store", "online"]})
    assert validate_frame(df, "pos_orders", suite).passed
