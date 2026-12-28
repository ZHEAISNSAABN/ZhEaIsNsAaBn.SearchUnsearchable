# Migrating to 2.3.9: consumer packet

2.3.9 makes evidence checks harder to fake. Three behaviour changes
break consumers that relied on the old, quieter behaviour. Each one
is deliberate; none is weakened to keep old calls passing. Update
validators and recorded rounds before promoting 2.3.9 to Prod, not
after.

## 1. Missing provisional ledger now fails the spend gate

`provisional_ledger.py check` exits 2 when no ledger file exists.
Before, a missing ledger passed silently, so skipping the ledger
looked identical to having no provisional claims.

- Consumers with provisional claims: keep the ledger, no change.
- Consumers with none: pass `--allow-missing`. That flag is the
  caller declaring "no provisional claims", a recorded decision
  instead of an accident.
- Normal search is unaffected; the check runs only at a spend or
  spec-lock gate.

## 2. robots.txt failures fail closed

A robots.txt that returns 401, 403, or 5xx, or cannot be reached,
now means "do not fetch". Before, extraction could proceed. Expect
more pages to land as named blocked gaps; that is the honest result,
not a regression to route around.

## 3. Unsigned hook-mode logs fail evidence

Hook mode now requires recorder-signed events. Rounds recorded
before 2.3.9 have no signatures and fail `hook_evidence_source`;
they read as provisional. Re-record rounds whose evidence must stay
clean (for example BrandingMaker naming/logo rounds feeding a kit
decision). Do not back-sign old logs: a signature added after the
fact proves nothing.

## What the signature does and does not prove

The recorder signs events with a key under `~/.search-unsearchable/`.
That is tamper-evident, not proof: it stops an agent typing a
`hook_recorder` label, and it does not stop an agent that reads the
key file. Store and README wording must keep that limit; never
describe signed evidence as verified proof of execution.

## Hooks on Windows

`hooks/hooks.json` now calls the skill's
`scripts/hooks/run_hook.sh` launcher, which probes for a working
interpreter: `python3`, then `python`, then `py -3`, skipping the
Microsoft Store `python3` placeholder. The gate's exit code is
preserved exactly. If no interpreter works, the launcher fails
loudly and the round stays provisional. Git Bash is required on
Windows: Claude Code runs shell hooks in Git Bash and falls back
to PowerShell without it, where `sh` is usually unavailable, so
the hooks will not run. Still owed: one live Claude Code session
on Windows proving the registered hooks fire end to end (stuffed
search denied during a round, normal search recorded with a
signature, search outside a round not blocked); launcher
selection is unit-tested with simulated PATH setups only.

## Promotion checklist (owner)

1. Merge the stacked blocker PR, then PR #23 into Dev.
2. Promote Dev to UAT to Prod with the usual merge taps; sync the
   installed copy from Prod.
3. Store pin: the marketplace catalog still pins 2.3.6. It cannot
   pin 2.3.9 before the merged Prod commit exists. After Prod,
   open the store entry PR pinning 2.3.9 to the full Prod SHA,
   closing the stale-pin gap in the same train.
4. Notify consumers (BrandingMaker naming/logo, Publish skills)
   with this packet before the store promotion lands.
5. Release bundle: the first `v*` tag is the first real run of
   the release workflow. Dry-run evidence (local package build,
   verify, SHA-256) is in the stacked PR; treat the first tag as
   a test and check the published zip and checksum before
   announcing it.
