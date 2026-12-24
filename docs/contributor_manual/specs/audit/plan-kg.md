# Plan decisions — the knowledge graph and explore (lane milestone-audit-kg, 2026-12-03)

This file is the knowledge-graph and explore half of the milestone audit. It proposes milestone lines, tiers and spec
placements for the build order (the GitHub Project's milestones; snapshot `milestones.txt`); the milestone-audit lane owns the build order (the GitHub Project's milestones; snapshot `milestones.txt`) and the roadmap data (folded into the specs, #8514) and merges what it
accepts from here. Nothing below edits either file.

Sources: the manager's export of GitHub milestones and open issues (2026-12-03), the list of specs not named in
the build order (the GitHub Project's milestones; snapshot `milestones.txt`), and the specs themselves. Lanes: the builder queue is not visible from the worker, so every lane cell
reads "not known to the worker"; the manager fills it when it merges this file.

## How the counts were made

- Open and closed: the GitHub milestone's `open_issues` and `closed_issues` in the export.
- GAP and BROKEN: behaviour lines only, `grep -cE '^- \`[^\`]+\` — \*\*\[GAP\]'` (and the same for `[BROKEN]`) on the
  named spec. Tags in prose and in the tag legend are not counted, so these can be lower than the line in
  the build order (the GitHub Project's milestones; snapshot `milestones.txt`), which was counted earlier.
- Format: `## Build order` and `## Acceptance` headings present (`grep -c '^## Build order'`, `'^## Acceptance'`).

## Milestones on a build-order line

| Line | Milestone | GH | Tier | Open / closed | Spec (Also) | GAP / BROKEN | Build order | Acceptance | Lane | Finished |
|---|---|---|---|---|---|---|---|---|---|---|
| 17 | kg-readable-representation | 280 | 6 | 25 / 15 | kg/kg-paragraph-realisation.md (kg/kg-readable-representation.md) | 3/0 (4/7) | yes (no) | no | not known to the worker | no |
| 18 | kg-store-and-query | 358 | 6 | 4 / 3 | kg/kg-store-and-query.md | 11/0 | yes | no | not known to the worker | no |
| 19 | reconstruct-the-record | 366 | 6 | 10 / 0 | kg/reconstruct-the-record.md | 20/0 | yes | no | not known to the worker | no |
| 20 | kg-rendering | 360 | 6 | 7 / 1 | kg/kg-rendering.md | 16/4 | yes | no | not known to the worker | no |
| 21 | kg-confidence-and-provenance | 359 | 6 | 7 / 5 | kg/kg-confidence-and-provenance.md | 27/4 | yes | no | not known to the worker | no |
| 22 | people-and-lives | 368 | 6 | 18 / 0 | kg/people-and-lives.md (kg/ontological-layer.md) | 48/0 (13/0) | yes (built in people-and-lives' order) | no | not known to the worker | no |
| 23 | kg-tables | 287 | 6 | 42 / 17 | **add** Spec: kg/kg-tables.md (Also kg/kg-interactions.md) | 24/1 (7/0) | **no: convert** | no | not known to the worker | no |
| 24 | kg-entity-inspector | 288 | 6 | 16 / 3 | **add** Spec: kg/kg-entity-inspector.md | 16/2 | **no: convert** | no | not known to the worker | no |
| 25 | kg-enrichment | 299 | 6 | 15 / 8 | **add** Spec: kg/kg-enrichment.md | 6/0 | **no: convert** | no | not known to the worker | no |
| 29 | research-operations | 367 | 7 | 14 / 0 | ui/research-operations.md | 35/0 | yes | no | not known to the worker | no |
| 30 | concepts-and-terms | 369 | 7 | 17 / 0 | explore/concepts-and-terms.md (kg/hermeneutic-layer.md) | 44/0 (12/2) | yes (hermeneutic: no) | no | not known to the worker | no |
| 40 | explore | 323 | 7 | 15 / 0 | **add** Spec: explore/explore.md (Also the seven below) | 23/0 | yes (the seven: no) | no | not known to the worker | no |
| 41 | research | 294 | 7 | 43 / 7 | **add** Spec: ui/research.md | 27/8 | yes | no | not known to the worker | no |

Lines 23, 24, 25, 40 and 41 read "GAP - · BROKEN -" with no Spec today; the cells above are the proposed fill.

## New line

- **things-and-their-lives** — tier 6, placed directly after people-and-lives (line 22) · GAP 10 · BROKEN 0 · Spec:
  kg/things-and-their-lives.md (DRAFT) — exploring an archive from an object: kinds of thing, the object record from
  its mentions, transactions as sourced events, the provenance chain. Its Stage 1 waits for people-and-lives Steps 1.1,
  1.3 and 6.1. The milestone does not exist on GitHub yet; `issue-verdicts-kg-1.jsonl` asks the manager to create it and
  to file its four steps.

## Milestones not on a build-order line

| Milestone | GH | Open | Proposal |
|---|---|---|---|
| hermeneutic-layer | 311 | 4 (#4692, #4858, #4868, #4869) | Fold into the concepts-and-terms line, where kg/hermeneutic-layer.md is already the Also; move the four issues to concepts-and-terms and close the milestone with a comment naming it. The other choice is a tier-6 line of its own; folding keeps one milestone per area. |
| kg-interactions | 341 | 0 | Fold kg/kg-interactions.md into the kg-tables line as an Also (it specifies handling in the KG tables: drag, multi-select, right-click) and close the empty milestone with a comment naming kg-tables. |
| kg-lenses-and-the-inspector | 352 | 3 (#4978, #4422, #2020) | Retire into kg-entity-inspector: #4422 (Inspector attributes) and #2020 (entity panel provenance) move there; #4978 (the research layout) moves to research. Close with a comment naming both. |
| kg-entities-and-statements | none | — | Has a spec (kg/kg-entities-and-statements.md, Also kg/review-names-and-statements.md) and is "planned" in the tier-6 summary, but no GitHub milestone and no numbered line. For the milestone-audit lane: create the milestone and a tier-6 line ahead of kg-store-and-query, since people-and-lives Step 1.1 and things-and-their-lives wait on its Step 1.3. |
| project-gazetteer-and-names | none | — | Spec kg/project-gazetteer-and-names.md; its issue #5380 sits on source-model (the milestone-audit lane's). For the milestone-audit lane: either an Also on the kg-entities-and-statements line or on source-model's line. Not decided here. |

## Specs not named in the build order (the GitHub Project's milestones; snapshot `milestones.txt`) (kg/ and explore/)

| Spec | Decision | Line |
|---|---|---|
| explore/explore.md | in the plan: Spec | explore (40) |
| explore/connections-across-corpora.md | in the plan: Also; convert | explore (40) |
| explore/experiments-and-sharing.md | in the plan: Also; convert | explore (40) |
| explore/meaning.md | in the plan: Also; convert | explore (40) |
| explore/networks.md | in the plan: Also; convert | explore (40) |
| explore/place.md | in the plan: Also; convert | explore (40) |
| explore/tables-and-counts.md | in the plan: Also; convert | explore (40) |
| explore/time.md | in the plan: Also; convert | explore (40) |
| kg/kg-enrichment.md | in the plan: Spec; convert | kg-enrichment (25) |
| kg/kg-entities-and-statements.md | in the plan: Spec, once its line exists | kg-entities-and-statements (proposed) |
| kg/kg-entity-inspector.md | in the plan: Spec; convert | kg-entity-inspector (24) |
| kg/kg-interactions.md | folded: Also of kg-tables | kg-tables (23) |
| kg/kg-tables.md | in the plan: Spec; convert | kg-tables (23) |
| kg/project-gazetteer-and-names.md | in the plan: Also; convert; line left to the milestone-audit lane | kg-entities-and-statements or source-model |
| kg/review-names-and-statements.md | in the plan: Also | kg-entities-and-statements (proposed) |

## Spec format: what is left to convert

No `## Build order` heading: kg/hermeneutic-layer.md, kg/kg-enrichment.md, kg/kg-entity-inspector.md,
kg/kg-interactions.md, kg/kg-tables.md, kg/ontological-layer.md (its behaviours are built by people-and-lives' steps,
so it needs none), kg/project-gazetteer-and-names.md, explore/connections-across-corpora.md,
explore/experiments-and-sharing.md, explore/meaning.md, explore/networks.md, explore/place.md,
explore/tables-and-counts.md, explore/time.md, and kg/kg-readable-representation.md (its steps are in
kg/kg-paragraph-realisation.md).

No `## Acceptance` heading: every kg/ and explore/ spec except kg/things-and-their-lives.md.

The conversions go one or two milestones per landing, in line order: kg-tables with kg-interactions, then
kg-entity-inspector, then kg-enrichment, then the explore set.

## Placeholders still to file

- #NEW-T1..T4 (kg/things-and-their-lives.md), #NEW-P8 and #NEW-P9 (people-and-lives Steps 6.1 and 6.2; #NEW-P9 is also
  cited in kg/hermeneutic-layer.md and kg/ontological-layer.md), #NEW-C1 and #NEW-C2 (concepts-and-terms Steps 5.1 and
  5.2): requested in `issue-verdicts-kg-1.jsonl`. Swap each for its number once filed.
- Bare #NEW-4, 5, 6, 7, 8, 9, 11, 12, 13, 14 and 19 are cited from explore/concepts-and-terms.md, explore/networks.md,
  explore/place.md, explore/tables-and-counts.md, explore/time.md, kg/kg-confidence-and-provenance.md,
  kg/kg-entities-and-statements.md, kg/kg-tables.md, kg/ontological-layer.md, kg/people-and-lives.md and
  kg/things-and-their-lives.md. A bare number does not name one step: the same numbers are used by unconnected series
  in source/structured-data.md, source/attributes-and-prototypes.md, source/maps-and-georeference.md,
  source/catalogue-export.md, ui/catalogue-table.md, source/sharing-two-macs.md and the "Issues to file" table of
  kg/kg-entities-and-statements.md (whose NEW-1..NEW-9 are its language steps, not the card behaviours that cite #NEW-4..8
  in the same file). `git grep -nE '^→ #NEW-[0-9]+$'` finds no build-order step anchoring any of them. The behaviours
  they cite are the structured-data and entity-card family the milestone-audit lane files; when it files them, each
  kg/ and explore/ line takes the number of the issue whose step lists that behaviour, not the bare number.
