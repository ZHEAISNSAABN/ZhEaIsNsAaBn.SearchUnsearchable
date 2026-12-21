# SearchUnsearchable on Claude Code

A taxonomy-first search skill for AI agents, installed as a Claude Code
skill. The `SKILL.md` frontmatter (`name`, `description`) is already in
the shape Claude Code expects.

## Install (under a minute)

Personal install, available in every project:

```bash
mkdir -p ~/.claude/skills/search-unsearchable/references
cp skills/search-unsearchable/SKILL.md ~/.claude/skills/search-unsearchable/
cp skills/search-unsearchable/references/diagnostic.md \
  ~/.claude/skills/search-unsearchable/references/
```

Or project install, shared with the repository: copy the same files
under `.claude/skills/search-unsearchable/` in the project instead.

Invoke it by name, or let the description trigger it: ask for research
you will design or build from, in a domain with named types or charts,
and check that the first output is a Phase 0 orientation map.

## Tool mapping

- Web search tool: the short enumeration and per-category queries.
- Web fetch tool: open top result pages and read them; snippets never
  count a category as found.
- Image or chart search: if your setup has one, run it for the chart
  on visual topics; otherwise search for the chart by name and open the
  page that carries it.
- Subagents: one worker per category or axis, each brief carrying the
  Phase 0 map, the category list, and the diagnostic-count return
  requirement.
