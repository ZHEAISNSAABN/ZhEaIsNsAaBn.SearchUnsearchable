# Depth parameter and async backbone reporting

Depth is permission to recurse, never an order to continue. It
answers the consumer failure where a round stopped at one layer
while a category clearly had sub-structure worth opening, without
removing the guards that keep a round finite.

## What depth means

Depth is a tree. Each layer holds the subcategories of the layer
above, for every category there, not one chosen branch.

- **Depth 1:** list the main categories of the topic, then one
  focused search and an opened page for each.
- **Depth 2:** split every main category into its subcategories, then
  search each of those. Default for knowledge/evidence mode.
- **Depth 3 and up:** split every subcategory the same way.
- **A branch ends** when it is saturated (no subcategories left) or
  put out of scope by name and reason. When every branch has ended,
  the round stops, even above the declared depth.
- **Covered elsewhere** (an earlier round, another category's page) does
  not end a branch. It is reported and still owed in this round.
- **Not depth:** more topics side by side. Ten topics numbered 1 to 10
  are ten main categories, so depth 1.
- **Depth above 4 is a soft cap: warn once, then obey.** Depth
  10, 20, or 40 does not produce ten, twenty, or forty times the
  data. Category systems saturate, search engines rate-limit, and
  each deeper layer returns fewer new named types with weaker
  sources. The skill states this warning plainly, once. If the
  user explicitly says go ahead, the round proceeds to the
  requested depth in one run, for example depth 8 in a single
  round, never split into two rounds by the cap. The warning, the
  go-ahead, and a `depth_override` round log event are recorded;
  the choice and its cost are the user responsibility. Silently
  exceeding the soft cap, or warning again inside the same run,
  are both defects. `round_log.py` enforces the shape: depth
  above 4 without `--override` stops with the warning text;
  with `--override` it records normally, and deeper layers up to
  that depth are not warned about again.
- **An accepted depth is finished, not sampled.** Where the plugin's
  hooks run, a Stop hook returns an early finish to the agent with the
  categories still owed. It lets go when nothing is owed, when no
  new work was done since the last attempt to stop (blocked or
  rate-limited search), or when the user interrupts. Without hooks
  this is an instruction only. Host limits on context and
  usage still apply, so a deep round can end `incomplete`.

The user may set any depth. Defaults by budget mode:
knowledge/evidence depth 2, tool/model selection and production
depth 1 unless the user raises it. Depth is declared in the
Phase 0 map before searching, with the budget mode.

## Guards that depth never removes

- **Saturation stop.** When two consecutive enumeration queries
  for a branch return the same category list, that branch stops
  splitting, whatever the depth setting says. Saturation is the
  real protection; depth is only permission to continue while new
  structure keeps appearing.
- **Per-layer caps.** Each layer caps enumeration queries per
  branch, deep queries per category, and pages opened per
  category. Caps are declared in Phase 0 and reported in the
  diagnostic. A deeper setting raises layers, never per-layer
  volume without limit.
- **Sequential page opens.** Pages open one at a time, never in
  parallel bursts, at every depth. Rate limits are the top open
  failure class; depth multiplies branches, so pacing is
  mandatory, and a rate-limited page is a named gap in the
  provisional ledger, not a retry storm.
- **Same appraisal every layer.** Seller taxonomies pollute deeper
  layers first. Source appraisal, status labels, and the
  spec-lock gate apply identically at depth 4 and depth 1.
- **Coverage gate still ends the round.** Deeper means a later
  gate, never no gate. Relations are verified at the parent gate
  where branches merge.

## Diagnostic reporting for depth

Log the tree, and the summary computes the depth:

```text
event mode full --target-depth 2
event category "shape"
event category "position"
event category "straight" --parent "shape"
event saturation "one axis, no subtypes" --category "position"
```

`computed_depth` is the deepest layer with nothing owed at or above
it. `deepest_branch` is the longest single branch. `depth_result` is
`reached`, `incomplete`, or `stopped early: nothing left to split`.
`depth_open_branches` names each category still to search or split,
and `category_tree` lists them all with layer, parent, and status.

Limit: the agent types the parent names. The check proves the tree is
complete and searched, not that a subcategory belongs to its parent.
The Phase 4 report states layers reached per category, where
saturation stopped each branch, and provisional count per layer.

## Offer more depth, never silently deepen

This is for going past the declared depth, never for stopping short
of it. At the coverage gate, when the data in hand is unclear or
inaccurate, the skill must offer a deeper round and wait: high
provisional ratio, relations still unverified, categories thin or
snippet-only, or branches stopped by the depth cap while still
splitting. The offer names what is unclear, which branches would
go deeper, and the estimated cost in queries, pages, and time.
Silently deepening past the declared depth is a scope violation;
refusing to offer when the evidence is thin is a coverage defect.

## Replay example: hairline at depth 2 (labelled replay, not live)

Known taxonomy from the original diagnosis, replayed to show the
mechanism, not a new live search. Depth 1 categorize returns
hairline types: straight, rounded/bell, widow's peak, M-shaped,
triangular, low, middle, high, uneven, cowlick, mature, receding.
That single list mixes three independent axes. Depth 2 recurses
per axis: shape (straight, bell/oval, widow's peak, M-shaped,
triangular), position (low, middle, high, with trichion to
glabella distance), and progression (juvenile, mature, receding,
with age and pattern stages). Each axis gets its own enumeration
queries ("hairline shape types", "hairline position low high",
"hairline mature receding stages"); when two queries per axis
return the same list, that axis saturates and stops. The depth 1
round missed this structure until chart images were supplied by
hand; depth 2 surfaces it in the categorize pass. Relations
between axes, for example position changing apparent shape, are
verified at the parent gate.

## Async backbone reporting

The backbone reports as events happen, not only at the end. The
agent emits an immediate notification, in the host conversation,
at each of these moments during the round:

- Phase boundaries: Phase 0 map written, category list built,
  deep search started per category, relations verified, coverage
  gate reached.
- Gap events: blocked, rate-limited, paywalled, or
  JavaScript-built page; snippet-only claim; category with no
  opened source.
- Provisional events: a claim marked provisional and entered in
  the ledger, with owner and due date.
- Saturation and depth events: branch saturated, soft cap
  warning issued, user go-ahead recorded as `depth_override`,
  offer of a deeper round.

Every notification is also a round log event at the moment it
happens: `scripts/round_log.py event phase "Phase 0 map written"`,
`event gap "..."`, `event provisional "..."`. A watcher follows
the round live with `scripts/round_log.py tail --follow`, which
prints each event as it is appended.

Honest limit: the skill defines the reporting contract and the
log tail. True push notification to a phone or another chat
depends on the host runtime; a skill cannot push by itself. Where
the host offers background messaging, notifications ride it;
where it does not, the tail log is the live record and the final
report must not pretend events were pushed.
