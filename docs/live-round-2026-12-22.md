# First live merged-pipeline round, 2026-12-22

Topic serves the parked own-renderer trigger: is a headless rendering
layer worth building, and what classes exist.

## Intake

Consumer query: "best headless browser extraction tools python
javascript rendering markdown anti bot detection licence pricing self
hosted" (15 content words).
query_intake.py: stuffed true, confidence 0.4, token coverage 1.0,
status needs_model, dropped "best" as stopword.
Model decomposition, validated true, 4 parts, coverage 1.0:
1. headless browser rendering tools (renderer class)
2. extraction markdown python (extraction output)
3. anti bot detection (blocking behaviour)
4. licence pricing self hosted (adoption terms)

## Phase 0 map

Decision: whether SearchUnsearchable needs its own rendering layer,
and which tool classes would serve it. Budget mode: tool selection.
Vocabulary: renderer, driver, CDP, WebDriver, stealth, fingerprint,
hosted browser, extraction, markdown conversion.
Classifiers: vendors (sell their class), practitioners, curated
lists. Seller lists treated as supported, never verified.
Axes expected: engine, driver, hosting, extraction output, blocking
behaviour, licence, pricing model.
Relations to verify: rendering does not equal extraction; stealth
does not equal unblocked; self-hosted does not equal free of weight;
licence class constrains adoption.
Inclusion: Python-usable, self-hostable or library. Exclusion:
managed scraping APIs as adoption candidates (dropped Option 3),
no-code tools, document/OCR extraction.
Forbidden inference: vendor benchmark or download count as quality
proof.

## Categorize and deep search

Queries run, all short, diagnostic counted below:
headless browser tools types; web extraction tools categories;
browser automation python libraries; Playwright python licence
documentation; markdown extraction python tools; headless browser
bot detection; self hosted browser pricing.

Categories found: HTTP clients and parsers; content extraction
libraries; browser drivers (Playwright, Puppeteer, Selenium, CDP
direct); stealth-patched drivers; hosted browser infrastructure;
managed extraction APIs; AI browser agents; no-code extractors.
Extraction output classes: main-content extraction (Trafilatura),
HTML-to-markdown conversion (markdownify MIT, html2text GPLv3),
one-step crawl-to-markdown.

Pages opened through extract_page.py with Trafilatura 2.4.0,
sequential:
- shifter.io glossary headless browser: 289 words, ok, high.
- proxyviews scrape website to markdown: 1406 words, ok, high.
- antibot.dev headless detection: 824 words, ok, high.
- pypi playwright 1.64.0: 46 words, thin, low, client challenge
  page, named gap, claims provisional.

## Relations verified

- Rendering is not extraction: confirmed. Drivers return DOM or
  HTML; markdown needs a separate extraction or conversion layer.
- Stealth is not unblocked: confirmed. Detection is cumulative
  scoring across TLS, HTTP/2, navigator, canvas/WebGL, behaviour,
  IP reputation; patching one signal can increase suspicion.
- Self-hosted is not weightless: confirmed by our Crawl4AI trial,
  1.4 GB, and by hosted pricing existing because browsers cost RAM.
- Licence constrains adoption: confirmed. Playwright and Selenium
  Apache-2.0, markdownify MIT, html2text GPLv3, Lightpanda AGPL-3.0,
  Browserless SSPL or commercial, undetected-chromedriver GPL-3.0.
- Hosted browser pricing clusters 0.05 to 0.12 USD per browser
  hour in December 2026 vendor snapshots: supported, secondary
  comparisons, provisional for budgeting.

## Coverage gate

Found: 8 tool classes above. Covered: drivers, extraction output,
blocking, licence, pricing models. Left out deliberately: managed
APIs and no-code (excluded in Phase 0), AI browser agents (goal
layer, not extraction), document extraction.
Provisional numbers: hosted per-hour prices (secondary snapshots),
download counts, Playwright current version from blocked PyPI page.
Provisional count entering any spec or gate: 0.

## Diagnostic

diagnostic.py on the 7 queries: count 7, median words 4, stuffed 0.
Pages opened 4, ok 3, thin named gap 1, snippet-only claims:
pricing figures only, labelled provisional. User interventions: 0.
Defects reaching blueprint: 0. Workers: 1 root, elapsed not
instrumented per phase (evidence for item 3).

## Pipeline verdict

Helped: intake repaired a 15-word stuffed query into 4 validated
axes with full token accounting; category queries surfaced classes
the stuffed query hid (hosted infrastructure, stealth class,
conversion vs extraction); extraction gave clean evidence and one
honest thin gap instead of a fake success.
Hurt or friction: deterministic intake still routes every cold
stuffed query to the model; elapsed and per-phase counts remain
manual; PyPI blocked page shows ledger need, its version claim is
provisional with no scheduled re-open.
Evidence: item 2 ledger needed for pricing and version provisionals;
item 3 diagnostic capture needed for elapsed; item 4 axis packs
would have pre-named licence class and hosting axes; item 5
confidence 0.4 and thin cutoff behaved correctly here, still
uncalibrated across rounds.
Renderer trigger: not fired. No needed JavaScript page blocked a
decision in this round; classes are mapped if it fires.
