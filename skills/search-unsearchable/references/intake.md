# Query intake: the merged anti-stuffed-query and extraction pipeline

Consumer queries arrive stuffed: many keywords, several axes, mixed
intents in one string. Telling consumers not to stuff does not work.
This gate repairs the query instead of rejecting it, then feeds the
repaired parts into the same extraction path used for opened pages.
One pipeline, two halves: intake decides what to search, extraction
decides what an opened page actually says.

## The pipeline

1. **Intake.** Run `scripts/query_intake.py "<consumer query>"` with
   `--axes "axis1,axis2"` when a parent Phase 0 axis dictionary exists
   and `--topic "<parent topic>"` when known.
2. **Route.** `status: ok` means the deterministic split is trustworthy.
   `status: needs_model` means the script refuses to guess: hand the
   emitted `model_packet` to the AI model, which decomposes under the
   schema below, then validate its JSON with
   `query_intake.py --validate <file.json>`. Unvalidated model output
   never drives research.
3. **Parent Phase 0 first.** Before parts split into work, the parent
   topic gets its Phase 0 map: decision, vocabulary, classifiers,
   neighboring systems, relations to verify, inclusion and exclusion.
   Relations live in the parent map, never inside a part.
4. **Parts inherit.** Each part (cap 3 to 5, explosion guard) runs
   Phase 0-lite: it inherits the parent map and runs categorize, deep
   search, and verify for its axis or intent only. A part graduates to
   its own full Phase 0 only when it turns out to be its own
   classification system. That is the loop-back rule, not a default.
5. **Short queries per part.** Search the part's `short_queries`
   (for example `<part> types chart`, `<part> categories`), never the
   original stuffed string.
6. **Extraction.** Opened pages go through `scripts/extract_page.py`
   (Trafilatura main path, stdlib fallback; see
   `references/extraction.md`). Open pages sequentially, not in a
   parallel burst: rate-limited (HTTP 429) pages become named gaps in
   the coverage report, never snippet-only claims dressed as findings.
7. **Parent coverage gate.** Parts merge at the parent. Categories
   found versus covered versus deliberately left out, relations
   verified at the parent, provisional residue named with its re-open
   need. The counted diagnostic records the original stuffed query,
   the split, and which layer produced it.

## Deterministic layer contract

`query_intake.py` is standard library only: no network, no installs.

- Stuffed detection: 8 or more content words, or two or more intent
  groups (acquire, licence, requirements, compare, research, design).
  The gate, the hooks, and the round log all call this one rule.
  Tokens are Unicode; stopwords and intent words are English only.
- Stopwords are dropped with a recorded reason. Every original token
  is accounted for in a part or in `dropped`; `token_coverage` must be
  1.0. A token is never silently dropped.
- Chunking splits on intent markers and conjunctions, and matches
  chunks against the parent axis dictionary when supplied.
- Confidence carries reasons. Penalties: no parent axis dictionary,
  only one part found, more than 5 parts, unmatched parts, a part
  still holding more than 5 tokens. Below 0.6 on a stuffed query the
  status is `needs_model`: deterministic garbage routes to the model,
  it never becomes a confident split.
- Output JSON: `original`, `topic`, `stuffed`, `confidence`,
  `reasons`, `parts[{text, axis, tokens, short_queries}]`,
  `dropped[{token, reason}]`, `token_coverage`, `status`, and
  `model_packet` when routed.

## Model decomposition schema

The model decomposes into axes and intents, not keyword chunks:

- Cap 3 to 5 parts. Each part names its axis or intent and stays tied
  to the parent topic.
- Every original token appears in exactly one part's `tokens` list or
  in `dropped` with a reason. Token accounting is the
  anti-hallucination gate.
- No invented parts, no invented tokens beyond the original query and
  parent topic words.
- Return JSON only: `{original, topic, parts[{text, axis, tokens}],
  dropped[{token, reason}]}`.

Validation (`--validate`) rejects: part count outside 1 to 5, a single
part for a stuffed query, a part with 8 or more content words, lost or
duplicated tokens, dropped tokens without reasons, part labels using
tokens outside the original plus topic. A rejected decomposition goes
back to the model with the error list, or the query is reported as an
intake gap. It is never repaired silently.

## Replay on real stuffed queries, 2026-12-22

The five verbatim stuffed queries on record (three HumanPipe hairline
queries from 2026-12-20, two HumanPipe tools InstaMAT queries). The
other HumanPipe stuffed queries were counted (14 in one round) but not
recorded verbatim, so they are not replayed and not invented here.
Run with `--topic "authentic face"`, no axis dictionary, which is the
honest cold-start case:

| Query | Stuffed | Confidence | Coverage | Status | Deterministic parts |
| --- | --- | --- | --- | --- | --- |
| female hairline shape aesthetics age 40 trichology natural hairline design women | true | 0.4 | 1.0 | needs_model | female hairline shape / aesthetics age 40 trichology natural hairline / design women |
| natural female hairline characteristics temporal points widow peak baby hairs density research | true | 0.4 | 1.0 | needs_model | natural female hairline characteristics temporal points widow peak baby hairs density / research |
| facial proportions hairline forehead height women anthropometry trichion glabella | true | 0.1 | 1.0 | needs_model | one part, no split found |
| InstaMAT Pioneer free licence Abstract ID download system requirements Linux | true | 0.55 | 1.0 | needs_model | instamat pioneer / free licence abstract id / download system / requirements linux |
| InstaMAT Studio system requirements Windows GPU RAM docs.instamat.io | true | 0.55 | 1.0 | needs_model | instamat studio system / requirements windows / gpu ram docs.instamat.io |

Reading the replay honestly: detection is 5 of 5, token coverage is
1.0 on all five, and every cold-start stuffed query routes to the
model. That is the designed behavior, not a failure: without a parent
axis dictionary the deterministic chunks are keyword chunks, and
keyword chunks are what failed originally. The deterministic layer
earns its keep on detection, token accounting, stopword and intent
segmentation, and validation; semantic axis decomposition belongs to
the model under schema, or to the deterministic layer once a parent
Phase 0 supplies real axes to match against.

Untested remainder: no live model decomposition has been run through
`--validate` in a real round yet, confidence thresholds are authored,
not calibrated, and the extraction half still carries its own trial
gate, closed 2026-12-22: see docs/extraction-trial-2026-12-22.md).
