"""Trigger-eval harness: did an agent pick the labelled mode?

`--decisions FILE` scores modes a real agent declared with the skill
loaded: a JSON list of {"request", "mode"}. That is the evaluation.

Without it only a keyword baseline runs. The skill never uses those
keywords and they were written beside these cases, so its score says
nothing about whether the skill triggers correctly.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, cast

FULL_WORDS = ("design", "build", "taxonomy", "types", "specify", "choose",
              "budget", "publish", "public", "research", "scales", "production")
LIGHT_WORDS = ("check", "verify", "compare", "confirm whether", "still says")


def classify(request: str) -> str:
    """Keyword baseline: skip, light, or full."""
    text = request.lower()
    if any(word in text for word in FULL_WORDS):
        return "full"
    if any(word in text for word in LIGHT_WORDS):
        return "light"
    return "skip"


def evaluate(cases: list[dict[str, Any]],
             decisions: dict[str, str] | None = None) -> dict[str, Any]:
    """Score recorded agent decisions, or the baseline without them."""
    rows = []
    correct = 0
    for case in cases:
        request = str(case["request"])
        predicted = (classify(request) if decisions is None
                     else decisions.get(request, "not recorded"))
        ok = predicted == case["mode"]
        correct += int(ok)
        rows.append({"request": case["request"], "expected": case["mode"],
                     "predicted": predicted, "ok": ok})
    total = len(cases)
    return {"scored": ("keyword_baseline" if decisions is None
                       else "recorded_agent_decisions"),
            "total": total, "correct": correct,
            "accuracy": correct / total if total else 0.0, "rows": rows}


def main(argv: list[str] | None = None) -> int:
    """Run trigger evaluation over a cases file."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("cases", nargs="?", type=Path,
                        default=Path("examples/trigger-cases.json"))
    parser.add_argument("--decisions", type=Path, default=None,
                        help="JSON list of request/mode pairs an agent declared.")
    args = parser.parse_args(argv)
    data = cast("dict[str, Any]", json.loads(args.cases.read_text(encoding="utf-8")))
    decisions = None
    if args.decisions:
        recorded = json.loads(args.decisions.read_text(encoding="utf-8"))
        decisions = {str(row["request"]): str(row["mode"]) for row in recorded}
    result = evaluate(cast("list[dict[str, Any]]", data["cases"]), decisions)
    if decisions is None:
        print("keyword baseline only: pass --decisions to score the skill",
              file=sys.stderr)
    print(json.dumps(result, indent=2))
    return 0 if result["accuracy"] == 1.0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
