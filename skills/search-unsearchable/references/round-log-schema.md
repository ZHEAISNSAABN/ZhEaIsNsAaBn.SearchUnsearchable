# Round log schema

Canonical contract for `round-log.jsonl`, the counted-diagnostic
artifact. One JSON object per line, appended as events happen by
`scripts/round_log.py`. Consumers and validators read this schema;
nobody invents their own field names. A real fixture lives at
`examples/round-log-sample.jsonl` in the repository.

## Canonical types

`type` is exactly one of three values:

| type | meaning | written by |
| --- | --- | --- |
| `query` | one search run | `round_log.py query "<exact query>"` |
| `page` | one page opened, blocked, or snippet-only | `round_log.py page <url>` |
| `event` | one backbone notification | `round_log.py event <kind> "<message>"` |

`kind` is a subfield, never the type:

| type | kind values |
| --- | --- |
| `query` | `text` (default), `image`, `chart` |
| `page` | no kind; outcome is `status` |
| `event` | `phase`, `gap`, `provisional`, `blocked`, `saturation`, `depth_offer`, `depth_override`, `note`, `category`, `relation`, `script`, `decision`, `presentation`, `attestation`, `sections_read`, `audience`, `human_summary` |

## Fields

Every event carries `seq`, `type`, `at`, and `depth`. Per type:

| field | type | meaning |
| --- | --- | --- |
| `seq` | all | integer, strictly increasing from 1, assigned on append |
| `at` | all | ISO 8601 timestamp, non-decreasing down the file |
| `depth` | all | recursion layer, integer from 1; above 4 needs a recorded `depth_override` event |
| `query` | query | exact query text searched |
| `words` | query | word count of `query`, computed on write; summary recomputes it from the text when present |
| `kind` | query, event | subfield values from the table above |
| `delegated` | query | true when a delegated worker ran the search |
| `url` | page | page URL |
| `status` | page | `opened`, `blocked`, or `snippet` |
| `retry_after` | page, event | Retry-After seconds when blocked, else 0 |
| `message` | event | plain-words event message |
| `category` | query, event | category the event belongs to, may be empty |
| `results` | query | result count returned by the executed search; execution evidence, required |
| `executed_at` | query | ISO 8601 time the search executed; execution evidence, required |
| `script` | event | bundled script name on a `script` event evidencing its run |
| `presentation_mode` | event | `native_picker` or `plain_fallback` on a `presentation` event |
| `fallback_reason` | event | why plain fallback was used; required with `plain_fallback` |
| `intake_gate` | query | `passed` when `query_intake.py --gate` ran before this host search; required |
| `skill_version` | event | loaded skill version on an `attestation` event |
| `expected_version` | event | expected latest version on an `attestation` event |
| `sections` | event | core section slugs read, on a `sections_read` event |
| `audience` | event | injected `human` or `ai_consumer`, on `attestation` or `audience` event |
| `conclusions_status` | event | weakest label `verified`/`supported`/`provisional`, on `human_summary` |
| `next_step` | event | next step and owner, on `human_summary` |

Example lines:

```json
{"type": "query", "query": "hairline types chart", "words": 3, "kind": "chart", "delegated": false, "category": "shape", "results": 9, "executed_at": "2026-12-23T12:44:49+00:00", "depth": 1, "at": "2026-12-23T12:44:49+00:00", "seq": 1}
{"type": "page", "url": "https://example.invalid/a", "status": "opened", "retry_after": 0.0, "depth": 1, "at": "2026-12-23T12:45:10+00:00", "seq": 2}
{"type": "event", "kind": "gap", "message": "page blocked, re-open queued", "category": "shape", "retry_after": 120.0, "depth": 1, "at": "2026-12-23T12:45:40+00:00", "seq": 3}
```

## Aliases tolerated on read

Consumer logs written before this contract used `kind` as the type.
`summarize` (and therefore `summary` and `check`) normalizes these
instead of silently counting zero:

| written | normalized to |
| --- | --- |
| `kind: "text"` or `kind: "search"`, no canonical `type` | `type: "query"`, `kind: "text"` |
| `kind: "image"` or `kind: "chart"`, no canonical `type` | `type: "query"` with that kind |
| `kind: "page"` or `kind: "open"`, no canonical `type` | `type: "page"`; `open` implies `status: "opened"` when status is absent |
| `type: "text"` or `type: "search"` | `type: "query"` |
| `type: "open"` | `type: "page"`, status defaults to `opened` |
| bare event kind, e.g. `kind: "gap"` with no `type` | `type: "event"` |

Aliases are read tolerance for old logs, not a writing format. New
writers use the canonical types, normally by calling
`scripts/round_log.py` rather than hand-writing lines. A query event
with `words` but no `query` text still counts its words; a query
event with text has `words` recomputed from the text, so a stale or
hand-typed count cannot hide a stuffed query.

## Integrity rules validators rely on

- `seq` integer and strictly increasing; `at` present and
  non-decreasing. Violations land in `integrity_problems` and fail
  the `diagnostic_integrity` floor.
- `round_log.py check` exits 2 unless every compliance floor passes;
  `check --summary <file>` recomputes a claimed summary from the
  events and rejects hand-typed summaries.
- Execution evidence: every query event carries `results` and
  `executed_at`. Summary reports `logged_queries` versus
  `executed_queries`; missing evidence fails the
  `execution_evidence` floor. A log of intended searches passes
  nothing.
- Computed depth: `computed_depth` derives from category, page,
  and relation evidence (depth 2 needs 2 categories and 2 opened
  pages, depth 3 adds a third of each and 1 relation, depth 4
  needs 4, 4, and 2). `asserted_depth` above it sets
  `depth_provisional` and fails `computed_depth_evidence`.
- Batch-written detection: more than 5 query events within 1
  second, or page events within 0.2 seconds, sets `batch_written`,
  lands in `integrity_problems`, and fails `not_batch_written`.
  Log as events happen, sequentially.
- Required scripts: `required_scripts` (query_intake and round_log
  when queries run, extract_page when pages open, phonetic_orbit
  for orbit work, axis_pack_check for axis packs or full mode,
  provisional_ledger for provisional claims) versus
  `evidenced_scripts` from `script` events; `missing_scripts`
  makes `diagnostic_status` provisional and fails
  `required_scripts_evidence`.
- Attestation: an `attestation` event records loaded
  `skill_version` versus `expected_version`; missing, unparseable,
  or stale below expected fails `skill_version_attestation` and
  makes the diagnostic provisional.
- Intake evidence: every query carries `intake_gate: "passed"`
  (gate ran before the host search); missing fails
  `intake_gate_evidence`. Summary: `queries_with_intake_gate`,
  `intake_problems`.
- Sections read: a `sections_read` event lists core sections
  (`trigger_modes`, `presentation_contract`, `phase_0` to
  `phase_5`, `provisional_ledger`, `merged_intake_extraction`);
  unread core lands in `sections_unread`, fails
  `core_sections_read`, provisional.
- Presentation: picker is human-only. Human rounds: `decision`
  events need matching `presentation` events; mode
  `native_picker`, or `plain_fallback` with an explicit
  `fallback_reason`. AI consumer rounds: any presentation event
  fails; decisions travel as structured injected attributes.
  Violations fail `presentation_contract`.
- Audience and Phase 5: `audience` (`human` or `ai_consumer`) is
  an injected attribute declared on the attestation or an
  `audience` event; undeclared fails `human_conclusion`. Human
  rounds require a `human_summary` event (conclusions first,
  `conclusions_status` weakest label, provisional named in the
  first line when anything is provisional, `next_step` with
  owner); summary fields `audience`, `human_summary_present`,
  `conclusions_status`, `audience_problems`. AI consumer rounds
  require no human summary; structured fields are the deliverable.
- Failing fixtures: `examples/round-log-old-partial-failing.jsonl`
  (stale 2.3.0, partial sections, stuffed queries, no intake,
  missing query_intake/extract_page) and
  `examples/round-log-batched-failing.jsonl`
  (23 lines, 18 logged queries, 0 executed, typed depth 4,
  batched timestamps) must fail `check` with exit 2.
- Summary fields consumers may rely on: `searches`, `median_words`,
  `query_word_counts`, `stuffed_count`, `image_chart_searches`,
  `delegated_searches`, `pages_opened`, `pages_blocked`,
  `snippet_only`, `elapsed_seconds`, `max_depth_reached`,
  `depth_overrides`, `compliance_floors`, `all_floors_pass`, plus
  the execution, depth, batch, script, presentation, attestation,
  intake, sections, and audience fields above.
