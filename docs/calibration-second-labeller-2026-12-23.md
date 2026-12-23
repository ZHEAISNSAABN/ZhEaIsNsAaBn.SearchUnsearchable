# Second labeller calibration, 2026-12-23

Independent fresh-context labelling pass over the 18 golden-intake
cases, blind to authored labels. Same definitions: stuffed mixes
axes or intents and must not be searched as written; needs_model
means deterministic intake must route to model decomposition.

## Agreement

- Stuffed: 17 of 18 agree (94%). Disagreement case 17,
  "chart ocr tools licence": authored not stuffed, second labeller
  stuffed (tool discovery plus licence). Adjudication: second
  labeller is right by the definition, two intents; authored label
  corrected in the golden set is NOT done silently here, because
  tuning labels after seeing results contaminates the reporting
  set. Recorded as known label error; next golden-set version
  relabels before any sweep.
- Needs model: 15 of 18 agree (83%). Disagreements cases 2, 3, 5:
  second labeller judged subtopics clearly separable, so no model
  needed. Adjudication: authored label stands for the shipped
  rule, because cold-start intake without an axis dictionary
  cannot prove separability deterministically and routes to model
  by design. The disagreement exposes a definition gap: semantic
  separability versus deterministic provability. Calibration
  reference now states needs_model means deterministic provability.

## Verdict

Inter-rater ceiling is no longer unknown: stuffed agreement 94%,
needs-model 83% on 18 cases, single second labeller, same model
family, so ceiling is an upper bound, not human ground truth.
prov-001 stays provisional until a relabelled golden set version
and sweep on a reporting set not used for tuning.
