"""Trigger-eval harness: does the mode classifier match labelled cases?

Deterministic rules mirror SKILL trigger modes: full for design,
build, taxonomy, money, public claim; light for bounded verify or
compare; skip for one known fact. Authored labels, bounds not proof.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, cast

FULL_WORDS = ("design", "build", "taxonomy", "types", "specify", "choose",
              "budget", "publish", "public", "research", "scales", "production")
LIGHT_WORDS = ("check", "verify", "compare", "confirm whether", "still says")


def classify(request: str) -> str:
    """Classify one request into skip, light, or full mode."""
    text = request.lower()
    if any(word in text for word in FULL_WORDS):
        return "full"
    if any(word in text for word in LIGHT_WORDS):
        return "light"
    return "skip"


def evaluate(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Score classifier against labelled cases."""
    rows = []
    correct = 0
    for case in cases:
        predicted = classify(str(case["request"]))
        ok = predicted == case["mode"]
        correct += int(ok)
        rows.append({"request": case["request"], "expected": case["mode"],
                     "predicted": predicted, "ok": ok})
    total = len(cases)
    return {"total": total, "correct": correct,
            "accuracy": correct / total if total else 0.0, "rows": rows}


def main(argv: list[str] | None = None) -> int:
    """Run trigger evaluation over a cases file."""
    args = argv if argv is not None else sys.argv[1:]
    path = Path(args[0]) if args else Path("examples/trigger-cases.json")
    data = cast("dict[str, Any]", json.loads(path.read_text(encoding="utf-8")))
    result = evaluate(cast("list[dict[str, Any]]", data["cases"]))
    print(json.dumps(result, indent=2))
    return 0 if result["accuracy"] == 1.0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
