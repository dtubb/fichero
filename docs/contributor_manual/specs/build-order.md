# Build order — which milestone the harness works, top to bottom

> ONE ordered list, read by `builder milestone`, `builder queue` and the loop (spec `harness/issues-and-labels.md`): the
> harness briefs the first milestone here that still has open issues, unless a person names one. The owner orders the whole
> list, by dragging it in the console (`builder status`, Milestones), which commits this file on branch `build-order` as a
> tiny batch the loop checks and lands; the order the loop uses is the landed one. `builder triage --order` proposes
> additions at the end, as a diff, never writes it. `Parked` is not ordered: buckets and lists that are not milestones.
>
> Ordered 2026-12-01 (manager, for the owner): the snowball order, one tier finished before the next. Seven tiers, then
> three standing tracks that run beside every tier. Within a tier the milestones go fewest open `[GAP]` and `[BROKEN]`
> first. The master plan's section 1.0 lists five milestones, with structured data before reading and recipes; this
> file puts it sixth, as the tiers below say.

## Format

The builder chooses work from this file by itself, so the format is fixed:

- Tiers: one bullet per tier, in order: `- tier <N> · <name> · planned: <names or none>`. `planned` names
  milestones the tier will hold that are not on GitHub yet (`roadmap.yaml` plans them); they get no line in the In order
  list until they exist.
- Standing tracks: one bullet per track: `- track <id> · <name> · milestone: <name or none> · <how it is worked>`.
- In order: one numbered line per milestone, every tier's milestones in tier order, then the tracks' milestones:

  `<n>. ` + the milestone in backticks + ` — <tier N | track id> · GAP <g> · BROKEN <b>[ · Spec: <path>][ · Also: <path>, <path>] — <text>`

  `GAP` and `BROKEN` count the behaviour bullets tagged `[GAP]` or `[BROKEN]` (`issue_reconcile.parse_bullets`, the
  bullet's first tag) in the line's `Spec` and `Also` files; `-` when the line names no spec. `Spec` is the one spec
  whose build order places the milestone's issues (`builder milestone`); `Also` lists the others it owns. Paths are
  under `docs/contributor_manual/specs/`. The text after the last ` — ` is for people; it has no backticks and no
  `Spec:`. Within a tier the lines go fewest `GAP` + `BROKEN` first, ties in the order they had; `-` lines go last.
- Parked: bullets, not ordered.

A console reorder keeps each line's text, so a line dragged into another tier keeps its old tag until it is edited.
Counts of 2026-12-01; recount when a spec's tags change.

## Tiers

- tier 1 · the source model: documents, pages, the segment store, attributes and kinds · planned: none
- tier 2 · the runner and Activity: the job queue, recipe runs, pause and resume, the Activity pane · planned: none
- tier 3 · segments: geometry, readings and the segment editor · planned: segments-and-geometry, segment-editor, segment-representations (their issues sit on source-model meanwhile)
- tier 4 · reading: read any hand, the readers, ground truth scored on the marked pages · planned: none
- tier 5 · recipes: the Recipe Designer and recipe runs, in the words recipe, step and tool · planned: recipes-window
- tier 6 · structured data and the knowledge graph: entries, entity cards on the attributes system, the graph · planned: structured-data, attributes-and-prototypes, kg-entities-and-statements
- tier 7 · the rest: sharing, import, search, export, explore, the shell, engine and providers, testing and release · planned: none

## Standing tracks

- track builder-speed · builder speed and the one-path removals (architecture/one-path.md) · milestone: Builder · its own lane beside every tier (roadmap.yaml phase builder)
- track reds-on-integration · the reds on integration · milestone: none · a red on integration comes back as a brief to the lane that made it
- track owner-bugs · the owner's bugs · milestone: none · the owner-bugs lane of the queue

## In order

1. `source-model` — tier 1 · GAP 153 · BROKEN 2 · Spec: source/source-model.md · Also: source/segment-metadata.md, source/segment-actions.md, source/ground-truth.md, source/segments-and-geometry.md, source/readings-and-apparatus.md, source/languages-scripts-signs.md, source/formats-and-training.md, ui/layers-on-the-source.md — the source model: documents, pages, the segment store, attributes and kinds. The segment issues (tier 3) sit here too until the segment milestones exist on GitHub (master plan, section 1)
2. `recipes-run` — tier 2 · GAP 18 · BROKEN 0 · Spec: source/recipes-run.md · Also: compute/runner-reliability.md — the runner: a recipe run from Start to the summary, and how any run (recipe or workflow) fails, pauses and goes on
3. `activity` — tier 2 · GAP 35 · BROKEN 0 · Spec: ui/activity-pane.md — the Activity pane and window, the one job model; a recipe run is one top row with its steps and jobs beneath it
4. `image-enhancement` — tier 4 · GAP 4 · BROKEN 0 · Spec: source/image-enhancement.md — the pages made fit to read (Step 1.1 landed first)
5. `readers-measured` — tier 4 · GAP 17 · BROKEN 4 · Spec: source/readers.md — each reader measured per script, the default chosen from the measures (2026-11-20 review)
6. `read-any-hand` — tier 4 · GAP 48 · BROKEN 0 · Spec: source/read-any-hand.md · Also: compute/correct-measure-distil.md — flagship: the blind-hands benchmark, the held-out split, calibration; Stage 0 is two weeks of measurement with no product code. The shared contract correct, measure, distil (Steps 1.1 to 4.2) is built first; then this spec's Step 1.5 and Step 2.6
7. `recipe-designer` — tier 5 · GAP 9 · BROKEN 0 · Spec: source/wide-onboarding.md — wide onboarding; the recipe phases R1 to R5 go into its build order first
8. `workflow-node-config` — tier 5 · GAP 8 · BROKEN 4 · Spec: ui/workflow-node-config.md — a step's tool and its settings
9. `workflows` — tier 5 · GAP 20 · BROKEN 9 · Spec: ui/workflows.md — the recipe editor and bar (the old word is workflow)
10. `kg-readable-representation` — tier 6 · GAP 3 · BROKEN 0 · Spec: kg/kg-paragraph-realisation.md — the buildable steps sit in the realisation spec; the rulings stay in kg/kg-readable-representation.md
11. `kg-store-and-query` — tier 6 · GAP 13 · BROKEN 0 · Spec: kg/kg-store-and-query.md — one link table of names, statement ends as ids, counts in SQL, bounded walks (2026-11-20 review)
12. `reconstruct-the-record` — tier 6 · GAP 20 · BROKEN 0 · Spec: kg/reconstruct-the-record.md — flagship: the cross-archive check set first, then the graph of people, places and events measured on it (correct, measure, distil: Step 0.4 and Step 2.4)
13. `kg-rendering` — tier 6 · GAP 16 · BROKEN 4 · Spec: kg/kg-rendering.md — the graph drawn, inspected and read (2026-11-20 review)
14. `kg-confidence-and-provenance` — tier 6 · GAP 28 · BROKEN 6 · Spec: kg/kg-confidence-and-provenance.md — what a confidence means, where it came from, the extractor taught on this Mac (2026-11-20 review)
15. `people-and-lives` — tier 6 · GAP 48 · BROKEN 0 · Spec: kg/people-and-lives.md — exploring an archive from a person: the person record, the biography from fragments, the stitch bench, the life band; kinds of thing and relation in kg/ontological-layer.md (correct, measure, distil: Step 3.4 and Step 5.2)
16. `kg-tables` — tier 6 · GAP - · BROKEN - — knowledge and finding
17. `kg-entity-inspector` — tier 6 · GAP - · BROKEN - — knowledge and finding
18. `kg-enrichment` — tier 6 · GAP - · BROKEN - — knowledge and finding
19. `cloud-permission-and-spend` — tier 7 · GAP 1 · BROKEN 0 · Spec: ai/cloud-permission-and-spend.md — caps in Settings, images to the cloud, a refusal with a way through
20. `Sharing & Pairing — Dead-Simple UX` — tier 7 · GAP 5 · BROKEN 0 · Spec: source/sharing-two-macs.md — spec APPROVED with 27 steps; rename the milestone to sharing-two-macs when triage runs
21. `export-roundtrip` — tier 7 · GAP 10 · BROKEN 1 · Spec: export/exporter.md — what is exported comes back on import (2026-11-20 review)
22. `importer` — tier 7 · GAP 26 · BROKEN 1 · Spec: importer/importer.md — getting material in
23. `research-operations` — tier 7 · GAP 35 · BROKEN 0 · Spec: ui/research-operations.md — the research pilot: the builder drives it through the Fichero MCP now (Stage 0); then leads, steps, the brief, catalogue adapters and the Pi and Claude Code hook-up
24. `concepts-and-terms` — tier 7 · GAP 44 · BROKEN 0 · Spec: explore/concepts-and-terms.md — exploring an archive from a word or an idea; the historian's layer in kg/hermeneutic-layer.md (correct, measure, distil: Step 1.6 and Step 3.7)
25. `search-correct-and-fast` — tier 7 · GAP 50 · BROKEN 21 · Spec: ui/search.md — search that finds what it says and answers in time (2026-11-20 review)
26. `undo-trash-rollback` — tier 7 · GAP - · BROKEN - — the data model and getting material in
27. `panes-workspaces` — tier 7 · GAP - · BROKEN - — the shell
28. `modes-to-panes` — tier 7 · GAP - · BROKEN - — the shell
29. `library-view-modes` — tier 7 · GAP - · BROKEN - — the shell
30. `sidebar-crud` — tier 7 · GAP - · BROKEN - — the shell
31. `menus-and-commands` — tier 7 · GAP - · BROKEN - — the shell
32. `preview-surface` — tier 7 · GAP - · BROKEN - — the shell
33. `reader-view` — tier 7 · GAP - · BROKEN - — the shell
34. `search` — tier 7 · GAP - · BROKEN - — knowledge and finding
35. `explore` — tier 7 · GAP - · BROKEN - — knowledge and finding
36. `research` — tier 7 · GAP - · BROKEN - — knowledge and finding
37. `ai-settings` — tier 7 · GAP - · BROKEN - — engine and providers
38. `remote-compute` — tier 7 · GAP - · BROKEN - — engine and providers
39. `transport-http-uds` — tier 7 · GAP - · BROKEN - — engine and providers
40. `engine-startup-lifecycle` — tier 7 · GAP - · BROKEN - — engine and providers
41. `audited-action-layer` — tier 7 · GAP - · BROKEN - — engine and providers
42. `observable-data-layer` — tier 7 · GAP - · BROKEN - — engine and providers
43. `export-pipeline` — tier 7 · GAP - · BROKEN - — output
44. `historical-text-normalization` — tier 7 · GAP - · BROKEN - — output
45. `test-environment-contract` — tier 7 · GAP - · BROKEN - — testing and release
46. `ui-testing-strategy` — tier 7 · GAP - · BROKEN - — testing and release
47. `ui-test-harness` — tier 7 · GAP - · BROKEN - — testing and release
48. `release-and-versioning` — tier 7 · GAP - · BROKEN - — testing and release
49. `Builder` — track builder-speed · GAP 149 · BROKEN 10 · Spec: harness/building-fichero-locally.md — the harness itself (the milestone was dev-workflows in this file and dev-orchestration-harness on GitHub until the Phase 0 batch); worked beside every tier, with the one-path removals (architecture/one-path.md)

## Parked

- `Next release` (98 issues) and `cand 16` (18) — grab-bags, not specs: triage files each issue into its spec's milestone and these close.
- `Bugs - *`, `Performance - *`, `Lint - Structural Debt - *` — ops buckets, worked by bug and priority, never as a lane.
- `UX - *`, `Engine - *`, `App - *`, `Developer - *`, `Hygiene & Structure - *`, `SwiftUI/Engine - *`, `Mac App Store — *`, `Testing Overhaul — *`, `Inspector View`, `Library View`, `Keyboard Navigation`, `Search View - *`, `Sidebar & Launch Performance` — older area buckets, not specs: worked by bug and priority (lead ruling 2026-11-02).
- `cand 14`, `Later (post-release)`, `iPhone`, `HF`, `ACENet` — not worked now (lead ruling 2026-11-02).
