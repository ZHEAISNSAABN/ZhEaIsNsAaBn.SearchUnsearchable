# Worked example: hairline taxonomy

A taxonomy-first search example, anonymized from the round that created
this protocol. The task: research natural hairline design for a
character, by age and gender, before modelling one.

## The failure shape

The broad command was translated into long single-case queries, for
example:

```text
female hairline shape aesthetics age 40 trichology natural hairline design women
```

That query returns clinic marketing pages about one case: rounded or
oval contour, softened temples, transplant design. It never returns
the category system, because no page ranks for all those keywords at
once except pages selling the case. Dozens of queries in this shape
produced confident single-case conclusions and no taxonomy. Categories
were missed until a human supplied chart images by hand.

## The taxonomy-first shape

Phase 0 orientation names the decision (a parameter system for
hairlines, not one haircut), the vocabulary (hairline, trichion,
glabella, temporal points), the classifiers (trichology, aesthetic
medicine, reference charts), and the relations to verify (shape versus
position, type versus age progression, edge character versus density).

Phase 1 enumeration, one short query:

```text
hairline types chart
```

First-page result: a 12-type list — straight, rounded or bell-shaped,
widow's peak, M-shaped, triangular, low, middle, high, uneven,
cowlick, mature, receding. One query, whole system. The same shape
works across domains: `hair type chart` returns the full 1A-4C grid;
`skin tone types undertone chart` returns depth and undertone as
separate axes.

Axes separated from that list before any single case is searched:

- **Shape:** straight, rounded, bell, oval, triangular, rectangular,
  widow's peak, M-shaped.
- **Position:** low, middle, high, with forehead height checks.
- **Progression:** juvenile to mature to receding, by age.
- **Edge and detail:** temporal peaks, sideburns, zone direction,
  edge gradient, asymmetry, cowlick.

Phase 2 then runs one focused query per relevant category, opening
pages and charts, reusing the exact category names above. Phase 3
verifies the relations: shape independent of position, progression
interacting with age, edge character independent of shape.

## Coverage gate snippet

```text
Categories found: shape (8), position (low/middle/high), progression
(juvenile/mature/receding), edge detail (temporal peaks, sideburns,
zone direction, edge gradient, asymmetry, cowlick).
Categories covered by the design: shape, position, progression, edge
gradient, asymmetry.
Deliberately left out: cowlick styling variants (styling layer, not
identity), transplant-design contours (seller category, not a natural
type).
Relations verified: shape independent of position; progression varies
with age; edge character independent of shape.
Provisional numbers at spec-lock: 0 unclassified.
```

The point is not hairlines. The point is that the category system
existed, was one short query away, and stayed invisible through dozens
of long ones.
