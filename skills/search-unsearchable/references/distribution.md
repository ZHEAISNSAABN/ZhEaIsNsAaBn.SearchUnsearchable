# Distribution, identity stamp, and version mapping

Installed skill copies go stale silently, a same-name copy can shadow
the real one, and deprecation cannot reach copies already installed.
One identity stamp answers all three.

## Identity stamp

Every distributed copy carries, in SKILL.md frontmatter and body:

- `origin`: canonical repository URL.
- `version`: semantic version of the skill content.
- `content_hash`: hash of the skill bundle, filled at packaging
  time. `placeholder-filled-at-packaging` is normal in a plugin or
  git install, where the commit is the identity, and a defect in a
  bundle zip. `scripts/verify_copy.py` checks a zip or unpacked copy;
  a match shows completeness, and the release SHA-256 shows origin.
- `tombstone`: absent while live; when deprecated, the stamp gains
  `tombstone: <date> superseded-by <origin or none>` and the body
  opens with that notice, so any copy that is ever re-read announces
  itself dead instead of silently serving old protocol.

## Stale-copy check

Before relying on an installed copy, compare its stamp with origin:
same origin, older version or different hash means stale; different
origin with the same skill name means shadowing, report it, never
merge the two silently. No stamp at all means unknown provenance:
treat claims from it as provisional until reinstalled from origin.

## Branch to version mapping

- `Dev`: unreleased work, version suffix `-dev`, never distributed.
- `UAT`: release candidate, version suffix `-rc.N`, test installs
  only, named as candidate wherever reported.
- `Prod`: released content; the version in the stamp is the
  release version, and a Prod merge is not a public release by
  itself. Publishing, flipping visibility, or submitting to a
  directory is a separate explicit act by the owner, never an
  auto-publish side effect of a merge.

## Channels: decision matrix (2026-12-23)

| Channel | Layout | Update path | Discoverability | Cost/risk |
|---|---|---|---|---|
| Bundle fetch (primary) | Versioned zip, skill folder + requirements + licence + IDENTITY.json hash stamp | Consumer re-fetches pinned version, verifies hash, re-pins explicitly | Repository README and release notes | Owner builds bundle per release; no third-party gate |
| Public repository fetch (primary) | Clone or raw fetch of Prod branch | Consumer pulls, stamp check detects stale copy | Search engines, GitHub topics | Branch content must stay release-clean |
| Copy-install (supported) | Skill folder copied into host skills directory | Manual re-copy; stale check is the only guard | None beyond source | Silent staleness, shadowing risk |
| Marketplace submission (trigger) | Host-specific manifest wrapping same skill folder | Marketplace update channel, if host provides one | Marketplace search | Review gate, host layout drift, account obligation |
| Directory listing (trigger) | Listing metadata pointing at origin | Listing edits only; content updates at origin | Directory search | Listing can outlive content, tombstone must reach listing |

Recommendation: bundle fetch plus public repository fetch are the
primary channels. They need no signup, no review gate, and the
stamp (bundle) or the commit (git) identifies each copy. Marketplace or
directory submission happens only on a trigger: measured demand
from that host's users, or a consumer that can only install
through that channel. No channel auto-publishes; a Prod merge is
never a submission. The stamp travels in every layout because it
lives in SKILL.md itself.
