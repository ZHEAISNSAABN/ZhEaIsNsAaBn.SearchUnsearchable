# Phase 0 axis packs

An axis pack is a starting checklist of independent axes for a common
research shape, so Phase 0 does not depend on remembering every axis
from scratch. A pack never replaces Phase 0: pick the pack or packs
that fit the decision, mark each axis in scope, out of scope with a
reason, or not applicable with a reason, then add the axes the pack
does not know about. An axis left blank is an axis nobody searched.

Depth floor: every pack carries at least 4 entries, checked by
`scripts/axis_pack_check.py` (exit 2 names thin packs). A consumer
pack below the floor is a named gap, not coverage; expand it or
record why the domain genuinely has fewer axes before Phase 1.

For every axis in scope, write down before Phase 1: the enumeration
query that will list its categories, who classifies it, and the
relations it may have with the other axes. Relations go on the
Phase 3 verification list, not into assumptions.

## Pack: tool adoption

For choosing a tool, program, model, library, or service to adopt.
Budget mode is tool/model selection; the spend gate in SKILL.md
applies before any purchase, seat, or subscription decision.

- **Licence:** licence name and version, commercial use, output
  ownership, redistribution of output and of the tool itself,
  copyleft reach, attribution, licence tier differences between free
  and paid, what happens to output if the subscription ends.
  Enumeration: "X licence commercial use", "X licence comparison".
- **Hosting:** local, self-hosted, vendor cloud, or hybrid; where
  data goes, retention, training use of inputs, region and data
  residency, offline operation, export and exit path with your data
  and history intact.
- **Weight:** download and install size, disk and memory footprint,
  runtime dependencies, model weights size, update cadence and
  breaking-change history, maintenance state and bus factor.
- **Automation and API:** manual GUI only, scriptable, API, batch,
  headless; rate limits, API stability and versioning, webhook or
  queue support, whether automation is allowed on your licence tier,
  deterministic output, seeds and reproducibility controls.
- **Pricing:** per seat, per call, per output, or flat; free-tier
  limits, overage behaviour, price-change history, currency and tax,
  trial terms, cancellation and refund, total cost at your real
  volume, not the demo volume.
- **Platform and fit:** operating systems, hardware floor, language
  and runtime versions, integration points with the existing stack,
  accessibility and localization of the tool itself.
- **Provenance and risk:** who publishes it, security posture,
  vulnerability history, telemetry, supply-chain surface, support
  channel and response reality, roadmap credibility.

Relations to verify: licence tier versus automation rights, hosting
versus data rules, weight versus hardware floor, pricing model versus
your volume shape, free tier versus output ownership. A good trial
output verifies none of these; it proves implementation only.

## Pack: hardware and precision

For models, rendering, audio, and anything where numbers run on a
specific machine. Precision is an axis, not a setting you discover
after the output looks wrong.

- **Compute:** GPU or CPU class, VRAM or RAM ceiling, memory
  bandwidth, core counts, thermal and power limits, shared versus
  dedicated memory.
- **Precision:** fp32, fp16, bf16, int8, quantized variants; where
  each stage runs at which precision, accumulation precision,
  overflow and NaN behaviour, quality loss per step down.
  Enumeration: "X fp16 NaN", "X quantization quality loss".
- **Throughput and latency:** tokens or frames per second at your
  size, batch behaviour, cold start, queueing, sustained versus
  burst numbers, the measurement method behind every published
  figure.
- **Software stack:** driver and runtime versions, framework support
  per platform, kernel availability for your precision choice,
  fallback paths when a kernel is missing, and whether the fallback
  is silent.
- **Determinism:** seed behaviour per device, run-to-run variance,
  cross-device output differences, golden-test feasibility.
- **Failure modes:** out-of-memory shape, silent quality drop,
  black or corrupted output, timeout behaviour, what a partial
  result looks like and whether it is labelled partial.

Relations to verify: precision versus quality on your content, model
size versus VRAM at your context or resolution, throughput claims
versus measurement method, driver version versus kernel support.
Never carry a benchmark number across hardware, precision, or size
without re-measuring or marking it provisional in the ledger.

## Pack: jurisdiction, language, and platform

For anything users in a place, speaking a language, on a platform
will touch. These three axes interact constantly and are the ones
most often collapsed into one assumption.

- **Jurisdiction:** countries in scope, consumer, privacy, tax, and
  sector law per country, data residency, age limits, advertising
  and claims rules, trademark and naming registers, which law
  applies when user, server, and company sit in different places.
- **Language:** languages and dialects, script and direction (RTL
  ordering breaks labels, numbers, and mixed-direction lines),
  register and formality, terminology the domain actually uses per
  language, search vocabulary per language, dirty meanings and
  homophones of names in each language and dialect.
- **Platform:** store and marketplace policy, operating system
  policy, payment rails per country, content rules, review and
  rejection patterns, API and quota rules, what the platform forbids
  even where the law allows it.
- **Money and access:** currency, local pricing expectations,
  payment methods people actually have, connectivity and device
  reality, weekend and holiday calendars, time zones.

Relations to verify: language versus jurisdiction (a language spans
countries with different law), platform policy versus law (the
stricter one wins), dialect versus dirty-meaning checks, RTL script
versus every label, number, and chart. Search in the language of the
domain, not only in English about the domain.

## Pack: appearance

For human appearance, characters, avatars, and design systems that
describe people. Appearance is continuous correlated parameters,
never ethnic templates, and no axis here assigns traits to a person.

- **Skin:** depth and undertone as separate axes, named scales and
  their ranges, variation by body site, change with age and
  condition, how lighting and rendering shift measured values.
- **Hair:** curl pattern type, strand thickness, density, hairline
  shape and position, growth direction, age progression and loss
  stage scales, colour and greying progression. Hair type is
  independent of ancestry labels; search it as its own axis.
- **Face and head:** proportions and their ranges, feature shape
  categories, asymmetry as normal variation, age progression,
  expression range.
- **Body:** height, proportions, mass distribution, posture, age
  progression; body parameters serve coherence and clothing fit,
  nothing else.
- **Condition versus structure:** temporary state (fatigue, illness,
  sun, styling) separated from stable structure, so a condition is
  never modelled as identity.
- **Presentation:** clothing fit and drape per body axis, grooming,
  accessories, cultural and religious dress as authored choice with
  its own research, never as a trait inferred from appearance.

Forbidden inferences, restated for this pack: population, ancestry,
sex, gender, age, or appearance labels must not deterministically
assign individual traits, personality, health, ability, morality,
profession, sexuality, or diagnosis. Distributions describe
populations; a character or a person is an individual draw, and the
draw is an authored choice unless evidence says otherwise.

Relations to verify: depth versus undertone independence, hair type
versus density versus hairline, age progression per axis (axes age
at different rates), lighting versus every measured colour value.

## Cross-axis interaction prompt

After picking packs and marking axes, run this prompt against the
Phase 0 map before Phase 1, and record every answer as a relation to
verify, a named gap, or a deliberate exclusion:

1. Which two axes, if combined, change each other's allowed values,
   cost, legality, or quality? Name the pair and the mechanism.
2. Which axis silently assumes a value on another axis (a price
   assumes a currency and a seat count, a benchmark assumes hardware
   and precision, a label assumes a language and a direction)?
3. Which axis is measured in a population, place, or setup different
   from yours, and what breaks when it is carried across?
4. Which combination has no source at all, so any value there is
   provisional by construction and belongs in the ledger on day one?
5. Which axis, if wrong, invalidates the decision itself rather than
   degrading it, and therefore gets verified first and gated hardest?

A pack with no interactions found is a pack that was skimmed, not
read. Interactions discovered after the blueprint are Phase 0
defects; record them in the diagnostic as such.
