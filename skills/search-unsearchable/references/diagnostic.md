# Counted performance diagnostic

End every research round with this diagnostic, same fields every time,
so rounds and skill versions stay comparable. Any field not recorded
says "not recorded". Never estimate a count. No composite score: raw
counts only, because a single grade hides which failure returned.

## Fields

- Trigger mode (skip, light, full), budget mode, declared depth
  with soft-cap warning and go-ahead state, saturation object
  declared and reached, protocol lock and amendments.
- Compliance floors, pass or defect each: stuffed searched as
  written = 0; pages opened > 0 or every failure a named gap;
  provisional entering defaults, tests, or gates = 0; logged
  queries all executed with results and executed_at evidence;
  asserted depth supported by the computed category-tree
  depth; log not batch-written; required bundled scripts
  evidenced, missing named; decisions presented by native picker
  or named plain fallback; skill version attested and not stale
  below expected; intake gate evidenced on every query; core
  SKILL.md sections read, unread named; audience declared
  (human or ai_consumer injected attribute), human rounds ending
  in a Phase 5 human summary with conclusions_status weakest
  label, provisional first line when provisional, next step and
  owner, evidence layer attached, or an explicit recorded
  human_summary_opt_out; ai_consumer rounds structured
  fields only, no picker; one generated invocation_id on every
  event; enforcement declared none or hook, none provisional;
  page method labelled, host_fetch pages supported ceiling
  without extract_page; no uniform-spacing sleep dodge. Round log summary
  computes these; any miss makes the diagnostic provisional.
- Searches run, root versus delegated.
- Median query length in words.
- Stuffed-query count: queries with eight or more keywords.
- Image or chart searches run.
- Pages opened versus snippet-only claims.
- Snippet-only claim count and blocked-page count, by cause where known
  (rate limit, paywall, login wall, failed open).
- Categories and axes found.
- Relations named in Phase 0 versus discovered after the blueprint.
- Coverage list present or absent; certainty or status labels present
  or absent.
- User interventions needed to expose a miss.
- Defects that reached a blueprint or render instead of being caught in
  research.
- Worker count and elapsed time, each with its exact referent.
- Provisional values entering code, tests, gates, or defaults: count.
- Status-loss incidents found in transfer.
- Forbidden-inference negative cases passed and failed.
- Multi-tag facets assigned and tag-vocabulary gaps.
- Tool classes searched: deterministic, semi-AI, fully AI,
  build-our-own, manual.
- Licence or automation blockers found.
- Missing-role or owner gaps found.
- Claims reclassified as authored choice, house rule, or
  implementation-only.

Workers return their own counts with their query lists: text searches,
image or chart searches, pages opened, failures or blocked sources
flagged.

## Provisional-at-spec-lock rule

At spec-lock, report the provisional-number count: how many provisional
numbers are being locked without re-opening their source or validating
them. The count entering defaults, tests, or gates must be zero,
unless each value is explicitly reclassified as authored choice or
implementation-only with approver and scope. A provisional number that
quietly becomes a locked spec is this protocol failing at its own
gate, so the count is reported before lock, not discovered after.
Reporting a nonzero unclassified count does not pass the gate; it
blocks the lock.

## Counting queries mechanically

Capture the round as it runs with the bundled
`scripts/round_log.py`: one `query` event per search and one `page`
event per page opened, blocked, or snippet-only, each timestamped in
a JSONL log. `round_log.py summary` computes searches (logged versus executed),
median query words, stuffed-query count, pages opened, computed
depth, batch-written and uniform-spacing state, missing required
scripts, presentation modes, audience, human_summary_present,
human_summary_opt_out, conclusions_status, invocation_id,
enforcement, host_fetch_pages, page_evidence_ceiling, and
elapsed time from the recorded timestamps. Any missing
execution or script evidence, asserted depth above computed depth,
or batch-written log makes the diagnostic provisional, stated in
`diagnostic_status`. The event schema is the contract in
`references/round-log-schema.md`: canonical `type` query/page/event,
`kind` as subfield, fields seq/at/query/words/url/status/depth;
old consumer aliases (kind text/search, kind page/open) are
normalized on read. Counts reconstructed after the round are
estimates; counts from the log are the diagnostic.

`scripts/diagnostic.py` in this repository still counts a plain query
list file (one query per line) for rounds recorded that way. Use one
of them so median and stuffed counts are counted, not eyeballed.

## Depth, branch, and orbit floors (2.3.8)

Computed depth comes from the category tree (`references/depth.md`);
report `depth_result` and every entry in `depth_open_branches`. Asserted depth above 4 needs the
recorded `depth_override` plus scaled evidence, else provisional.
Branch diagnostics inherit parent attestation, sections,
presentation, and audience via `--parent-log`; branch alone is
named provisional in `parent_log_problems`. Vocabulary orbit
(changed words, same topic) is recorded as a `vocabulary_orbit`
event and does not require `phonetic_orbit`; phonetic orbit is
name-collision work only. Batch-written branch logs, uniform
spacing included, fail `not_batch_written`; record through the
recorder hook or `log_as_you_go.py` as events happen.

## Mode (2.4.0)

Report `mode` from the summary: skip, light, full, or undeclared for
logs older than 2.4.0. A skip round is never evidenced.

## Hook evidence (2.3.9)

Page methods: extract_page, host_fetch, browser_load (supported
ceiling, extract_page not required). A valid recorder signature
is required in enforcement hook mode; typed queries fail
hook_evidence_source and no_typed_duplicate_queries, summary signed_queries/typed_queries/duplicate_typed_queries/duplicate_query_problems/hook_evidence_problems; searches/executed count signed recorder queries only when typed duplicates are present,
browser_load_pages. PreToolUse query_gate_hook denies stuffed
before search; PostToolUse recorder_hook writes counts from tool
responses. Floors block delivery: all_floors_pass false blocks
consumer delivery unless failed floors accepted by name on record.
