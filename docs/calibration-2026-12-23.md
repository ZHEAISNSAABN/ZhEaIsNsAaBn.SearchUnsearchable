# Calibration record 2026-12-23

Run: `python3 scripts/calibrate.py` over
`examples/golden-intake.json`, 18 labelled cases seeded
from real consumer queries plus controls. Protocol:
`skills/search-unsearchable/references/calibration.md`.

- Stuffed detection: 18/18.
- Default floor: 0.6.
- Best threshold on this set: 0.6
  (false pass 0,
  false fail 1, the
  authored borderline two-intent case).
- Limits: Authored labels, small set, inter-rater ceiling unmeasured. Bounds the floor; does not prove it. Inter-rater ceiling unknown; single-author
  labels. This bounds the floor, it does not prove it.

| threshold | false pass | false fail |
| --- | --- | --- |
| 0.00 | 7 | 0 |
| 0.05 | 7 | 0 |
| 0.10 | 7 | 0 |
| 0.15 | 5 | 0 |
| 0.20 | 5 | 0 |
| 0.25 | 5 | 0 |
| 0.30 | 5 | 0 |
| 0.35 | 5 | 0 |
| 0.40 | 5 | 0 |
| 0.45 | 2 | 0 |
| 0.50 | 2 | 0 |
| 0.55 | 2 | 0 |
| 0.60 | 0 | 1 |
| 0.65 | 0 | 1 |
| 0.70 | 0 | 1 |
| 0.75 | 0 | 1 |
| 0.80 | 0 | 1 |
| 0.85 | 0 | 1 |
| 0.90 | 0 | 1 |
| 0.95 | 0 | 1 |
| 1.00 | 0 | 1 |

Ledger disposition: prov-001 (0.6 floor) supported by this sweep,
kept provisional until second labeller; prov-002 (thin 80 words)
supported by 2026-12-22 extraction trial, re-dated; prov-003
(depth soft cap 4) is policy set by the user 2026-12-22, cleared
as a decision, not an empirical claim. Record:
`docs/provisional-ledger.json`.
