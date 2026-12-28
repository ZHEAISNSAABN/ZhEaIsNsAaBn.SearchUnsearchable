# Calibration and label protocol

Thresholds in this skill (intake confidence floor 0.6, thin-page
80 words, depth soft cap 4) started as authored choices. This file
is the protocol that turns them into measured ones, and states
what is still unknown.

## Label protocol

- A golden case is one real consumer query plus labels `stuffed`
  and `needs_model`, labelled before any tuning run that reports
  on it, with source and date recorded per case.
- `stuffed` means the query mixes axes or intents and must not be
  searched as written. `needs_model` means deterministic intake
  must route to model decomposition; a short two-intent query the
  deterministic splitter handles is stuffed but not needs_model.
- Borderline cases stay in the set labelled as authored
  borderline; they are the false-fail candidates, not noise to
  delete until the sweep looks clean.
- Never tune on the same cases used to report. Grow the set from
  real consumer queries, split tuning and reporting sets once the
  set is large enough, and record which set each number came from.
- False pass (stuffed query searched as written) is the expensive
  error; false fail (model cost spent needlessly) is the cheap
  one. Threshold choice weighs them in that order.

## Inter-rater agreement: one model labeller

One blind second pass (2026-12-23) agreed on `stuffed` for 17 of 18
cases and on `needs_model` for 15 of 18. That labeller was the same
model family as the author, so the figures are an upper bound, not
human ground truth. No person has labelled the set independently, and
the ledger entry stays provisional.

## Sweep record

`scripts/calibrate.py` (repository harness) sweeps the confidence
floor over `examples/golden-intake.json` and reports false pass
and false fail per threshold. Dated records live in
`docs/calibration-YYYY-MM-DD.md`; the latest is
`docs/calibration-2026-12-28.md` in the repository.
