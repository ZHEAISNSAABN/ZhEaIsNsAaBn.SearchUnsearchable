# SearchUnsearchable: Style Guide

This project adopts the Generalized Style Guide v2.3.3. Project rules below
add to it. Overrides and bypasses of generalized rules are listed under
"Generalized guide overrides" and nowhere else.

## Project facts

- **Packages:** none published; a skill (Markdown protocol) plus stdlib-only Python helper scripts
- **Python:** 3.10+ for helper scripts; CI runs 3.12/3.13
- **Layout:** skills/search-unsearchable/ is the shipped skill; scripts/ holds repo tools; tests/ is unittest
- **Feed:** GitHub only; MIT; public after maintainer review

## Project rules

Python rules are ST-PY-01..12 in guide section 34; cite the ID in
findings and name it in any OVERRIDE/BYPASS tag below.

- **Public API:** SemVer per package; `__init__.py` re-exports are the
  public surface, removals are breaking.
- **Dependencies:** zero runtime dependencies; helper scripts are stdlib only so any agent can run them
- **Typing:** annotations on public functions; external dicts/JSON are
  parsed into typed objects at the boundary, never passed raw.
- **Errors:** CLI helpers exit nonzero with a plain message on bad input; no silent fallbacks
- **Tests:** unittest style, `assertEqual(actual, expected)`; a bug fix
  ships with a regression test that fails before the fix.
- **Docs:** README and CHANGELOG ship with every package release.

## Generalized guide overrides

<!-- OVERRIDE ST-XXX-00 reason="..." -->
