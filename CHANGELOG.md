# Changelog

SearchUnsearchable, a taxonomy-first search skill for AI agents.
Versions before public release; dates are when each version was adopted
in real research rounds.

## 2.5.4 (released 2026-12-29)

- A round that accepted depth 10 could still end its turn at depth 2:
  only the text said to continue. A new Stop hook sends it back with
  the categories still owed. It lets go when nothing is owed, when the
  tree has not changed since the last attempt to stop, or when the
  user interrupts.
- With depth 6 accepted, layer 5 was refused with the depth warning
  again. The accepted depth now covers every layer up to it.
- The warning gives a worked size for the depth asked for. Lowering a
  declared depth needs `--reason`.
- An offer of more depth is for going past the declared depth, never
  for stopping short of it.

## 2.5.3 (released 2026-12-29)

- WebFetch can report a failed page as ordinary text, "Not fetched:
  ...", with no error flag. The recorder logged that as an opened page.
  It is now `blocked` with reason `not_fetched`. Notices inside content
  blocks are read too. Logs already recorded are not changed.

## 2.5.2 (released 2026-12-29)

- Depth 1 has to be earned: every main category needs its own search
  and opened page. A round with none finished scores 0 and fails,
  where it had passed as depth 1. A full round must log categories.
  Rounds attested before 2.5.2 keep their result.
- `event covered_elsewhere` names a category read in another round or
  on another category's page. It stays owed, so skipped work no longer
  has to be filed as out of scope.

## 2.5.1 (released 2026-12-29)

- The recorder logged a redirect notice or an empty response as an
  opened page, so it could count as evidence for a category. Both are
  now `blocked`, with a `reason`; the redirect target counts when it is
  opened itself. Logs already recorded are not changed.
- SKILL.md says a target depth above 4 needs `--override` on the mode
  line itself.

## 2.5.0 (released 2026-12-29)

- Depth now means subcategories of the category above, for every
  category. A real round of ten side-by-side topics, numbered 1 to 10,
  had passed as depth 10; it now scores 1 and fails.
- `event category "<sub>" --parent "<category>"` builds the tree and
  sets the layer. `--target-depth` on the mode event declares the
  depth. `event out_of_scope` closes a category by name.
- The summary reports `category_tree`, `deepest_branch`,
  `depth_result`, and `depth_open_branches`. Relations add no depth.
- Pages carry the category they were opened for, from the recorder too.
- `round_log.py` writes to `SEARCH_UNSEARCHABLE_ROUND_LOG` when set, as
  the hooks do, and says so when a mode lands in a file the hooks do
  not watch.
- Behaviour change: a round attested as 2.5.0 or later must log its
  categories to claim any depth above 1. Older logs keep their result.

## 2.4.1 (released 2026-12-29)

- Typed query copies beside signed recorder queries no longer inflate
  the diagnostic: searches and executed counts are the signed recorder
  count, duplicates are named in `duplicate_query_problems`, fail
  `no_typed_duplicate_queries`, and make the round provisional. The
  query CLI and log-as-you-go wrapper refuse typed appends once signed
  recorder queries exist.

## 2.4.0 (released 2026-12-28)

- Loading the skill arms the hooks for that session, by the Skill tool
  or the typed slash command. WebSearch is then denied until a mode is
  declared, and the denial prints the exact command.
- New `mode` event: skip, light, or full. The latest wins, and going
  lighter needs `--reason`. The summary reports it; logs without one
  read `undeclared` and keep their result. Skip is never evidenced.
- An armed session ignores a log left by another chat, and keeps its
  round when the working folder changes.
- Sessions that never loaded the skill behave as in 2.3.9.
- Not yet run in a live Claude Code session.

## 2.3.9 (released 2026-12-28)

- Hooks registered for plugin installs in `hooks/hooks.json`, active
  only during a round. The recorder signs events, runs the intake gate
  itself, marks failed fetches blocked, and stamps the declared layer
  and category. Hook mode rejects unsigned searches and host pages.
- Computed depth needs an executed query at every layer, and counts
  distinct categories, pages, and relations.
- One stuffed-query rule for gate, hooks, round log, and
  `diagnostic.py`; tokens are Unicode, so Arabic queries are seen.
  `--validate` rejects a part that is still stuffed.
- `extract_page.py`: lowercase headers, connection pinned to the
  checked address, robots.txt fails closed and follows redirects,
  charset detection, non-text and bot-check pages are gaps.
- Behaviour change: `provisional_ledger.py check` exits 2 when the
  ledger is missing (`--allow-missing` to pass) and reports `no_match`
  when open entries match no term. Undated entries are always due.
- `verify_copy.py` ships in the bundle; tagged releases publish the
  zip with its SHA-256.
- Adapters copy the whole skill folder. README states its evidence and
  limits, and its sample round is tested. Golden case 17 relabelled.
- Stacked blocker fixes: hooks run through the skill's
  `scripts/hooks/run_hook.sh` launcher, which probes `python3`,
  `python`, then `py -3`, skipping the Microsoft Store placeholder
  (Windows without a real `python3` still records, with Git Bash;
  no working interpreter fails loudly and the round stays
  provisional). `.gitattributes` pins shell scripts to LF so a
  CRLF checkout cannot make the gate deny every search. Migration packet for the three
  breaking changes, signature limits, and the promotion/store-pin
  checklist: `docs/migration-2.3.9.md`.

## 2.3.8 (released 2026-12-26)

- Fix slice from depth-8/10 consumer rounds: computed depth scales
  past 4 (depth N needs N categories, N pages, N-2 relations);
  asserted depth above 4 passes with recorded depth_override and
  scaled evidence, fails provisional without it; depth-8/10
  fixtures both ways. Branch logs inherit parent attestation,
  sections, presentation, and audience via --parent-log or a
  parent_log field; branch alone named provisional. Vocabulary
  orbit documented as changed-words expansion and no longer
  demands phonetic_orbit, which is name work only. Page/query CLI
  flag errors fail loud before writing; log_as_you_go.py wrapper
  stamps branch evidence at execution time, no backdating, hook
  recorder preferred where the host supports hooks. README visitor
  explanation: one-sentence problem, Mermaid how-it-works and
  depth-tree diagrams, before/after example, diagnostic example.

## 2.3.7 (unreleased)

- Hook slice: PreToolUse query gate, PostToolUse recorder, browser_load, typed rejection hook mode, floors block contract.

## 2.3.6 (released 2026-12-24)

- Enforcement slice: round_log generates one invocation_id per log
  file on first append, inherited by every event, never typed
  (logo validator batching key; passing fixture
  examples/round-log-logo-invocation-passing.jsonl); page method
  host_fetch counts as labelled page evidence at supported
  ceiling without requiring extract_page; uniform-spacing dodge
  detection (five or more near-identical short query gaps) fails
  not_batch_written; attestation enforcement label none|hook,
  undeclared fails, none stays provisional; human_summary_opt_out
  event records an explicit human decline of the Phase 5 summary.

## 2.3.5 (2026-12-23)

- Phase 5 human conclusion: audience mode injected attribute
  (human versus ai_consumer); human rounds end summary-first with
  status-labelled conclusions, provisional first line, next step
  and owner, full evidence layer attached; interactive picker
  only for human decisions, AI consumers receive structured
  fields and no picker; round log summary audience,
  human_summary_present, conclusions_status; human_conclusion
  floor requires the summary event for human rounds.

## 2.3.4 (2026-12-23)

- Attestation slice: round log skill version attestation event
  (loaded versus expected, stale or missing provisional), intake
  gate evidence required per query, core sections-read event with
  unread core provisional, summary fields and floors for all
  three, failing old-partial fixture
  examples/round-log-old-partial-failing.jsonl.

## 2.3.3 (2026-12-23)

- Execution-evidence slice: query events require results count and
  executed_at or the execution_evidence floor fails (logged versus
  executed queries in summary); depth computed from category, page,
  and relation evidence with asserted-above-computed provisional;
  batch-written log detection (more than 5 queries in 1s, page
  events within 0.2s); required-scripts evidence with
  missing_scripts provisional consequence; presentation contract
  (native picker required, plain fallback named with reason,
  presentation mode event); failing 23-line batched fixture
  examples/round-log-batched-failing.jsonl.

## 2.3.2 (2026-12-23)

- Round log schema contract: references/round-log-schema.md fixes
  canonical type query/page/event with kind as subfield and the
  seq/at/query/words/url/status/depth fields; query events carry
  computed words; summarize normalizes consumer aliases kind
  text/search to query and kind page/open to page instead of
  counting zero; examples/round-log-sample.jsonl real fixture.

## 2.3.1 (2026-12-23)

- Enforcement slice: round log per-query word counts, median
  ceiling 6 floor, sequenced timestamp-ordered diagnostic
  integrity with claimed-summary recomputation
  (`check --summary` rejects hand-typed summaries), axis pack
  depth floor 4 with `axis_pack_check.py`, intake `--gate`
  pre-search exit 2 on stuffed queries.

## 2.3.0 (2026-12-23)

- Store release: plugin manifest, marketplace install, allowed-tools string frontmatter.

- Backlog 6 extraction ladder: structured-data JSON-LD/microdata
  rung with visible-text-wins conflict rule, archive fallback
  named in thin gaps, PDF rung documented next, OCR/renderer
  parked trigger unchanged.
- Backlog 2/3/5/7: second-labeller blind calibration (stuffed
  agreement 17/18, needs-model 15/18, adjudications recorded);
  distribution channel decision matrix, bundle plus public fetch
  primary, marketplace/directory on trigger, no signup; 429
  recovery discipline in references/rate-limits.md with
  retry_after recorded in round log; trigger-eval harness
  scripts/trigger_eval.py over labelled examples/trigger-cases.json.

- Public-readiness fixes 3-5: enforcement floors in bundle
  (`round_log.py check` exits 2 unless floors pass, verified from
  the unzipped bundle in tests; README diagnostic-or-provisional
  rule); security verification (extract_page flags
  exfiltration_sinks: page-planted markdown images/links,
  cross-host images, data-carrying query parameters, render
  do_not_render_live; stdout/stderr never echo environment
  secrets; injection variants in alt/link/metadata fenced;
  update lifecycle verify-then-repin in references/security.md);
  calibration (references/calibration.md label protocol,
  inter-rater ceiling honestly unknown,
  docs/calibration-2026-12-23.md sweep record 18/18 detection
  best floor 0.6, docs/provisional-ledger.json prov-001/002
  supported and re-dated, prov-003 cleared as user policy).

- Public-readiness fixes 1+2: clean-install evidence run
  (docs/clean-install-evidence-2026-12-23.md) found and fixed a
  relative-path failure in extract_page local-file mode;
  scripts/package_bundle.py builds a deterministic versioned bundle
  zip with IDENTITY.json stamp (origin, version, content hash) and
  hash verification for embedding consumers.

- Depth 1-8 gap fixes: soft depth cap (warn once above 4, user
  go-ahead runs requested depth in one round, `depth_override`
  event, `--override` in round log); trigger modes skip/light/full
  with compliance floors computed in round log summary; delegation
  brief checklist; identity stamp (origin/version/content hash)
  with distribution, stale-copy, tombstone, and Dev/UAT/Prod
  semver mapping in references/distribution.md; calibration
  harness scripts/calibrate.py (repository harness) over labelled
  examples/golden-intake.json sweeping intake confidence with
  false pass/fail counts; security verification: injection fencing
  labels extracted page text untrusted, redirect hops re-validate
  robots and host, query privacy scrub, write containment to
  declared .json/.jsonl file types, references/security.md;
  saturation object declaration (code/meaning/theoretical) and
  protocol lock amendment log template
  references/protocol-lock.md.

- Depth parameter: recursion layers 1 to 4, default 2 knowledge
  and 1 tool/production, saturation stop, per-layer caps,
  sequential opens, offer-more-depth rule at the coverage gate,
  depth above 4 under soft cap warning plus recorded user
  go-ahead (superseded hard refusal, same release).
  `references/depth.md` with labelled hairline depth 2 replay.
- Async backbone reporting: immediate notifications at phase
  boundaries and gap/provisional/blocked/saturation events,
  recorded as round log events; `round_log.py tail --follow`
  prints events as appended. Push depends on host runtime.
- Round log depth field on query/page/event, summary reports
  max depth reached, events by depth, saturation stops.

- Provisional ledger: bundled `provisional_ledger.py` (standard
  library only) records every provisional claim with value, source
  URL, owner, clear condition, and due date in a JSON ledger
  (default `./provisional-ledger.json`). `due` lists the re-open
  queue, `clear` marks an entry cleared after its source is
  re-opened, and `check` is the spend gate: it exits nonzero with a
  warning listing matching provisional entries before a money
  decision. Skill frontmatter now declares file_write for the
  ledger and round log files.
- Diagnostic capture: bundled `round_log.py` appends timestamped
  query and page events to JSONL during the round; `summary`
  computes searches, median query words, stuffed-query count, pages
  opened, and elapsed time from the recorded timestamps, so the
  counted diagnostic is computed, not reconstructed.
- Phase 0 axis packs: `references/axis-packs.md` with tool adoption
  (licence, hosting, weight, automation and API, pricing), hardware
  and precision, jurisdiction/language/platform, and appearance
  packs, each with relations to verify, plus a cross-axis
  interaction prompt run against the Phase 0 map.
- Dropped the Crawl4AI rendered layer 2026-12-22 after library,
  home-network server, and real-data comparative trials added no
  accurate facts beyond Trafilatura; home stack removed.
  Trafilatura is the declared main path in requirements.txt,
  stdlib fallback is the safety net, JavaScript-built and blocked
  pages are named gaps. Trial history kept in
  docs/extraction-trial-2026-12-22.md.

- Real-data comparative trial 2026-12-22: Crawl4AI added no
  accurate facts beyond Trafilatura on 4 stubborn consumer
  pages; drop recommendation for the rendered layer.

- Crawl4AI home-network server trial 2026-12-22: Docker stack
  verified through Tailscale, Reddit partial rescue 0 to 95
  words, Maps and Amazon not rescued; keep optional, Trafilatura
  stays main path.

- Crawl4AI library trial 2026-12-22: install measured (about
  64 packages, Chromium 131.6 MiB download, 722 MB cache), library
  path verified on a local JavaScript page (0 to 154 words), public
  pages blocked by sandbox egress proxy; keep optional.
- Extraction trial 2026-12-22: 22 real pages, fallback ok 14 of 22,
  chart image recall complete, Trafilatura rescued both fallback
  failures; gate passes with fix-first list in
  docs/extraction-trial-2026-12-22.md.

- Merged intake pipeline: bundled `query_intake.py` detects stuffed
  consumer queries deterministically, accounts for every token
  (coverage 1.0 or refused), splits against parent Phase 0 axes, and
  routes low-confidence queries to model decomposition under a
  constrained schema validated by the same script. Parts inherit the
  parent map (Phase 0-lite), search short queries, extract opened
  pages through `extract_page.py`, and merge at the parent coverage
  gate. Replay on the five verbatim stuffed queries on record:
  detection 5 of 5, coverage 1.0, all cold-start queries routed to
  the model by design. Confidence thresholds authored, not yet
  calibrated; no live model decomposition validated in a real round
  yet.
- Page extraction layer: bundled `extract_page.py` with Trafilatura
  core extraction and a standard-library fallback that never
  hard-fails, deterministic image ranking with figure captions and
  provenance, robots and private-address safety, and an optional
  self-hosted Crawl4AI rendered layer for JavaScript-built pages,
  detected silently and never auto-installed. No managed extraction
  API; blocked, PDF, and OCR-needing pages are named gaps. Trial
  gate pending: Crawl4AI paths and a 20-page real-page trial are not
  yet verified.

## 2.2: 2026-12-21

- Budget modes: knowledge/evidence search has no token cap that may
  truncate coverage; production and tool/model adoption are
  budget-limited, and budget never upgrades provisional knowledge.
- Status-carrying claims with a spec-lock hard gate: provisional,
  snippet-only, or blocked claims cannot become defaults, tests, hard
  gates, or locked specs; status survives handoffs or downgrades to
  unknown.
- Forbidden inferences and negative cases named in Phase 0.
- Multi-tag context facets instead of single-tag truth.
- Tool search for every owner, with deterministic tool first, semi-AI
  second, fully AI last.
- Forgotten-checks list in Phase 0 and the coverage gate: missing
  roles, continuity, independent verification, provenance records,
  accessibility, rights, reproducibility, evaluation method, freshness
  triggers.
- Diagnostic additions: budget mode, snippet-only and blocked counts,
  status-loss incidents, tool classes searched, licence blockers.

## 2.1: 2026-12-20

- Standard counted performance diagnostic at the end of every research
  round, same fields every time, "not recorded" instead of estimates,
  no composite score.
- Provisional-number count reported at spec-lock, before lock.
- Workers return diagnostic counts with their query lists.
- Born from a three-era comparison that came back partial because the
  eras were instrumented differently.

## 2.0: 2026-12-20

- Phase 0 pre-search orientation added: decision, vocabulary map, who
  classifies the domain, neighboring systems, relations to verify,
  inclusion and exclusion bounds, fixed budget with a stop rule.
- Relations verification became its own phase, planned from the Phase 0
  map instead of improvised after a blueprint.
- Citation chaining, negative or failure search per system, source
  appraisal with deduplication, same extraction fields per category,
  contradiction causes, certainty labels, loop-back rule, provenance
  and freshness in the report.
- Gap-checked against research-method categories: scoping, question
  formulation, vocabulary mapping, source selection, eligibility,
  screening, appraisal, extraction, synthesis, certainty, reporting,
  updating. Full systematic-review machinery deliberately left out and
  named in the skill.

## 1.0: 2026-12-20

- First version, born from a measured failure: 57 keyword-stuffed
  single-case searches, 0 pages opened, no taxonomy queries until
  category charts were supplied by hand, while one short chart query
  returned the full taxonomy on the first page.
- Enumerate categories first with short queries, separate independent
  axes, one focused query per category, open pages not snippets,
  image and chart search for visual topics, coverage gate before any
  brief, one worker per category returning queries run and pages
  opened.
