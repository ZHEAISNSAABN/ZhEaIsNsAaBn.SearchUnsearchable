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
| `event` | `phase`, `gap`, `provisional`, `blocked`, `saturation`, `depth_offer`, `depth_override`, `note` |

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
| `category` | event | category the event belongs to, may be empty |

Example lines:

```json
{"type": "query", "query": "hairline types chart", "words": 3, "kind": "chart", "delegated": false, "depth": 1, "at": "2026-12-23T12:44:49+00:00", "seq": 1}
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
- Summary fields consumers may rely on: `searches`, `median_words`,
  `query_word_counts`, `stuffed_count`, `image_chart_searches`,
  `delegated_searches`, `pages_opened`, `pages_blocked`,
  `snippet_only`, `elapsed_seconds`, `max_depth_reached`,
  `depth_overrides`, `compliance_floors`, `all_floors_pass`.
