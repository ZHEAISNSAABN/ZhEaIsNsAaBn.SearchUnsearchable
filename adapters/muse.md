# SearchUnsearchable on Muse

A taxonomy-first search skill for AI agents, installed as a Muse
custom skill.

## Install (under a minute)

1. Create the folder `search-unsearchable` inside your Muse
   custom-skills folder.
2. Copy everything in `skills/search-unsearchable/` into it, including
   `references/` and `scripts/`, which the protocol calls. Muse skills
   keep instructions in `SKILL.md` with no frontmatter requirement, so
   either keep the frontmatter block or remove it; the protocol text is
   the same.
3. Add a `skill.yaml` beside it so the skill is discoverable:

   ```yaml
   name: search-unsearchable
   title: SearchUnsearchable
   description: Taxonomy-first search skill for AI agents. Orient with a Phase 0 map, enumerate categories with short queries, deep-search one category at a time opening pages, verify relations, end with a coverage gate and counted diagnostic.
   category: Work and knowledge
   include_in_prompt: true
   ```

   `include_in_prompt: true` lists the skill in every conversation,
   which matters because research rounds start without anyone
   remembering to ask for a search protocol.
4. Verify with skill search for "taxonomy-first search categories
   chart"; this skill should be the top hit.

## Tool mapping

- Web search: run the short enumeration and per-category queries.
- Page reading: open top result pages and read them; snippets never
  count a category as found.
- Image search: run it for the chart on visual topics, for example
  "hairline types chart", and keep the source page of every chart
  relied on.
- Delegation: one worker per category or axis, each brief carrying the
  Phase 0 map, the category list, and the diagnostic-count return
  requirement.
