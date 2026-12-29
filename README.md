# SearchUnsearchable

**Your AI agent searches one stuffed query and misses whole
categories of the topic; SearchUnsearchable maps the categories
first, searches each one, opens the pages, and checks coverage
against a recorded log.**

A taxonomy-first search skill for AI agents. It orients before
searching, enumerates the category system with short queries,
deep-searches one category at a time opening pages, verifies
relations between categories, and ends with a coverage gate and a
counted diagnostic. If your agent has ever designed from one case
while a whole classification chart existed, this skill is the fix.

> Status: public, MIT licensed. Version 2.5.4; the
> marketplace pins the latest promoted release.

## How it works

```mermaid
flowchart LR
    A[Stuffed query<br/>or broad command] --> B[Intake gate<br/>decompose, never search as written]
    B --> C[Phase 0 map<br/>decision, vocabulary, relations]
    C --> D[Categorize<br/>'X types chart' short queries]
    D --> E[Deep search per category<br/>open pages, not snippets]
    E --> F[Verify relations<br/>confirmed, refuted, nuanced]
    F --> G{Coverage gate<br/>found vs covered vs left out}
    G -- gap or new system --> D
    G -- covered --> H[Human conclusion<br/>or AI structured fields]
    H --> I[Counted diagnostic<br/>floors pass or provisional]
```

Breadth first at the top, depth first inside each branch,
relations checked across branches. It is a graph, not a plain tree:

```mermaid
flowchart TD
    R[Topic root] --> C1[Category A]
    R --> C2[Category B]
    R --> C3[Category C]
    C1 --> A1[Depth 2: subcategories]
    A1 --> A2[Depth 3-4: evidence, relations]
    A2 --> A3[Depth 5-8: only with user go-ahead]
    A3 --> S1[Saturation leaf: no new types, stop]
    C2 --> B1[Depth 2: subcategories]
    B1 --> S2[Saturation leaf: stop]
    C3 --> D1[Depth 2: subcategories]
    A2 -. relation verified .-> B1
    B1 -. relation verified .-> D1
```

Depth means subcategories of the category above, for every category,
never more topics side by side: default 2 for knowledge
research, soft cap 4. Above 4 the skill warns once, and only the
user go-ahead runs deeper (8, 10) in one round, recorded as a
`depth_override`. In plugin installs a Stop hook then keeps the round
going until that depth is reached or search is blocked. Saturation stops a branch honestly: when a layer
adds no new named types, the branch is a leaf, whatever depth was
approved. A vocabulary orbit (same topic, changed words) often
finds more than another depth layer.

## Before and after

One real project, not a benchmark: see [Evidence and limits](#evidence-and-limits).

| | Normal agent search | SearchUnsearchable |
| --- | --- | --- |
| Query | `natural female hairline characteristics temporal points widow peak baby hairs density research` | `hairline types chart` |
| Result | Clinic pages about one case, no taxonomy | Full 12-type hairline taxonomy, first page |
| Pages opened | 0 of 57 searches, snippet synthesis | Pages opened per category, extraction fenced |
| Misses | Found by a human sending charts by hand | Named at the coverage gate, or provisional |


## The failure it was born from

Measured on a real project, before this protocol existed:

- **57 searches**, almost all long keyword-stuffed single-case queries
  of 8 to 13 keywords.
- **0 result pages opened.** Synthesis ran on snippets, which truncate
  lists and hide the categories at the end.
- **0 taxonomy queries**: nothing containing "types", "chart", or
  "categories": until a human supplied category chart images by hand.
- One short query, `hairline types chart`, returned the full
  12-category taxonomy on the first page. `hair type chart` returned
  the complete 1A-4C grid. `skin tone types undertone chart` returned
  depth and undertone as separate axes immediately.

The search tool was never broken. The questions were. A broad command
was translated into long queries about one case, so the category system
around that case never appeared.

Two later rounds show the progression. Under version 1 (categorize,
deep search, coverage gate), relations between variables were still
found only after a blueprint, when a human asked. Under version 2,
with a Phase 0 orientation map naming relations before deep search,
the same class of relation was caught before the blueprint. The miss
moved from "the human finds it", to "verification finds it", to "the
map names it first".

## The six phases

0. **Orient.** A pre-search map, never conclusions: the decision, the
   vocabulary, who classifies the domain, neighboring systems,
   relations to verify, forbidden inferences, inclusion and exclusion
   bounds, budget mode, and a fixed stop rule.
1. **Categorize.** Short enumeration queries ("X types chart",
   "X categories", "X classification"). Build the category list before
   searching any single case. Separate independent axes; never collapse
   an axis into one label or slider.
2. **Deep search.** One focused query per category, pages opened not
   snippets, chart and image search for visual topics, citation
   chaining, one negative or failure search per system, source
   appraisal with deduplication, same extraction fields per category.
3. **Verify relations.** Every Phase 0 relation checked confirmed,
   refuted, or nuanced. Contradictions resolved by naming their cause.
   Missing-categories pass. Loop back when a new system appears.
4. **Coverage gate and report.** Categories found versus covered versus
   deliberately left out, provenance, freshness, and the counted
   diagnostic. No coverage list, no spec, however many searches ran.
5. **Human conclusion.** When a person reads the result: plain
   conclusions first, each with its status label, evidence attached.

Plus two hard rules across all phases: every claim carries a status
(verified, supported, provisional, disputed, and so on) that survives
handoffs, and at spec-lock the provisional-number count entering
defaults, tests, or gates must be zero or explicitly reclassified.
A provisional number that quietly becomes a locked spec blocks the
lock.

Phase 0 starts from an axis pack when one fits, so the axis list does
not depend on memory: tool adoption (licence, hosting, weight,
automation and API, pricing), hardware and precision,
jurisdiction/language/platform, and appearance, each with relations
to verify and a cross-axis interaction prompt. See
[`references/axis-packs.md`](skills/search-unsearchable/references/axis-packs.md).

## Depth and backbone reporting

Depth recursion layers, default 2 for knowledge research, soft
cap 4: above it one plain warning, then the user go-ahead runs
the requested depth, for example 8, in a single round with a
recorded `depth_override` event. Saturation stop and per-layer
caps at every depth, sequential page opens. Trigger modes skip,
light, and full with compliance floors; identity stamp and
distribution rules in
[`references/distribution.md`](skills/search-unsearchable/references/distribution.md),
injection fencing and write containment in
[`references/security.md`](skills/search-unsearchable/references/security.md),
protocol lock in
[`references/protocol-lock.md`](skills/search-unsearchable/references/protocol-lock.md).
Intake calibration: `scripts/calibrate.py` (repository harness) sweeps the confidence
floor over the labelled golden set in `examples/golden-intake.json`
and reports false passes and false fails per threshold. Events are reported as they happen and logged;
`round_log.py tail --follow` watches a round live. See
[`references/depth.md`](skills/search-unsearchable/references/depth.md).

## Provisional ledger, spend gate, round log

Status in prose gets lost, so two bundled scripts carry the
bookkeeping, standard library only:

- `scripts/provisional_ledger.py` records every provisional claim the
  moment it is marked provisional: claim, value, source URL, owner,
  clear condition, due date. Its `due` list is the re-open queue,
  and its `check` command is the spend gate: before a purchase, seat,
  or subscription decision it exits nonzero when provisional entries
  match the decision's topic terms, or when there is no ledger to
  check. Open entries that match no term are listed, not hidden.
- `scripts/round_log.py` captures each query and page event with a
  timestamp as the round runs, so the counted diagnostic is computed
  from the record (searches, median query words, stuffed count,
  pages opened, elapsed time), never reconstructed from memory.

```bash
python3 skills/search-unsearchable/scripts/provisional_ledger.py add \
  --claim "Seat price is 40 per month" --value "40" \
  --source-url https://example.invalid/pricing --owner research \
  --clear-condition "Re-open the pricing page" --due-date 2026-12-29
python3 skills/search-unsearchable/scripts/provisional_ledger.py due
python3 skills/search-unsearchable/scripts/provisional_ledger.py check seat pricing
```

The smallest round that passes `check` without hooks. It still
prints `STILL PROVISIONAL`, because the agent typed the evidence:

<!-- sample-round -->
```bash
python3 skills/search-unsearchable/scripts/round_log.py event mode light
python3 skills/search-unsearchable/scripts/round_log.py event attestation "loaded" --skill-version 2.5.4 --audience human --enforcement none
python3 skills/search-unsearchable/scripts/round_log.py event sections_read "core" --sections trigger_modes,presentation_contract,phase_0,phase_1,phase_2,phase_3,phase_4,phase_5,provisional_ledger,merged_intake_extraction
python3 skills/search-unsearchable/scripts/query_intake.py "hairline types chart" --gate
python3 skills/search-unsearchable/scripts/round_log.py event script "query_intake gate ran" --script query_intake
python3 skills/search-unsearchable/scripts/round_log.py query "hairline types chart" --kind chart --category shape --results 9 --intake-gate passed
python3 skills/search-unsearchable/scripts/round_log.py page https://example.invalid/chart --category shape --method host_fetch
python3 skills/search-unsearchable/scripts/round_log.py event human_summary "Provisional: 12 hairline types listed." --conclusions-status provisional --next-step "user picks a type"
python3 skills/search-unsearchable/scripts/round_log.py check
```

## Install

### Install via marketplace

Add the ZhEaIsNsAaBn skills marketplace, then install the
`search-unsearchable` plugin:

```text
/plugin marketplace add ZHEAISNSAABN/ZhEaIsNsAaBn.Skills
/plugin install search-unsearchable@zheaisnsaabn
```

The plugin registers its hooks in [`hooks/hooks.json`](hooks/hooks.json).
Loading the skill, or typing its slash command, arms them for that
session: WebSearch is denied until you declare a mode, and the denial
prints the command. Sessions that never loaded the skill are left
alone unless a `round-log.jsonl` written in the last six hours is in
their folder. They run through the skill's `scripts/hooks/run_hook.sh` launcher,
which probes for a working Python interpreter (`python3`, then
`python`, then `py -3`; the Microsoft Store `python3` placeholder
is skipped), so Windows setups without a real `python3` still
record, provided Git Bash is installed: Claude Code runs shell
hooks in Git Bash on Windows and falls back to PowerShell without
it, where `sh` is usually unavailable and the hooks do not run.
Where no interpreter works, they record nothing and the round
stays provisional. Upgrading from 2.3.8 or earlier: three behaviour
changes affect consumers, see
[the 2.3.9 migration packet](docs/migration-2.3.9.md).

Then `pip install -r requirements.txt` from the installed plugin
for the Trafilatura extraction path; without it the bundled
standard-library fallback runs and says so.

### Manual install

The core protocol is tool-neutral:
[`skills/search-unsearchable/SKILL.md`](skills/search-unsearchable/SKILL.md).
It needs only web search and page reading; image or chart search helps
for visual topics. Platform notes, each under a minute:

- [Muse](adapters/muse.md)
- [Claude Code](adapters/claude-code.md)
- [Any other agent](adapters/generic-agent.md)

### Install from the distributable bundle

Consumers embedding the skill (for example BrandingMaker) should
not depend on a live clone. Each `v*` tag publishes the zip and its
SHA-256 on the GitHub releases page; download the tagged release
zip, or build the same bundle from a clone:

```bash
python3 scripts/package_bundle.py --out dist
python3 scripts/package_bundle.py --verify dist/search-unsearchable-<version>.zip
# without a clone, after comparing the zip's SHA-256 with the release and unzipping:
python3 search-unsearchable/scripts/verify_copy.py
```

The zip holds the skill folder, `requirements.txt`, `LICENSE`,
`NOTICE`, and `IDENTITY.json` (origin, version, content hash). The
bundled `SKILL.md` frontmatter carries the same hash. That hash shows
the copy is complete and unchanged; only the release SHA-256 says who
built it. Plugin and git installs carry no stamp: there, the commit is
the identity. Unzip into your skills directory, then
`pip install -r requirements.txt` inside it. Preflight for
embedding consumers: fetch the bundle once, verify the hash, pin
the version in your own manifest, and treat a missing or mismatched
stamp as provisional, never silently substitute a web search for
the skill. Evidence: [clean-install run](docs/clean-install-evidence-2026-12-23.md).

Then ask your agent to research something you will build from, and
check the output shape: Phase 0 map first, category list before single
cases, coverage gate and diagnostic at the end. The
[worked example](examples/hairline-taxonomy.md) shows the expected
shape on the hairline case.

## The counted diagnostic

**Diagnostic-or-provisional rule:** a round that cannot produce the
counted diagnostic artifact (`round_log.py summary`, floors checked
with `round_log.py check`, exit 2 on failure) is provisional as a
whole, however good its prose sounds. The bundle ships the checker;
embedding consumers run it from the unzipped bundle and attach the
summary, or label every claim from the round provisional. Five
consumer runs once claimed this skill while never executing it;
this rule is the mechanical answer.

Example diagnostic summary (trimmed):

```json
{
  "searches": 18, "median_words": 3, "stuffed_count": 0,
  "pages_opened": 12, "asserted_depth": 4, "computed_depth": 4,
  "categories_found": ["shape", "height", "maturity", "density"],
  "relations_verified": 3, "batch_written": false,
  "missing_scripts": [], "diagnostic_status": "evidenced",
  "all_floors_pass": true
}
```

A round that cannot show this shape, or shows a failed floor, is
labelled provisional in its first line, never rounded into a pass.

Every round ends with the same counted fields, so rounds and versions
stay comparable: searches root versus delegated, median query length,
stuffed-query count (eight or more keywords), image-chart searches,
pages opened versus snippet-only claims, categories and axes found,
relations named in Phase 0 versus discovered after the blueprint,
coverage and status labels present or absent, human interventions
needed to expose a miss, defects that reached a blueprint, worker count
and elapsed time. Unrecorded fields say "not recorded"; counts are
never estimated, and there is no composite score to hide behind. Full
field list: [`references/diagnostic.md`](skills/search-unsearchable/references/diagnostic.md).
`scripts/diagnostic.py` counts a query list mechanically.

## Repository layout

```text
skills/search-unsearchable/
  SKILL.md                  core protocol, tool-neutral
  references/axis-packs.md  Phase 0 axis packs and interaction prompt
  references/diagnostic.md  counted diagnostic and spec-lock rule
  references/extraction.md  page extraction and gap policy
  references/intake.md      merged anti-stuffed-query intake pipeline
  scripts/extract_page.py   page extractor, Trafilatura main path
  scripts/query_intake.py   stuffed-query detector, splitter, validator
  scripts/phonetic_orbit.py phonetic orbit expansion for existence search
  scripts/provisional_ledger.py provisional claims, re-open queue, spend gate
  scripts/round_log.py     timestamped query/page capture, diagnostic summary
  scripts/log_as_you_go.py branch evidence stamped at execution time
  scripts/axis_pack_check.py axis pack depth floor
  scripts/category_tree.py depth from categories and subcategories
  scripts/verify_copy.py   checks a bundle or unpacked copy
  scripts/hooks/           arm on load, search gate, recorder, finish the depth
hooks/hooks.json            registers those hooks for plugin installs
adapters/                   per-platform install and tool mapping
examples/                   worked examples
scripts/diagnostic.py       query-list counter, standard library only
scripts/package_bundle.py   versioned distributable bundle builder
tests/                      unit tests for the script
```

## Evidence and limits

What the claims above rest on, and what nobody has shown yet:

- **Better than normal search:** one before/after story from one
  project, plus one logged live round. There is no benchmark.
- **Coverage:** the log shows which searches ran and which categories
  were listed. It cannot show that a category nobody found is missing.
- **Hook evidence:** the recorder signs events with a key in
  `~/.search-unsearchable/`. That stops an agent typing a
  `hook_recorder` label. It does not stop an agent that reads the key.
- **Without hooks:** evidence is typed by the agent, and the round
  stays provisional.
- **Page fetching:** in the 22-page trial the extractor's own fetch was
  refused on all 22 pages by the sandbox's proxy DNS, and the HTML was
  fetched with curl instead. The fetch path is now tested against a
  local server, but not yet on the open web.
- **Trigger modes:** `scripts/trigger_eval.py` scores a keyword
  baseline unless given an agent's recorded decisions. None are
  recorded yet.
- **Calibration:** 18 labelled queries, 17 detected
  ([record](docs/calibration-2026-12-28.md)).

Code in this repository is gated in CI by SlopThreshold and the skill
is scanned by NVIDIA SkillSpector.

## Intake and extraction pipeline

Stuffed consumer queries are repaired before searching: the bundled
`scripts/query_intake.py` detects stuffing deterministically, accounts
for every token, splits against the parent Phase 0 axes when known,
and routes ambiguous queries to the model under a constrained schema
whose output the same script validates. Parts inherit the parent map,
search short queries, and merge at the parent coverage gate. Details:
[`references/intake.md`](skills/search-unsearchable/references/intake.md).

Opened pages are extracted, not dumped: the bundled
`scripts/extract_page.py` returns clean markdown with metadata,
tables, links, and ranked image locators carrying captions and
source-page provenance. Trafilatura is the main path, one command:
`pip install -r requirements.txt`. Without it a standard-library
fallback runs at lower quality and the output says which ran. No
account, no server, no managed extraction API, no credits:
JavaScript-built, blocked, PDF, and OCR-needing pages are named
gaps. A rendered-browser layer was trialled 2026-12-22 and dropped
after adding no accurate facts beyond the core on real consumer
searches; evidence in
[docs/extraction-trial-2026-12-22.md](docs/extraction-trial-2026-12-22.md).
Details:
[`references/extraction.md`](skills/search-unsearchable/references/extraction.md).

## Version

2.5.4, unreleased. History in [CHANGELOG.md](CHANGELOG.md).

## Licence

MIT. See [LICENSE](LICENSE).
