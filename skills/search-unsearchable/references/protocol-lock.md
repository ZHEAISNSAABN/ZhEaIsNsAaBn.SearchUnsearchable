# Protocol lock and amendment log template

Phase 0 produces a map; a locked protocol makes the map binding.
Lock before Phase 1 whenever the round feeds a decision, a spec, a
purchase, or a public claim. Lightweight rounds may lock a short
form: decision, mode, depth, saturation object, stop rule.

## Lock fields

- Decision and question the round must answer.
- Review type: scoping map, taxonomy enumeration, verification, or
  systematic-style answer. A scoping map must never be reported as
  a systematic answer.
- Written fresh for each round, with its main categories. A protocol
  left from an earlier round does not lock a new one.
- Budget mode, declared depth (soft cap 4; above it, the recorded
  user go-ahead and depth_override event), per-layer caps.
- Saturation object declared: code saturation (category list
  stable), meaning saturation (definitions and relations stable),
  or theoretical saturation (no new mechanism). Two identical
  enumeration lists prove code saturation only.
- Inclusion and exclusion bounds, axis pack used, relations to
  verify, forbidden inferences.
- Sources and classifiers in scope, languages and regions.
- Stop rule and coverage gate form.

## Amendment log

Every change after lock is an amendment, appended, never edited in:

| # | Date | Field changed | From | To | Reason | Knowledge state when changed |
|---|------|---------------|------|----|--------|------------------------------|
| 1 |      |               |      |    |        | before results / after seeing results |

Knowledge state matters: an amendment made after seeing results can
steer the answer, so it is named as such in the Phase 4 report.
Deviation classification: scope, depth, source, or stop-rule
deviation, each reported with its effect on coverage.

## Report duties

Phase 4 states lock present or absent, amendments count with any
after-results amendments named, saturation object actually reached,
and review type of the answer delivered.
