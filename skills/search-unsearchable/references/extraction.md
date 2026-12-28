# Page extraction: Trafilatura main path, fallback safety net

Opening a page is not the same as reading it. Search results and
browser text dumps mix navigation, footers, and cookie text into the
evidence, drop figure captions, and lose which image on the page
actually carries the chart. The extraction layer turns an opened
page into clean markdown with metadata, tables, links, and ranked
image locators with provenance, so category claims rest on the page
content, not the chrome around it.

## Main path (no account, no server)

Run the bundled wrapper:

```text
python scripts/extract_page.py <url-or-html-file> --terms "category terms" --json
```

- Trafilatura (Apache-2.0) is the main path and does the
  main-content extraction. The wrapper adds what it drops: figure
  captions, ranked images, tables, absolute links, licence,
  provenance.
- Without Trafilatura, a standard-library fallback extracts the same
  contract at lower quality with a named gap. Extraction never
  hard-fails on the missing dependency, and the output names which
  tool ran. Author and date come from meta tags or JSON-LD when the
  page declares them; otherwise null, never invented.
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

Install the main path yourself, one command, pinned, never latest.
The skill never auto-installs anything:

```text
pip install -r requirements.txt
```

## JavaScript-built and blocked pages: named gaps

There is no rendered-browser layer. One was trialled 2026-12-22
(Crawl4AI library and self-hosted server, about 1.4 GB install)
and dropped: on real stubborn consumer searches it added zero
accurate facts beyond the Trafilatura core on four pages (empty,
bot-check, navigation noise, table of contents), and on shell
pages one partial rescue of three. Evidence and drop decision:
docs/extraction-trial-2026-12-22.md in the repository.

A page that needs JavaScript rendering, blocks extraction, is a
PDF, or needs OCR becomes a named gap in `extraction.gaps` with
provisional status. No managed extraction API, no accounts, no
credits, no login or paywall bypass. A site that blocks you stays
blocked; that is a gap to report, not a problem to route around.

Proxied environments: hosts resolving to non-global addresses are
refused by design. Behind a DNS proxy that returns proxy-range
addresses, fetches are refused with that reason; extract saved HTML
instead, or run on a normal network. This is the guard working,
not a bug.

## Safety rules

- robots.txt is respected for fetched URLs, with an honest user
  agent naming this project. If it cannot be checked, the page is not
  fetched.
- `confidence` rests on word count and known bot-check phrases. High
  means text was extracted, not that it is the right text.
- Encoding follows the byte order mark, the HTTP charset, then the
  page's meta tag, so non-UTF-8 pages such as windows-1256 decode.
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
JavaScript rendering needed, fallback tool used. A claim resting on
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
fallback alone is a safety net. Author and date metadata returned 0 of 22 in the trial and remain
best-effort from meta tags and JSON-LD. Not yet verified: the
wrapper fetch and robots path on the open web (sandbox proxy
DNS tripped the non-global guard on 22 of 22 pages); it is tested
against a local server only. The rendered
layer trials and the drop decision are recorded in
docs/extraction-trial-2026-12-22.md.

## Extraction ladder

Rungs, in order, each naming its gap before the next is tried:

1. **Core:** Trafilatura main content, stdlib fallback safety net.
2. **Structured data:** JSON-LD and microdata extracted into
   `structured_data`. Conflict rule: visible page text wins;
   structured values disagreeing with visible title, author, or
   date are reported in `structured_data.conflicts` and never
   overwrite metadata. Structured-only values are supported at
   best: seller markup is authored for search engines.
3. **Archive fallback:** a thin or blocked page names the archive
   rung in its gaps. A web archive snapshot may supply content,
   labelled with snapshot date, supported at best, never current
   truth, and never a route around a live block for current data.
4. **PDF rung (next, not built):** PDF text extraction is the
   next rung to build; until then PDF pages are named gaps.
5. **OCR and renderer (parked):** unchanged trigger, first live
   round where a JavaScript or image-only page blocks a real
   decision. Crawl4AI stays dropped; do not re-propose it.
