# SearchUnsearchable on any agent

A taxonomy-first search skill for AI agents. The core protocol is
tool-neutral; any agent with web search and page reading can run it.

## Install (under a minute)

Pick whichever your platform supports:

- **Skill or instruction file:** register
  `skills/search-unsearchable/SKILL.md` as a skill, keeping the
  frontmatter `name` and `description` so the platform can trigger it
  on research tasks.
- **System prompt or project instructions:** paste the protocol text
  (everything below the frontmatter) into the agent's standing
  instructions.
- **Per-task prompt:** paste the protocol at the top of a research
  request and name the decision the research serves.

Keep the whole `skills/search-unsearchable/` folder reachable: the
protocol calls its `scripts/` and `references/`. An agent that cannot
run Python cannot produce the diagnostic, so its rounds are provisional.

## Tool mapping

- Search: short enumeration queries first ("X types chart",
  "X categories"), then one focused query per category. Never paste
  the whole task into one query.
- Page reading: open result pages. A category counts as found only
  from an opened page or chart, never from a snippet.
- Image or chart search, if available: run it on visual topics and
  keep each chart's source page. If unavailable, search the chart name
  and open the carrying page.
- Parallel workers, if available: one per category or axis, same
  output fields, diagnostic counts returned. If unavailable, run the
  categories sequentially; the protocol does not change.
- No search tool at all: the protocol cannot run. Say so plainly
  instead of answering from memory dressed as research.
