# Distribution, identity stamp, and version mapping

Installed skill copies go stale silently, a same-name copy can shadow
the real one, and deprecation cannot reach copies already installed.
One identity stamp answers all three.

## Identity stamp

Every distributed copy carries, in SKILL.md frontmatter and body:

- `origin`: canonical repository URL.
- `version`: semantic version of the skill content.
- `content_hash`: hash of the skill bundle, filled at packaging
  time; `placeholder-filled-at-packaging` in the source tree is a
  defect in a distributed copy.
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

## Channels

Copy-install, marketplace, directory, and registry layouts differ;
the stamp travels in every layout because it lives in SKILL.md
itself. Channel choice stays an owner decision recorded with its
layout consequences before first submission.
