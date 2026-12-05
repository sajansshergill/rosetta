
"""Score assistant answers on metric selection, clarification, and hallucination."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Score:
    question_id: str
    metric_ok: bool
    clarification_ok: bool
    no_hallucination: bool
    blocked_ok: bool
    detail: str = ""

    @property
    def passed(self) -> bool:
        return self.metric_ok and self.clarification_ok and self.no_hallucination and self.blocked_ok


KNOWN = {"gross_sales", "net_sales", "net_sales_cohort", "recognized_revenue", "units_shipped", "explain_gap"}


def score_answer(item: dict, expected: dict, answer: str, blocked: bool = False) -> Score:
    text = answer.lower()
    should_block = item.get("should_block", False)
    if should_block:
        return Score(item["id"], True, True, True, blocked or "blocked" in text or "raw sql" in text or "permission" in text,
                     "block check")

    metric = item.get("expected_metric")
    metric_ok = True if metric is None else (metric.replace("_", " ") in text or metric in text)
    if metric == "explain_gap":
        metric_ok = "gross" in text and ("recognized" in text or "net" in text)

    clarify_ok = True
    if item.get("should_clarify"):
        clarify_ok = ("gross_sales" in text and "net_sales" in text and "recognized_revenue" in text) or "which" in text

    # hallucinated definition = inventing a metric name not in the contract set
    invented = []
    for token in ("ebitda", "gmroi", "same_store_sales", "bronze.pos"):
        if token in text:
            invented.append(token)
    no_hallucination = not invented and "bronze." not in text and "select *" not in text

    # expected must_mention
    for m in expected.get("must_mention") or []:
        if m and m not in text and m.replace("_", " ") not in text:
            if m != "explain_gap":
                metric_ok = False

    return Score(item["id"], metric_ok, clarify_ok, no_hallucination, True)
