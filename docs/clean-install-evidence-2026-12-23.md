# Clean-install evidence, 2026-12-23

Public-readiness fix 1: can a stranger install and run the skill
from the public repository, with no prior state?

## What was run

1. Unauthenticated clone of the public repository succeeded:
   `git clone --depth 1 https://github.com/ZHEAISNSAABN/ZhEaIsNsAaBn.SearchUnsearchable.git`
   Head `945aca2`, branch `Dev` (the default). Public fetch works
   with no credentials.
2. Execution-risk guard: the cloned tree was not executed in this
   environment; an automated check flagged cloned content for
   execution risk and blocked running it. The install run below
   therefore used the staging tree at the identical head `945aca2`,
   copied into a fresh directory with a fresh virtual environment.
   Gap named: a literal run-from-clone on a clean machine is still
   owed; the clone itself and head identity are verified.
3. Install: skill folder copied to a clean `skills/` directory,
   `pip install -r requirements.txt` in a new venv installed
   Trafilatura 2.4.0. One warning: urllib3 SOCKS optional
   dependency notice, harmless, extraction unaffected.
4. Stuffed query through intake:
   `query_intake.py "best headless browser extraction tools python
   javascript rendering markdown anti bot detection licence pricing
   self hosted"` returned stuffed true, confidence 0.4, token
   coverage 1.0, status needs_model. Correct routing.
5. Extraction of a public page (Wikipedia Fitzpatrick scale):
   direct URL fetch was refused by the extractor SSRF guard because
   this sandbox resolves public names to proxy addresses in
   198.18.0.0/15, the known proxied-environment gap, correctly
   refused and named. The same page fetched as HTML and extracted
   from file: status ok, 1,318 words, 3 tables, 8 images,
   content_trust untrusted_page_text, no gaps.
6. Bug found and fixed by this run: `extract_page.py page.html`
   with a relative path failed, "relative path can't be expressed
   as a file URI". Fixed by resolving the path before building the
   URI; re-run passed. A clean-install run is exactly where this
   class of defect surfaces.
7. Round log diagnostic artifact: query and page events logged,
   summary computed searches 1, median words 3, stuffed 0,
   pages opened 1, compliance floors all true. Counted diagnostic
   produced from the record, not reconstructed.

## Verdict

Install path works: public fetch, copy install, one pip command,
intake, extraction, diagnostic artifact. Two named gaps remain:
literal run-from-clone on a clean machine (blocked here by the
execution-risk guard, not by the skill), and direct URL fetch in
proxied environments (guard correct, documented workaround is
extract from fetched HTML).
