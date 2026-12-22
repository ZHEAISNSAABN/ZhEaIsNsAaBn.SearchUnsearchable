# Page extraction: two layers, core always works

Opening a page is not the same as reading it. Search results and
browser text dumps mix navigation, footers, and cookie text into the
evidence, drop figure captions, and lose which image on the page
actually carries the chart. The extraction layer turns an opened
page into clean markdown with metadata, tables, links, and ranked
image locators with provenance, so category claims rest on the page
content, not the chrome around it.

## Layer 1: core (always available, no account, no server)

Run the bundled wrapper:

```text
python scripts/extract_page.py <url-or-html-file> --terms "category terms" --json
```

- With Trafilatura installed (Apache-2.0), it does the main-content
  extraction. The wrapper adds what it drops: figure captions,
  ranked images, tables, absolute links, licence, provenance.
- Without Trafilatura, a standard-library fallback extracts the same
  contract at lower quality. Core never hard-fails on a missing
  optional dependency, and the output names which tool ran.
- Output fields: `source_url`, `final_url`, `fetched_at`, `title`,
  `author`, `date`, `language`, `licence` (null when unknown, never
  invented), `markdown`, `tables`, `links`, `images` (each with
  `src`, `alt`, `caption`, `context`, `main_image`,
  `relevance_score`, `source_page`), and `extraction` (`layer`,
  `tool`, `version`, `confidence`, `status`, `gaps`).
- Image ranking is deterministic and ours: category-term matches in
  alt text, caption, filename, and surrounding context; the largest
  `srcset` candidate; main content beats navigation; icons, logos,
  avatars, and tracking pixels are penalised; duplicates collapse by
  canonical URL. Images are locators with provenance, never
  downloaded by the wrapper.

Install the optional quality upgrade yourself, pinned, never latest:

```text
pip install trafilatura==2.4.0
```

## Layer 2: rendered (optional, self-hosted Crawl4AI)

Used only when core extraction returns empty or thin content from a
JavaScript-built page, or when rendered image relevance is needed.
Detection is silent: an importable `crawl4ai` package, or
`CRAWL4AI_BASE_URL` plus `CRAWL4AI_API_TOKEN` pointing at a server
you run. The skill never auto-installs it, never pulls Docker, and
never asks for a token or key in chat.

When rendering is needed and unavailable, the output names the gap
and the options once, in plain words: continue with core extraction
(the default), install the optional extra yourself, or point the
environment variables at your own server. It does not nag per page.

Install options, run by the user, in this order:

1. Python extra, pinned: `pip install crawl4ai==0.9.6`, then its
   browser setup step from the Crawl4AI documentation.
2. Docker self-hosted server: needs Docker 20.10 or newer and about
   4 GB of RAM. Set a strong API token on the server, bind it to
   localhost or your private network only, never expose it to the
   public internet, and pass `CRAWL4AI_BASE_URL` plus
   `CRAWL4AI_API_TOKEN` through the environment.

Plain limit: self-hosted rendering runs JavaScript from your own IP.
It does not solve blocking: no proxy, no anti-bot machinery, no
login or paywall bypass. A site that blocks you stays blocked, and
that is a named gap, not a problem to route around.

There is deliberately no managed extraction API in this skill: no
accounts, no credits, no per-page billing. Blocked pages, PDFs, and
pages needing OCR are named gaps in the coverage report.

## Safety rules

- robots.txt is respected for fetched URLs, with an honest user
  agent naming this project.
- Responses are time-capped and size-capped. Hosts resolving to
  private, loopback, or other non-global addresses are refused.
- No login, paywall, or rate-limit bypass is attempted. A blocked
  page creates a named re-open gap with the URL preserved.
- Licence is reported only when the page declares it. Unknown means
  null, and null means do not reuse the content or images as if
  licensed.

## Gap policy

Every extraction failure lands in `extraction.gaps` with the reason
and the consequence: thin content, blocked, robots-disallowed, PDF,
rendered layer unavailable, fallback tool used. A claim resting on
thin or snippet-level extraction is provisional at best and cannot
enter defaults, tests, gates, or locked specs. The coverage gate
lists extraction gaps next to uncovered categories; a silent skip is
a defect.

## Verification status

Unit tests cover the core layer offline. The 22-page real-page
trial ran 2026-12-22 (docs/extraction-trial-2026-12-22.md in the
repository): fallback core ok on 14 of 22 pages, thin with named
gaps on 8 of 22, chart-page image recall complete by img-tag
count, tables retained on taxonomy pages. Trafilatura rescued the
two fallback failures on re-run, so install it as the normal core;
fallback alone is a safety net. Author and date metadata returned
0 of 22 and are a known weakness. Not yet verified: the wrapper
fetch and robots path on a normal network (sandbox proxy DNS
tripped the non-global guard on 22 of 22 pages). Crawl4AI library
route verified 2026-12-22 on a local JavaScript page (0 to 154
words). Server route verified the same day on a home network
through Tailscale: Reddit partial rescue 0 to 95 words, Google
Maps and Amazon not rescued (map UI, bot check), rendered
markdown noisier than core on a normal page. Keep Crawl4AI
optional for JavaScript-built pages with real rendered text; it
does not defeat bot checks. Full record in
docs/extraction-trial-2026-12-22.md.
