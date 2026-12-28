"""Calibration harness for SearchUnsearchable intake thresholds.

The intake confidence floor (0.6), the thin-page word limit (80), and
the depth soft cap (4) were authored choices with no denominator.
This harness runs the labelled golden set in
examples/golden-intake.json (repository harness,
not bundled in the shipped skill) through query_intake and sweeps the
confidence threshold, reporting false passes (predicted ok, label
needs model: a stuffed query slips through) and false fails
(predicted needs model, label ok: model cost spent needlessly) at
each threshold, so the floor is chosen from counts, not taste.

Honest limits: labels are authored, the one second labeller was the
same model family, golden set small. A sweep on this set bounds the threshold; it does
not prove it. Grow the set from real consumer queries, label before
tuning, and never tune on the same cases used to report.

Standard library only. No network.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

INTAKE_SCRIPT = (Path(__file__).resolve().parents[1] / "skills"
                 / "search-unsearchable" / "scripts" / "query_intake.py")
CONFIDENCE_FLOOR = 0.6  # mirrors query_intake.CONFIDENCE_FLOOR


def run_intake(query: str, axes: list[str],
               topic: str | None) -> dict[str, Any]:
    """Run the sibling intake CLI and parse its JSON verdict."""
    command = [sys.executable, str(INTAKE_SCRIPT), query]
    if axes:
        command += ["--axes", ",".join(axes)]
    if topic:
        command += ["--topic", topic]
    completed = subprocess.run(command, capture_output=True, text=True,
                               check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"query_intake failed: {completed.stderr}")
    return cast("dict[str, Any]", json.loads(completed.stdout))


def load_cases(path: Path) -> list[dict[str, Any]]:
    """Load labelled golden cases; each needs query/stuffed/needs_model."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    cases = payload.get("cases") if isinstance(payload, dict) else payload
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"{path} holds no cases list")
    for case in cases:
        for field in ("query", "stuffed", "needs_model"):
            if field not in case:
                raise ValueError(f"golden case missing {field}: {case!r}")
    return cases


def evaluate(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Run intake on every case, keeping label beside prediction inputs."""
    rows = []
    for case in cases:
        result = run_intake(str(case["query"]),
                            list(case.get("axes") or []),
                            case.get("topic"))
        rows.append({
            "query": case["query"],
            "label_stuffed": bool(case["stuffed"]),
            "label_needs_model": bool(case["needs_model"]),
            "predicted_stuffed": bool(result["stuffed"]),
            "confidence": float(result["confidence"]),
            "token_coverage": float(result["token_coverage"]),
            "status_at_default": result["status"],
        })
    return rows


def sweep(rows: list[dict[str, Any]],
          thresholds: list[float] | None = None) -> list[dict[str, Any]]:
    """False pass/fail counts per confidence threshold.

    Predicted needs_model when coverage is below 1.0, or the query is
    stuffed and confidence is below the threshold. False pass is the
    expensive error: a stuffed query searched as written.
    """
    steps = thresholds if thresholds is not None else [i / 20 for i in range(21)]
    table = []
    for threshold in steps:
        false_pass = false_fail = 0
        for row in rows:
            predicted = (row["token_coverage"] < 1.0 or (
                row["predicted_stuffed"] and row["confidence"] < threshold))
            if row["label_needs_model"] and not predicted:
                false_pass += 1
            if predicted and not row["label_needs_model"]:
                false_fail += 1
        table.append({"threshold": round(threshold, 2),
                      "false_pass": false_pass, "false_fail": false_fail})
    return table


def report(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Full calibration report: detection accuracy plus threshold sweep."""
    rows = evaluate(cases)
    stuffed_correct = sum(1 for r in rows
                          if r["predicted_stuffed"] == r["label_stuffed"])
    table = sweep(rows)
    best = min(table, key=lambda t: (t["false_pass"], t["false_fail"]))
    return {
        "cases": len(rows),
        "stuffed_detection": f"{stuffed_correct}/{len(rows)}",
        "default_floor": CONFIDENCE_FLOOR,
        "best_threshold_on_this_set": best,
        "sweep": table,
        "rows": rows,
        "limits": ("Authored labels, small set, second labeller from "
                   "the same model family. Bounds the floor; does not prove it."),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--golden", default="examples/golden-intake.json",
                        help="Labelled golden set JSON.")
    args = parser.parse_args(argv)
    try:
        cases = load_cases(Path(args.golden))
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"calibrate: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report(cases), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
