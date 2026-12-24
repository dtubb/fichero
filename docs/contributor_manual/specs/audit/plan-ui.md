# Plan decisions for the ui specs (lane milestone-audit-ui, 2026-12-03)

This file is the ui lane's half of the 2026-12-03 audit. the build order (the GitHub Project's milestones; snapshot `milestones.txt`) and the roadmap data (folded into the specs, #8514) are edited by the
milestone-audit lane alone; it merges the decisions below into them. Nothing here changes either file.

Counts are `issue_reconcile.parse_bullets` over each spec on this branch, the bullet's first tag. Open issues are from
the manager's export of 2026-12-03. Phase and target are what the roadmap data (folded into the specs, #8514) says today.

## Every ui spec

Decision is one of **in plan** (named in a milestone line's Spec or Also), **folded** (merged into another spec, a
pointer left behind), **old** (superseded) or **reference**. Format is the builder's: behaviours tagged with an id, and a
`## Build order` that `scripts/check_spec_build_order_shape.py` reads; "warnings" is that guard's count for the spec.

| Spec | Decision | Milestone (open) | Tier | Phase · target | In the build order (the GitHub Project's milestones; snapshot `milestones.txt`) | GAP · BROKEN | Format |
|---|---|---|---|---|---|---|---|
| about.md | in plan, Spec | about (4) | 7 the shell | – · shell | no | 9 · 0 | no Build order |
| activity-pane.md | in plan, Spec | activity (54) | 2 | phase-1 · run-and-watch | yes | 35 · 0 | Build order, 25 warnings |
| affordances-and-commands.md | in plan, Spec | affordances-and-commands (41) | 7 the shell | – · shell | no | 47 · 1 | Build order, 1 warning |
| automation.md | in plan, Spec | automation (3) | 7 the rest | after-1.0 · after-1.0 | no | 3 · 2 | no Build order |
| canvas-organize.md | in plan, Spec | canvas-organize (0) | 3, end: the organizing area | – · after-1.0 | no | 51 · 0 | Build order, no warnings |
| catalogue-table.md | in plan, Also of attributes-and-prototypes | catalogue-table (planned, not on GitHub) | 3, end: the organizing area | – · after-1.0 | no | 11 · 0 | Build order, 1 warning |
| iphone-ipad.md | in plan, Spec (parked) | iPhone (9) | 7 the rest | – · sharing-and-devices | parked | 9 · 6 | Build order, 13 warnings |
| layers-on-the-source.md | in plan, Also of source-model | source-model (201) | 1 | phase-1 · segments-and-the-page | yes | 23 · 0 | no Build order (its steps are source-model's) |
| library-view-modes.md | in plan, Spec | library-view-modes (79) | 7 the shell | phase-4 · shell | listed, no Spec | 43 · 8 | Build order, 77 warnings |
| menus-and-commands.md | in plan, Spec | menus-and-commands (15) | 7 the shell | phase-4 · shell | listed, no Spec | 19 · 3 | Build order, 7 warnings; no Status line |
| models-and-compute-window.md | in plan, Spec | ai-settings (46) | 7 engine and providers | phase-2 · models | listed, no Spec | 19 · 1 | Build order, 9 warnings |
| modes-to-panes.md | in plan, Spec | modes-to-panes (22) | 7 the shell | phase-4 · shell | listed, no Spec | 11 · 2 | Build order, no warnings (added in this audit) |
| panes-workspaces.md | in plan, Spec | panes-workspaces (109) | 7 the shell | phase-4 · shell | listed, no Spec | 81 · 12 | Build order, no warnings (placed in this audit) |
| preview-image-editing.md | in plan, Spec | preview-image-editing (8) | 4 reading | – · segments-and-the-page | no | 12 · 1 | Build order, no warnings |
| preview-magnifier.md | in plan, Spec | preview-magnifier (5) | 4 reading | – · segments-and-the-page | no | 3 · 0 | no Build order |
| preview-surface.md | in plan, Spec | preview-surface (24) | 4 reading | phase-2 · segments-and-the-page | listed, no Spec | 15 · 2 | no Build order |
| reader-overlay-frame-identity.md | in plan, Spec | reader-overlay-frame-identity (3) | 3 segments | – · segments-and-the-page | no | 3 · 0 | no Build order; no Status line |
| reader-view.md | in plan, Spec | reader-view (27) | 4 reading | phase-2 · segments-and-the-page | listed, no Spec | 34 · 3 | no Build order |
| reading-markup-annotations.md | in plan, Spec | reading-markup-annotations (11) | 4 reading | – · segments-and-the-page | no | 10 · 0 | no Build order |
| recipes-window.md | in plan, Spec | recipes-window (planned, not on GitHub) | 5 | phase-2 · recipes | planned | 12 · 0 | Build order, no warnings |
| research-agent.md | in plan, Spec | research (43) | 7 knowledge and finding | phase-5 · knowledge-and-research | listed, no Spec | 43 · 1 | Build order, no warnings |
| research-operations.md | in plan, Spec | research-operations (14) | 7 | after-1.0 · after-1.0 | yes | 35 · 0 | Build order, no warnings |
| research.md | in plan, Also of research | research (43) | 7 knowledge and finding | phase-5 · knowledge-and-research | no | 27 · 8 | Build order, no warnings |
| search.md | in plan, Spec | search-correct-and-fast (10) | 7 | phase-4 · in-and-out | yes | 50 · 21 | Build order, no warnings |
| segment-editor.md | in plan, Spec | segment-editor (planned; issues on source-model) | 3 | phase-1 · segments-and-the-page | planned | 18 · 0 | Build order, 2 warnings |
| sidebar-crud.md | in plan, Spec | sidebar-crud (39) | 7 the shell | phase-4 · shell | listed, no Spec | 51 · 4 | APPROVED, no Build order |
| training-window.md | in plan, Spec | training-window (0) | 5 | phase-4 · teach | planned | 30 · 0 | Build order, no warnings |
| undo-everywhere.md | in plan, Also of undo-trash-rollback | undo-trash-rollback (14) | 1 | phase-4 · in-and-out | yes | 10 · 0 | Build order, 1 warning |
| windows-models-recipes-training.md | in plan, Also of recipes-window | recipes-window (planned) | 5 | – · recipes | no | 4 · 0 | Build order, no warnings |
| workflow-node-config.md | in plan, Spec | workflow-node-config (12) | 5 | phase-2 · recipes | yes | 8 · 4 | APPROVED, no Build order |
| workflows.md | in plan, Spec | workflows (53) | 5 | phase-2 · recipes | yes | 20 · 9 | Build order, no warnings |
| write-layer.md | in plan, Spec | write-layer (7) | 7 output | – · quality | no | 6 · 0 | no Build order |

No ui spec is old or reference: each owns behaviours no other spec holds, and the sibling specs say so of each other
(`preview-surface.md` names `preview-magnifier.md` and `reader-overlay-frame-identity.md` as "adjacent, NOT absorbed";
`layers-on-the-source.md` names the overlay and markup specs as the owners of those layers).

## Tier changes this lane proposes

- **The Preview and Reader family to tier 4, reading.** the build order (the GitHub Project's milestones; snapshot `milestones.txt`) puts `preview-surface` and `reader-view` in tier
  7 as "the shell", but the roadmap data (folded into the specs, #8514) has them in phase-2 under the target segments-and-the-page, ahead of the shell's
  phase-4. They are how a page is read, so they sit with tier 4; `preview-image-editing`, `preview-magnifier` and
  `reading-markup-annotations` go with them.
- **`reader-overlay-frame-identity` to tier 3.** It keeps a highlight or box on the same ink through a crop or rotation,
  which is the segments' geometry (`source/source-model.md` names it beside `preview-surface.md` as an owner of "a box
  is").
- **The organizing area at the end of tier 3.** `canvas-organize` (canvas sets and links) and
  `source/attributes-and-prototypes.md` (categories and prototypes) are one area after segments, as the owner asked on
  2026-12-03; `catalogue-table.md` builds on the prototypes' columns and goes with them as an Also. The two specs now
  cross-link (`canvas-organize.md` Concepts, "A set", and its open question for the owner on whether a set membership
  and a category membership are one record). The milestone-audit lane owns `attributes-and-prototypes.md`: the
  back-link from its section 8 to `canvas-organize.md` is asked of that lane.
- **The `canvas-organize` lane resumes** once its Stage 2 issues are filed (the verdicts file of this audit files Steps
  2.1 to 6.5) and after the segment editor and `library-view-modes`, per the spec's ruling 9. Stage 1 (Steps 1.1, 1.2)
  is built and tested: `fichero-server/tests/unit/models/test_archival_link_types.py` and its siblings.
- **`search` retires into `search-correct-and-fast`.** Both declare `ui/search.md`; `search` (#319, 15 open) is the
  older one. Its issues move to `search-correct-and-fast` and it closes with a comment saying so.
- **`iPhone` stays parked** (lead ruling 2026-11-02), with `ui/iphone-ipad.md` as its Spec so the line exists when it is
  taken up. The iOS shell lines in `modes-to-panes.md` (Stage 3 of its Build order) are the part worked now.

## In-order lines for the build order (the GitHub Project's milestones; snapshot `milestones.txt`)

In the file's format, for the milestone-audit lane to merge. Tier 7 lines go in their tier by GAP + BROKEN, as the
format says; these are the counts above.

- `about` — tier 7 · GAP 9 · BROKEN 0 · Spec: ui/about.md — the About window; needs a Build order
- `affordances-and-commands` — tier 7 · GAP 47 · BROKEN 1 · Spec: ui/affordances-and-commands.md — every verb reachable from a menu, a key and the pointer
- `panes-workspaces` — tier 7 · GAP 81 · BROKEN 12 · Spec: ui/panes-workspaces.md — the shell's panes, bars and Focus
- `modes-to-panes` — tier 7 · GAP 11 · BROKEN 2 · Spec: ui/modes-to-panes.md — the Library is always the navigator; the iOS shell
- `library-view-modes` — tier 7 · GAP 43 · BROKEN 8 · Spec: ui/library-view-modes.md — Icons, List, Columns, Table and the canvas
- `sidebar-crud` — tier 7 · GAP 51 · BROKEN 4 · Spec: ui/sidebar-crud.md — the sidebar's tree and its bar; needs a Build order
- `menus-and-commands` — tier 7 · GAP 19 · BROKEN 3 · Spec: ui/menus-and-commands.md — the menu bar
- `ai-settings` — tier 7 · GAP 19 · BROKEN 1 · Spec: ui/models-and-compute-window.md — the Models and Cluster window
- `research` — tier 7 · GAP 70 · BROKEN 9 · Spec: ui/research-agent.md · Also: ui/research.md — the Research window and its agent
- `automation` — tier 7 · GAP 3 · BROKEN 2 · Spec: ui/automation.md — schedules and triggers; needs a Build order
- `write-layer` — tier 7 · GAP 6 · BROKEN 0 · Spec: ui/write-layer.md — notes into a draft; needs a Build order
- `preview-surface` — tier 4 · GAP 15 · BROKEN 2 · Spec: ui/preview-surface.md — the Preview pane; needs a Build order
- `reader-view` — tier 4 · GAP 34 · BROKEN 3 · Spec: ui/reader-view.md — the Reader; needs a Build order
- `preview-image-editing` — tier 4 · GAP 12 · BROKEN 1 · Spec: ui/preview-image-editing.md — crop, rotate and adjust a page
- `preview-magnifier` — tier 4 · GAP 3 · BROKEN 0 · Spec: ui/preview-magnifier.md — the loupe; needs a Build order
- `reading-markup-annotations` — tier 4 · GAP 10 · BROKEN 0 · Spec: ui/reading-markup-annotations.md — highlights, checks and notes; needs a Build order
- `reader-overlay-frame-identity` — tier 3 · GAP 3 · BROKEN 0 · Spec: ui/reader-overlay-frame-identity.md — marks stay on their ink through a crop; needs a Build order
- `canvas-organize` — tier 3 · GAP 51 · BROKEN 0 · Spec: ui/canvas-organize.md — sets, orders and links on the canvas, beside attributes-and-prototypes
- `training-window` — tier 5 · GAP 30 · BROKEN 0 · Spec: ui/training-window.md — what each step has learned and its score

`recipes-window` and `catalogue-table` are not on GitHub; they stay under `planned:` in their tiers (5, and 3 with the
organizing area) until the milestone exists.

## Format work left

Specs in the plan with no Build order: about, automation, preview-magnifier, preview-surface,
reader-overlay-frame-identity, reader-view, reading-markup-annotations, sidebar-crud, workflow-node-config, write-layer
(and layers-on-the-source, whose steps live in source-model's). Specs whose Build order the shape guard warns on:
library-view-modes (77), activity-pane (25), iphone-ipad (13), models-and-compute-window (9), menus-and-commands (7),
segment-editor (2), affordances-and-commands, catalogue-table and undo-everywhere (1 each). Each is a spec-fable step for
its milestone's burn lane before that lane triages issues.

## For the burn lanes

Open issues in the milestone that no behaviour bullet of its Spec cites (`parse_bullets` owned numbers against the
export of 2026-12-03). Each needs a bullet, or a verdict, from the milestone's burn lane.

- `panes-workspaces`, 30 of 109: #1856, #2450, #2501, #3370, #4366, #4536, #4706, #4731, #4732, #4795, #4860, #4967,
  #4972, #4976, #4979, #5270, #5280, #5281, #5629, #5631, #5632, #5633, #6527, #6529, #6530, #6532, #6534, #6535,
  #6536, #6537.
- `modes-to-panes`, 9 of 22: #1793, #2498, #4102, #4335, #4417, #4476, #4705 (the spec's own epic), #4862, #6172.
- `modes-to-panes.md`, Accessibility identifiers: the `library.pane` line cites #4838, the KG readable-paragraph Reader
  issue, for an identifier that says the Library leaf is stable across selections. The citation looks wrong; the burn
  lane checks #4838 and moves the number to the bullet that owns it.
