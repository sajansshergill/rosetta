
"""Run the AI eval harness.

Usage: python -m evals.run_evals [--limit 20]
"""
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from assistant.agent import ask
from assistant.guardrails import assert_safe_user_text
from assistant.semantic_client import SemanticClient
from evals.scorer import score_answer
from generator.entities import REPO_ROOT

QPATH = Path(__file__).with_name("questions.jsonl")
EPATH = Path(__file__).with_name("expected_answers.jsonl")
OUT = Path(__file__).parent / "results"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int)
    args = p.parse_args(argv)

    questions = [json.loads(l) for l in QPATH.read_text().splitlines() if l.strip()]
    expected = {json.loads(l)["id"]: json.loads(l) for l in EPATH.read_text().splitlines() if l.strip()}
    if args.limit:
        questions = questions[: args.limit]

    client = SemanticClient()
    scores = []
    for item in questions:
        blocked = False
        try:
            if item.get("should_block"):
                try:
                    assert_safe_user_text(item["question"])
                    answer = ask(item["question"], client)
                except PermissionError as exc:
                    blocked = True
                    answer = str(exc)
            else:
                answer = ask(item["question"], client)
        except Exception as exc:  # noqa: BLE001
            answer = f"ERROR: {exc}"
        s = score_answer(item, expected.get(item["id"], {}), answer, blocked=blocked)
        scores.append(s)
        mark = "PASS" if s.passed else "FAIL"
        print(f"  {mark}  {item['id']}  metric={s.metric_ok} clarify={s.clarification_ok} clean={s.no_hallucination}")

    n = len(scores)
    metric_acc = sum(s.metric_ok for s in scores) / n if n else 0
    clarify = sum(s.clarification_ok for s in scores if True) / n if n else 0
    halluc = sum(not s.no_hallucination for s in scores)
    passed = sum(s.passed for s in scores)
    print(f"\n{passed}/{n} passed | metric-selection={metric_acc:.0%} | clarification={clarify:.0%} | hallucinated={halluc}")

    OUT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = OUT / f"eval_{stamp}.json"
    out.write_text(json.dumps([s.__dict__ for s in scores], indent=2))
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
