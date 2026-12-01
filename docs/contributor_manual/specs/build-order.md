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
>
> Placed 2026-12-01 (owner, by the manager): the engine milestones the source model stands on come earlier. Startup, the
> transport, the audited action layer, the observable data layer, undo and trash, and the importer join tier 1;
> segment-representations goes to tier 3; test-environment-contract and the engine's bug and speed buckets go to the standing
> tracks. Each line's text says why it sits where it does, from its open issues of that day.
>
> Answered 2026-12-01 (owner, questions 31 to 52 in `roadmap/questions.yaml`, the master plan's section 0.1): the tier 1
> engine milestones are approved in intent; capture (#373) is a new milestone with its own spec, planned in tier 7; the
> lines below carry the rulings on their issues.

## Format

The builder chooses work from this file by itself, so the format is fixed:

- Tiers: one bullet per tier, in order: `- tier <N> · <name> · planned: <names or none>`. `planned` names
  milestones the tier will hold that are not on GitHub yet (`roadmap.yaml` plans them); they get no line in the In order
  list until they exist.
- Standing tracks: one bullet per track: `- track <id> · <name> · milestone: <names, comma-separated, or none> · <how it is worked>`.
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

- tier 1 · the source model and the engine under it: documents, pages, the segment store, attributes and kinds; launch, the transport, audited writes, live updates, undo and trash, getting pages in · planned: none
- tier 2 · the runner and Activity: the job queue, recipe runs, pause and resume, the Activity pane · planned: none
- tier 3 · segments: geometry, readings and the segment editor · planned: segments-and-geometry, segment-editor (their issues sit on source-model meanwhile)
- tier 4 · reading: read any hand, the readers, ground truth scored on the marked pages · planned: none
- tier 5 · recipes: the Recipe Designer and recipe runs, in the words recipe, step and tool · planned: recipes-window
- tier 6 · structured data and the knowledge graph: entries, entity cards on the attributes system, the graph · planned: structured-data, attributes-and-prototypes, kg-entities-and-statements
- tier 7 · the rest: sharing, search, export, explore, the shell, engine and providers, testing and release · planned: capture (#373: one audited capture path for the person and the researcher agent, with its own spec)

## Standing tracks

- track builder-speed · builder speed and the one-path removals (architecture/one-path.md) · milestone: Builder, test-environment-contract · its own lane beside every tier (roadmap.yaml phase builder): slow tests nightly, a fast tier per step, GitHub Actions and Xcode Cloud taking checks within the [ci] caps, runners flat out, limited by swap (owner 2026-12-01)
- track reds-on-integration · the reds on integration · milestone: none · a red on integration comes back as a brief to the lane that made it
- track owner-bugs · the owner's bugs · milestone: none · the owner-bugs lane of the queue
- track engine-bugs · the engine's bugs, log errors and speed · milestone: Bugs - Testing - Lint - Engine, Bugs - Log Errors, Performance - Engine · by bug and priority, one issue at a time, beside every tier; litellm and botocore dropped if unused (#3929, owner 2026-12-01); speed by the method of harness/performance-sweep.md. Buckets, so no In order line

## In order

1. `observable-data-layer` — tier 1 · GAP 2 · BROKEN 2 · Spec: harness/observable-data-layer.md — live updates that reach every window: the change hub emits under a key no window subscribes to (#6309), two windows on one library share one claim scope (#4913), panes call the generated client past their store (#4825, #3677); every pane the source model fills reads through this
2. `transport-http-uds` — tier 1 · GAP 8 · BROKEN 0 · Spec: transport/transport-http-uds.md — how the app reaches the engine: the startup flash of Can't Reach the Server (#4560), the respawn loop against a foreign engine (#4561), no contract test for the in-process transport (#4790); every request rides on it. Its iPhone and iPad issues (#3278, #3279, #3281, #3282) are tier 7 work in this milestone
3. `audited-action-layer` — tier 1 · GAP 8 · BROKEN 2 · Spec: harness/audited-action-layer.md — every write through one audited action: about 25 kg routes still bypass it (#4831), cross-thread writes race (#2508), the audit chain is never verified (#5792), the actor falls back to system (#3129; owner 2026-12-01: a request with no user is refused); undo and the record stand on it. The chat, App Intents and AppleScript doors (#1847, #3304, #5262) are tier 7 work in this milestone; the chat may change data, with a confirm (#1847, owner 2026-12-01)
4. `engine-startup-lifecycle` — tier 1 · GAP 18 · BROKEN 1 · Spec: harness/engine-startup-lifecycle.md — the app owns the engine (#3947): launch in seconds, not 24 to 36 (#5228, #4538), a library opens as one state machine (#3989), a new window keeps its session (#3362), a crash on launch (#5628), the engine never kept warm between launches (#5272, owner 2026-12-01); nothing in any tier runs if launch does not
5. `importer` — tier 1 · GAP 26 · BROKEN 1 · Spec: importer/importer.md — getting pages in, which the source model holds: folder, Dock and PDF drops (#4182, #1328, #2386), ALTO paired with its image (#5220), originals relinked (#6733, #6828), PyMuPDF replaced by pypdfium2 and pypdf now, as an early step (#4609, owner 2026-12-01). Its capture, clip and 100,000-image issues (#2353, #2364, #2380, #5544, #4203) are tier 7 work in this milestone; #5544 is split (owner 2026-12-01)
6. `undo-trash-rollback` — tier 1 · GAP 114 · BROKEN 0 · Spec: safety/undo-trash-rollback.md · Also: safety/undo.md, safety/trash.md, safety/safety-net.md, safety/the-record.md, safety/run-take-back.md, safety/versions-and-restore.md, ui/undo-everywhere.md — taking things back, so a wrong edit to the source model is never final; the safety specs fold into one current spec (owner 2026-12-01): the spec slices (#5242 to #5247, #5657, #5658) are DRAFT and come first, then the build (#5659), a merge that cannot be undone (#5129) and a coverage check that measures nothing (#5109)
7. `source-model` — tier 1 · GAP 153 · BROKEN 2 · Spec: source/source-model.md · Also: source/segment-metadata.md, source/segment-actions.md, source/ground-truth.md, source/segments-and-geometry.md, source/readings-and-apparatus.md, source/languages-scripts-signs.md, source/formats-and-training.md, ui/layers-on-the-source.md — the source model: documents, pages, the segment store, attributes and kinds; #5906 first (owner 2026-12-01). The segment issues (tier 3) sit here too until the segment milestones exist on GitHub (master plan, section 1)
8. `recipes-run` — tier 2 · GAP 18 · BROKEN 0 · Spec: source/recipes-run.md · Also: compute/runner-reliability.md — the runner: a recipe run from Start to the summary, and how any run (recipe or workflow) fails, pauses and goes on
9. `activity` — tier 2 · GAP 35 · BROKEN 0 · Spec: ui/activity-pane.md — the Activity pane and window, the one job model; a recipe run is one top row with its steps and jobs beneath it
10. `segment-representations` — tier 3 · GAP 12 · BROKEN 1 · Spec: source/segment-representations.md — tier 3, not tier 1: none of its 17 issues adds to the segment store; seven read what the store holds (list, representations, transcriptions, CLI and MCP get: #4762 to #4767) and the rest are the editor and the overlays (#6734 to #6739, #6725, #4890, #4418), the segments' geometry and renditions. Owner 2026-12-01: slice 0 is approved; the milestone may merge into source-model
11. `image-enhancement` — tier 4 · GAP 4 · BROKEN 0 · Spec: source/image-enhancement.md — the pages made fit to read (Step 1.1 landed first)
12. `readers-measured` — tier 4 · GAP 17 · BROKEN 4 · Spec: source/readers.md — each reader measured per script, the default chosen from the measures (2026-11-20 review)
13. `read-any-hand` — tier 4 · GAP 48 · BROKEN 0 · Spec: source/read-any-hand.md · Also: compute/correct-measure-distil.md — flagship: the blind-hands benchmark, the held-out split, calibration; Stage 0 is two weeks of measurement with no product code. The shared contract correct, measure, distil (Steps 1.1 to 4.2) is built first; then this spec's Step 1.5 and Step 2.6
14. `recipe-designer` — tier 5 · GAP 9 · BROKEN 0 · Spec: source/wide-onboarding.md — wide onboarding; the recipe phases R1 to R5 go into its build order first
15. `workflow-node-config` — tier 5 · GAP 8 · BROKEN 4 · Spec: ui/workflow-node-config.md — a step's tool and its settings
16. `workflows` — tier 5 · GAP 20 · BROKEN 9 · Spec: ui/workflows.md — the recipe editor and bar (the old word is workflow)
17. `kg-readable-representation` — tier 6 · GAP 3 · BROKEN 0 · Spec: kg/kg-paragraph-realisation.md — the buildable steps sit in the realisation spec; the rulings stay in kg/kg-readable-representation.md
18. `kg-store-and-query` — tier 6 · GAP 13 · BROKEN 0 · Spec: kg/kg-store-and-query.md — one link table of names, statement ends as ids, counts in SQL, bounded walks (2026-11-20 review)
19. `reconstruct-the-record` — tier 6 · GAP 20 · BROKEN 0 · Spec: kg/reconstruct-the-record.md — flagship: the cross-archive check set first, then the graph of people, places and events measured on it (correct, measure, distil: Step 0.4 and Step 2.4)
20. `kg-rendering` — tier 6 · GAP 16 · BROKEN 4 · Spec: kg/kg-rendering.md — the graph drawn, inspected and read (2026-11-20 review)
21. `kg-confidence-and-provenance` — tier 6 · GAP 28 · BROKEN 6 · Spec: kg/kg-confidence-and-provenance.md — what a confidence means, where it came from, the extractor taught on this Mac (2026-11-20 review)
22. `people-and-lives` — tier 6 · GAP 48 · BROKEN 0 · Spec: kg/people-and-lives.md — exploring an archive from a person: the person record, the biography from fragments, the stitch bench, the life band; kinds of thing and relation in kg/ontological-layer.md (correct, measure, distil: Step 3.4 and Step 5.2)
23. `kg-tables` — tier 6 · GAP - · BROKEN - — knowledge and finding
24. `kg-entity-inspector` — tier 6 · GAP - · BROKEN - — knowledge and finding
25. `kg-enrichment` — tier 6 · GAP - · BROKEN - — knowledge and finding
26. `cloud-permission-and-spend` — tier 7 · GAP 1 · BROKEN 0 · Spec: ai/cloud-permission-and-spend.md — caps in Settings, images to the cloud, a refusal with a way through
27. `Sharing & Pairing — Dead-Simple UX` — tier 7 · GAP 5 · BROKEN 0 · Spec: source/sharing-two-macs.md — spec APPROVED with 27 steps; rename the milestone to sharing-two-macs when triage runs
28. `export-roundtrip` — tier 7 · GAP 10 · BROKEN 1 · Spec: export/exporter.md — what is exported comes back on import (2026-11-20 review)
29. `research-operations` — tier 7 · GAP 35 · BROKEN 0 · Spec: ui/research-operations.md — the research pilot: the builder drives it through the Fichero MCP now (Stage 0); then leads, steps, the brief, catalogue adapters and the Pi and Claude Code hook-up
30. `concepts-and-terms` — tier 7 · GAP 44 · BROKEN 0 · Spec: explore/concepts-and-terms.md — exploring an archive from a word or an idea; the historian's layer in kg/hermeneutic-layer.md (correct, measure, distil: Step 1.6 and Step 3.7)
31. `search-correct-and-fast` — tier 7 · GAP 50 · BROKEN 21 · Spec: ui/search.md — search that finds what it says and answers in time (2026-11-20 review)
32. `panes-workspaces` — tier 7 · GAP - · BROKEN - — the shell
33. `modes-to-panes` — tier 7 · GAP - · BROKEN - — the shell
34. `library-view-modes` — tier 7 · GAP - · BROKEN - — the shell
35. `sidebar-crud` — tier 7 · GAP - · BROKEN - — the shell
36. `menus-and-commands` — tier 7 · GAP - · BROKEN - — the shell
37. `preview-surface` — tier 7 · GAP - · BROKEN - — the shell
38. `reader-view` — tier 7 · GAP - · BROKEN - — the shell
39. `search` — tier 7 · GAP - · BROKEN - — knowledge and finding
40. `explore` — tier 7 · GAP - · BROKEN - — knowledge and finding
41. `research` — tier 7 · GAP - · BROKEN - — knowledge and finding
42. `ai-settings` — tier 7 · GAP - · BROKEN - — engine and providers
43. `remote-compute` — tier 7 · GAP - · BROKEN - — engine and providers
44. `export-pipeline` — tier 7 · GAP - · BROKEN - — output
45. `historical-text-normalization` — tier 7 · GAP - · BROKEN - — output
46. `ui-testing-strategy` — tier 7 · GAP - · BROKEN - — testing and release
47. `ui-test-harness` — tier 7 · GAP - · BROKEN - — testing and release
48. `release-and-versioning` — tier 7 · GAP - · BROKEN - — testing and release
49. `test-environment-contract` — track builder-speed · GAP 11 · BROKEN 5 · Spec: testing/test-environment-contract.md — tests never touch the person's real engine registry, libraries or keys (#5266 registers temp libraries in the real registry); the builder's checks rest on it, so the builder's lane works it
50. `Builder` — track builder-speed · GAP 149 · BROKEN 10 · Spec: harness/building-fichero-locally.md — the harness itself (the milestone was dev-workflows in this file and dev-orchestration-harness on GitHub until the Phase 0 batch); worked beside every tier, with the one-path removals (architecture/one-path.md)

## Parked

- `Next release` (98 issues) and `cand 16` (18) — grab-bags, not specs: triage files each issue into its spec's milestone and these close.
- `Bugs - *`, `Performance - *`, `Lint - Structural Debt - *` — ops buckets, worked by bug and priority, never as a lane; the three engine ones in track engine-bugs.
- `UX - *`, `Engine - *`, `App - *`, `Developer - *`, `Hygiene & Structure - *`, `SwiftUI/Engine - *`, `Mac App Store — *`, `Testing Overhaul — *`, `Inspector View`, `Library View`, `Keyboard Navigation`, `Search View - *`, `Sidebar & Launch Performance` — older area buckets, not specs: worked by bug and priority (lead ruling 2026-11-02).
- `cand 14`, `Later (post-release)`, `iPhone`, `HF`, `ACENet` — not worked now (lead ruling 2026-11-02).
