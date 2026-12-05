from __future__ import annotations

import pytest

from assistant.guardrails import assert_safe_user_text, format_citation


def test_blocks_raw_sql():
    with pytest.raises(PermissionError):
        assert_safe_user_text("select * from bronze.pos_orders")


def test_allows_metric_question():
    assert_safe_user_text("What was net_sales last week?")


def test_citation_format():
    assert "v1.2.0" in format_citation("net_sales", "1.2.0", "2026-11-27")
