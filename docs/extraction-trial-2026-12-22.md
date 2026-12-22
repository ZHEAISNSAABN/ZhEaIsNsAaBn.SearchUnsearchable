# Extraction trial, 2026-12-22

Twenty-two real public pages, fetched sequentially with a pause
between pages, no login or paywall bypass. Approved by the
maintainer as the kill gate before extraction becomes default
behaviour: does core plus wrapper beat plain page-opening on
usefulness per token, and is image recall poor or not?

## Method, stated plainly

- The extractor's own fetch refused all 22 of 22 pages in this
  environment: the sandbox DNS resolver returns 198.18.0.0/15
  proxy addresses, and the wrapper's non-global-address guard
  correctly refuses them. That guard is doing its job; on a normal
  network public hosts resolve to global addresses. It also means
  the fetch and robots path is still not live-verified here.
- Extraction itself was trialled on the real HTML of each page,
  fetched sequentially by curl with the project user agent, then
  passed to the wrapper's extract_html with per-page category terms.
- Layer trialled: standard-library fallback core, because
  Trafilatura was not installed at trial start. Five pages were
  then re-run with Trafilatura 2.4.0 installed in a local venv
  only, for layer comparison.

## Results, fallback core

| Kind | URL | HTTP | Tool | Status | Words | Tables | Images returned/img tags | Top image alt/caption | Title/author/date/lang | Seconds fetch+extract | Vs plain snippet |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| chart/taxonomy | https://en.wikipedia.org/wiki/Fitzpatrick_scale | 200 | stdlib-fallback | ok | 1062 | 3 | 8/7 | no/yes | Y/-/-/en | 0.73+0.033 | better: full main content, tables/images with provenance |
| chart/taxonomy | https://en.wikipedia.org/wiki/Monk_Skin_Tone_Scale | 200 | stdlib-fallback | ok | 3513 | 27 | 9/9 | no/yes | Y/-/-/en | 1.0+0.128 | better: full main content, tables/images with provenance |
| chart/taxonomy | https://en.wikipedia.org/wiki/Human_skin_color | 200 | stdlib-fallback | ok | 13959 | 11 | 23/22 | no/yes | Y/-/-/en | 1.63+0.478 | better: full main content, tables/images with provenance |
| article | https://en.wikipedia.org/wiki/Androgenetic_alopecia | 200 | stdlib-fallback | ok | 11796 | 19 | 15/14 | no/no | Y/-/-/en | 2.32+0.224 | better: full main content, tables/images with provenance |
| documentation | https://docs.python.org/3/library/urllib.robotparser.html | 200 | stdlib-fallback | ok | 437 | 0 | 2/3 | no/no | Y/-/-/en | 0.69+0.012 | better: full main content, tables/images with provenance |
| documentation | https://trafilatura.readthedocs.io/en/latest/usage-python.html | 200 | stdlib-fallback | ok | 3953 | 1 | 2/2 | no/no | Y/-/-/en | 1.06+0.071 | better: full main content, tables/images with provenance |
| documentation | https://developer.mozilla.org/en-US/docs/Web/HTML/Element/img | 200 | stdlib-fallback | ok | 4694 | 2 | 1/0 | no/no | Y/-/-/en-US | 2.21+0.06 | better: full main content, tables/images with provenance |
| product | https://www.raspberrypi.com/products/raspberry-pi-5/ | 000 | stdlib-fallback | thin | 0 | 0 | 0/0 | no/no | -/-/-/- | 0.64+0.0 | same: named thin gap, no usable content |
| product | https://www.amazon.com/dp/B08N5WRWNW | 200 | stdlib-fallback | thin | 19 | 0 | 0/0 | no/no | Y/-/-/en-us | 0.87+0.001 | same: named thin gap, no usable content |
| listing | https://www.ebay.com/b/Cell-Phones-Smartphones/9355/bn_320094 | 403 | stdlib-fallback | thin | 14 | 0 | 0/0 | no/no | Y/-/-/en | 0.93+0.001 | same: named thin gap, no usable content |
| listing | https://news.ycombinator.com/ | 200 | stdlib-fallback | thin | 0 | 4 | 2/2 | no/no | Y/-/-/en | 0.89+0.021 | same: named thin gap, no usable content |
| forum/Q&A | https://stackoverflow.com/questions/11227809/why-is-processing-a-sorted-array-faster-than-processing-an-unsorted-array | 000 | stdlib-fallback | thin | 0 | 0 | 0/0 | no/no | -/-/-/- | 0.57+0.0 | same: named thin gap, no usable content |
| forum | https://www.reddit.com/r/Python/ | 200 | stdlib-fallback | thin | 0 | 0 | 0/0 | no/no | Y/-/-/en | 0.71+0.002 | same: named thin gap, no usable content |
| standards | https://www.w3.org/TR/WCAG22/ | 200 | stdlib-fallback | ok | 19735 | 0 | 1/1 | yes/no | Y/-/-/en | 2.83+0.157 | better: full main content, tables/images with provenance |
| government | https://www.gov.uk/ | 200 | stdlib-fallback | ok | 613 | 0 | 5/4 | no/no | Y/-/-/en | 1.4+0.015 | better: full main content, tables/images with provenance |
| blog | https://martinfowler.com/articles/microservices.html | 200 | stdlib-fallback | ok | 6322 | 0 | 14/14 | no/no | Y/-/-/- | 1.86+0.021 | better: full main content, tables/images with provenance |
| blog | https://blog.python.org/ | 200 | stdlib-fallback | ok | 173 | 0 | 1/0 | no/no | Y/-/-/en | 1.5+0.006 | better: full main content, tables/images with provenance |
| pricing | https://github.com/pricing | 200 | stdlib-fallback | ok | 1844 | 0 | 9/9 | no/no | Y/-/-/en | 1.29+0.1 | better: full main content, tables/images with provenance |
| pricing | https://www.digitalocean.com/pricing | 200 | stdlib-fallback | thin | 37 | 0 | 6/5 | no/no | Y/-/-/en | 1.03+0.053 | same: named thin gap, no usable content |
| JS-rendered | https://react.dev/ | 200 | stdlib-fallback | ok | 1326 | 0 | 38/45 | yes/no | Y/-/-/en | 1.25+0.047 | better: full main content, tables/images with provenance |
| news | https://www.bbc.com/news | 200 | stdlib-fallback | ok | 1150 | 0 | 21/42 | no/no | Y/-/-/en-GB | 1.47+0.041 | better: full main content, tables/images with provenance |
| JS-rendered | https://www.google.com/maps | 200 | stdlib-fallback | thin | 0 | 0 | 1/0 | no/no | Y/-/-/en | 1.19+0.002 | same: named thin gap, no usable content |

## Reading

- Status ok on 14 of 22 pages, thin on 8 of 22. Every thin page
  named its gap; none returned silent empty success.
- Thin verdicts were correct on the JavaScript shells (Reddit,
  Google Maps, Amazon captcha-shaped 19 words, eBay 403 with
  14 words) and on two fetch failures (Raspberry Pi and
  Stack Overflow, HTTP 000 from this network, recorded as gaps).
- Two thin verdicts were fallback failures, not page failures:
  Hacker News returned 0 markdown words (4 tables extracted) and
  DigitalOcean pricing 37 words. Trafilatura rescued both, below.
  The 80-word thin cutoff itself misclassified nothing: no real
  short page was flagged thin wrongly, and no shell passed as ok.
  The shortest ok page was blog.python.org at 173 words.
- Metadata: title present 20 of 22 (missing only on the two fetch
  failures), language 19 of 22, author 0 of 22, date 0 of 22.
  Author and date extraction is effectively absent in fallback.
- Image recall on the three chart-heavy Wikipedia pages, returned
  images against img tags in the HTML: Fitzpatrick scale 8 of 7,
  Monk Skin Tone Scale 9 of 9, Human skin color 23 of 22. Counts
  above the tag count include the declared main image. Recall on
  chart pages is not poor; it is complete by this measure. News
  was weaker: BBC returned 21 of 42 img tags, consistent with
  chrome and lazy-load exclusion, not measured per image.
- Top-image captions were present on all three chart pages, which
  is the wrapper's own figure-caption extraction working on real
  pages. Top-image alt text was mostly absent because ranking
  correctly preferred captioned chart figures over alt-only icons.
- Tables: Wikipedia taxonomy pages kept 3, 27, and 11 tables;
  the alopecia article kept 19. Table retention on taxonomy
  pages, the pages this skill exists for, is strong.
- Speed: extraction itself ran 0.001 to 0.478 seconds per page;
  fetch dominated at 0.57 to 2.83 seconds. No page approached
  the wrapper timeout.

## Layer comparison, five pages re-run

| URL | Layer | Words | Tables | Images | Status |
| --- | --- | --- | --- | --- | --- |
| https://en.wikipedia.org/wiki/Fitzpatrick_scale | fallback | 1062 | 3 | 8 | ok |
| https://en.wikipedia.org/wiki/Fitzpatrick_scale | trafilatura | 1318 | 3 | 8 | ok |
| https://news.ycombinator.com/ | fallback | 0 | 4 | 2 | thin |
| https://news.ycombinator.com/ | trafilatura | 686 | 4 | 2 | ok |
| https://www.digitalocean.com/pricing | fallback | 37 | 0 | 6 | thin |
| https://www.digitalocean.com/pricing | trafilatura | 765 | 0 | 6 | ok |
| https://www.bbc.com/news | fallback | 1156 | 0 | 21 | ok |
| https://www.bbc.com/news | trafilatura | 1315 | 0 | 21 | ok |
| https://martinfowler.com/articles/microservices.html | fallback | 6322 | 0 | 14 | ok |
| https://martinfowler.com/articles/microservices.html | trafilatura | 6368 | 0 | 14 | ok |

Trafilatura matched or beat fallback on all five pages and rescued
the two fallback failures (Hacker News 0 to 686 words, DigitalOcean
pricing 37 to 765 words, both thin to ok). Fallback alone is a
safety net, not the quality core.

## Kill-gate verdict

Core plus wrapper beats plain page-opening and snippets on the
pages this skill targets: taxonomy and chart pages returned full
main content, complete chart images with captions and provenance,
and retained tables, at under half a second of extraction per
page. Image recall on chart pages is complete by the img-tag
measure. The gate passes with conditions, fix-first list:

1. Recommend Trafilatura installation as the normal core, not an
   optional extra in tone: fallback alone fails listing and
   pricing page shapes that Trafilatura handles.
2. Author and date metadata: extract from meta tags or state
   unsupported; 0 of 22 is a silent weakness.
3. Live-verify the wrapper's own fetch and robots path on a
   normal network; the sandbox proxy DNS blocked it here, and
   the non-global guard needs a documented note for proxied
   environments so users do not read it as a bug.
4. Crawl4AI rendered paths remain unverified against a live
   server; rendered output stays provisional until then.

Recommendation: extraction becomes default for opened pages with
Trafilatura installed; fallback-only runs keep the named gap and
provisional status for listing and pricing shapes.

## Crawl4AI library trial (same day, Hassan approved)

Install cost, measured in this environment: `pip install
crawl4ai==0.9.6` took 2 minutes 33 seconds and added about 64
packages (venv 388 MB to 1.1 GB). The documented `crawl4ai-setup`
runs Playwright install with system dependencies and hung over
6 minutes in this sandbox; `python -m playwright install chromium`
alone took 2 minutes 51 seconds, downloaded 131.6 MiB, and left a
722 MB browser cache. User commands: two, pip install plus the
Playwright Chromium install. No Docker, no API, no token.

Live results through the extractor path: Reddit core 0 words,
rendered 0; Google Maps core 20 words, rendered 20; Amazon core
31 words, rendered not triggered; Wikipedia control core 1,318
words, rendered not needed. Every public-page rendered attempt
failed at navigation with ERR_TUNNEL_CONNECTION_FAILED: the
sandbox egress proxy blocks Chromium, the same proxied-environment
limit that blocked the wrapper fetch. That is an environment
failure, not an extraction result, and it must not be read as
Crawl4AI failing on a normal network.

API shape verified on a local JavaScript page served from
localhost: core extraction 0 words thin, rendered layer 154 words
ok in 3.6 seconds, fit_markdown and raw_markdown present as
assumed, media images list present. The library path rescues a
JavaScript shell when the browser can reach the page. Images from
the rendered page are not yet merged into the wrapper image list;
that stays a named limitation.

Verdict: keep Crawl4AI optional. Install weight is real (about
1.4 GB total with browser cache, about 5.5 minutes here) and only
JavaScript-shell pages need it. Library route verified locally;
public-page rescue and the server route remain unverified until a
normal-network run.

## Crawl4AI home-network server trial (same day, Hassan approved)

Docker stack deployed on the home server (Portainer stack 57,
image unclecode/crawl4ai:0.9.6 verified on Docker Hub, port
11235, token in stack env only, 4 GB memory limit, 1 GB shm).
Image pull and deploy took about 12 minutes; container healthy,
health endpoint returned version 0.9.6 through Tailscale.

Server results on the pages core could not read, words of
fit/raw markdown, seconds per page: Reddit 95 words in 3.4s
(core 0, partial rescue: listing shell text, not full threads);
Google Maps 9 words in 2.4s (core 20, no rescue: map UI does
not become text); Amazon 0 words in 1.2s with status 202
(core 31, bot check page, no rescue); Wikipedia Fitzpatrick
control 2,264 words in 2.4s (core 1,318, rendered markdown is
larger and noisier than Trafilatura main content). Server API
shape verified: results[0].markdown dict with fit_markdown and
raw_markdown, media images list present, as assumed.

Verdict: server route works and is now verified on a normal
home network, but rescue value on these shells is weak: one
partial rescue of three, and rendered output is noisier than
core on normal pages. Keep Crawl4AI optional, library or
self-hosted server, for JavaScript-built documentation or app
pages where rendered text exists; it does not defeat bot checks
or turn map and listing UIs into evidence. Trafilatura stays
the main path. Stack left running on the home server for
further trials; stop or remove it in Portainer (stack
crawl4ai) when done.

## Real-data comparative trial, same day

Three stubborn consumer topics, intake gate run on each stuffed
query first (all stuffed, token coverage 1.0, routed to model
decomposition), then top pages extracted both ways: Option 1
Trafilatura core versus Crawl4AI home server through Tailscale.

| Page | Core words | Rendered words | Added accurate facts |
| --- | ---: | ---: | --- |
| InstaMAT system requirements | 255, 2 tables | 0 | none; rendered empty, core kept 8/16 GB RAM and GTX 1060 rows |
| InstaMAT Pioneer licence | 774 | 1,054 | none; extra is navigation and footer noise, same $100,000 cap and attribution facts |
| InstaMAT pricing | 2,651, 51 images | 11 | none; rendered hit a browser-check page, core kept Pioneer/Indie pricing facts |
| three.js manual fundamentals | 3, thin | 284 | navigation index only, no fundamentals article content |

Verdict: on real consumer searches Crawl4AI added no accurate
data beyond Option 1 on any of four pages, failed or was
blocked on two, and added noise or navigation on the other
two. Per the keep-if-helps rule: drop recommendation. Remove
the optional rendered layer and the home stack, or keep only
as a documented unproven option if Hassan prefers; evidence
does not justify the heavy adoption.
