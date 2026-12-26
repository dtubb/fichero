# Workflows — Design Spec (#4705 sibling; workflow surface)

> Milestone: workflows
> Manual: docs/contributor_manual/guide/08-workflows-activity-and-curation.md (the contributor page; the user-manual section is still
> to write — a section explaining: a workflow is a saved recipe of steps a user
> can run over selected files/folders/search results; the built-in ("Default
> Workflows") ones are locked and Duplicate-to-Edit makes an editable copy; the
> workflow bar lets a user build and run a short chain of verbs without opening the
> canvas at all; every run has a live output log and a history of past runs).

> Design-led (Testing Constitution). The creative director owns the intent below;
> tests enforce it; code makes them pass. **Status: APPROVED 2026-11-02 by the manager (owner-delegated); build order as written.**
>
> Grounded in code, read/grepped this session (paths relative to
> `fichero/fichero/` unless stated otherwise; server paths relative to
> `fichero-server/src/fichero_server/`). Also grounded in two prior read-only
> reviews carried into this spec as design evidence (not re-verified line-by-line
> here; flagged where a claim may have drifted since 2026-07-29/2026-08-02):
> the workflow results review of 2026-07-29 (results/provenance/activity
> architecture review) and the node-editor review of 2026-08-02
> (canvas edge-legality review), both working notes since deleted. See "Sources folded in" at the end.
>
> Tags: **[OK]** true today · **[BROKEN]** regression, code contradicts the
> intent · **[GAP]** intended, never built · **[PROPOSED]** decided here, not
> yet built.
>
> **Placement is not this spec's job.** Where the canvas, run log, and inspector
> RENDER (which pane, Preview vs Reader vs Library) is owned by
> `docs/contributor_manual/specs/ui/modes-to-panes.md` — read it for the ruling
> (canvas → Source/Preview, Reader = last/current run log, Inspector = palette ·
> node · runs, Library pane stays the navigator, panes never collapse by
> selection). This spec describes what a workflow node IS and DOES; cross-reference
> modes-to-panes rather than restating its matrix.
>
> **Test tags.** Swift `@Tag .workflow` already exists
> (`fichero/Tests/Unit/general/TestTags.swift:20`) and is reused, not
> reinvented, by this spec. `fichero-server/pyproject.toml`'s `markers` list has
> no per-surface markers yet (only `transport`, `build_config` follow the
> "spec:" convention) — add `workflows: … (spec: workflows)` there when the
> first backend pinning test for this spec lands.

> See also: `harness/dev-workflows.md` (proposed: the dev pipeline and Research workflows expressed as app workflows).

> **Owns / Does not own (2026-11-18).** This spec OWNS the workflow editor (the canvas, nodes, presets, folders), the workflow
> bar and the run log of a hand-started workflow. It does NOT own: workflow runs as jobs in the one job model, the Activity pane
> and window (`ui/activity-pane.md`, which carries the former Activity spec's sections G to I since 2026-11-18); how a
> run fails, pauses and goes on (`compute/runner-reliability.md`); a recipe run (`source/recipes-run.md`) and its design
> (`source/recipe-designer.md`); models and places (`ui/models-and-compute-window.md`).

## The words (owner, 2026-11-28)

On screen this surface says **Recipe**, **Step** and **Tool**; the words, and how a saved graph and its nodes relate to a Step
and its Tools, are defined only in `../source/processing-model.md`, sections A and B. A workflow is **not** a Step: it is the
saved graph that carries a Step out, drawn on this canvas, and a node is where a Tool sits in it. The `workflows.*` ids, the
engine's packages and routes and the Swift type names keep their names, and the lines below keep the code's words until the
vocabulary step of the roadmap's Phase 2 rewords the labels they describe.

## The mode moves to the Recipes window (owner 2026-12-10, paraphrased)

The main window's Workflows mode moves into the Recipes window: it is hidden in the main window, and editing lives in
Recipes (`recipes-window.md`, which owns the hiding, the window and the ways into it:
`recipes-window.main-sidebar.has-no-workflows`, `recipes-window.main-window.opening-a-step-opens-recipes`). What that
changes for this spec:

- **The editor** (sections A, B, E and F: the canvas, a tool's settings, presets, folders) is unchanged in what it
  does. Where it is mounted changes: it is a step's Canvas view in the Recipes window, and the main window no longer
  shows it.
- **Running** (section C) and **the bar** (section D) stay in the main window. The bar gains the three lines of
  2026-12-10 at the end of section D: it lists tools as well as steps, dims by ingredients, and offers Edit
  Instructions….
- **Selection routing** (section C2): once the mode is hidden, a workflow is not a thing the main window's panes
  select, and `workflows.selection.library-row-opens-editor` is met by the redirect: what opened the canvas in the
  main window opens the Recipes window on that row. The line stays as written until the hiding lands, because the
  code it describes is still mounted. `workflows.bar.scope-uses-the-real-primary-selection` is about the bar, which
  stays, and is not touched by the move.
- **The words** on screen, and how a saved graph and its nodes relate to a Step and its Tools, are defined in
  `../source/processing-model.md`, sections A and B.

## Intent (the design)

A **workflow** is a saved, named, ordered graph of **tool nodes** — each node one
capability (transcribe a page, clean text, translate, summarize, extract entities,
zoom into a region, …) wired input-to-output. A user reaches a workflow's
capability three ways, cheapest first: the **workflow bar** (build a short verb
chain over the current selection and run it without opening anything), the
**canvas editor** (open a workflow to see/change its whole graph), or a **saved
default workflow** (Fichero ships ~50 presets grouped into folders like
Transcribe/Clean Up/Translate — locked, Duplicate-to-Edit copies one to make it
editable). Running any of them produces a **run** with a live/replayable output
log. The surface lives in `Views/Workflow/**` (Editor, Canvas, Inspector,
Library, Execution) + `Services/WorkflowExecutionObserver.swift` on the client,
and `fichero-server/src/fichero_server/workflows/**` (registry, runtime,
builder, activity_store) on the engine.

## Prior art / best practices

Fichero's canvas follows the node-graph-editor pattern common to visual pipeline
tools (Node-RED, ComfyUI, Blender's shader editor): typed ports, drag-to-connect
edges, a side palette of available node kinds. The design commitment this spec
keeps testing for is the one those tools get right and Fichero's canvas
currently does not: **the editor must render the graph the engine will actually
execute**, not the editor's own idea of legality (2026-08-02 review, Finding 1).
The workflow bar is closer to a command palette / macro recorder (build a short
chain by clicking verbs, run once) — a lighter-weight entry point than the full
canvas, deliberately scoped to the current selection rather than a saved,
reusable graph. Locked defaults + Duplicate-to-Edit mirrors the common
"read-only template, editable copy" pattern (spreadsheet templates, Xcode
project templates) rather than versioned presets or a fork/PR model.

## What exists today (grounded)

**Canvas editor** — `Views/Workflow/Editor/WorkflowEditor.swift` hosts the
canvas plus an optional output log; its own doc comment says "canvas with
optional output log … goes in the content column, with WorkflowInspector in the
detail column" (`WorkflowEditor.swift:3-4`) — today's placement, superseded by
`modes-to-panes.md`'s Preview-pane ruling once that migration lands. The canvas
itself (`Views/Workflow/Canvas/WorkflowCanvasView*.swift`) draws nodes, edges,
ports, and handles drag/drop, gestures, and Mermaid diagram preview across 14
files. Locked default workflows refuse writes: `WorkflowSavePolicy.canAutoSave`
(`Views/Workflow/WorkflowSavePolicy.swift:8-10`) checks both the editor's and
the canonical sidebar copy's "is system" flag so a stale editor snapshot can't
sneak a save through; the server 403s every write to one regardless
(`WorkflowSavePolicy.swift:3-4` doc comment, #4514). `WorkflowToolbar.swift:27-52`
provides the **Duplicate to Edit** action for a locked preset, landing the copy
in a personal folder; `WorkflowEditor.swift:217-224` wires it and logs
`"Duplicated locked workflow to <id>"`.

**Tool palette / node config** — the node's own configuration surface (fields,
prompt, provider/model picker) is a fully-specced, APPROVED chapter of this
surface: `docs/contributor_manual/specs/ui/workflow-node-config.md`. It has no
`Milestone:` line of its own today; this Workflows spec is the natural home for
one once the two are reconciled (see "Sources folded in").

**Inspector** — `WorkflowInspector.swift` exposes two nested tab sets: the
top-level `WorkflowSurfaceTab` (Tools · Chain · Run, `WorkflowInspector.swift:56-83`)
and, inside Tools, `WorkflowInspectorTab` (Built-in · MCP · Agents,
`:32-53`) gated by `FeatureManager.isWorkflowToolsMCPEnabled` /
`isWorkflowToolsAgentsEnabled` (`:96-100`). This already matches
`modes-to-panes.md`'s ruling that the workflow inspector is "palette · node ·
runs" and is marked **[OK]** there.

**Run log** — `Views/Workflow/Execution/WorkflowOutputLog.swift` renders live
execution progress per node, reading `WorkflowExecutionObserver`'s persisted
state first so it survives view switches (`WorkflowOutputLog.swift:16-27`); it
deliberately excludes source tools (`files`, `collection`, `folder`, `search`)
from its per-file columns because they never emit file-level events
(`:29-35`).

**Workflow bar** — `Views/Shell/Toolbar/WorkflowBar.swift` is "the capability
bar — verbs that can act on what is selected" (`WorkflowBar.swift:3-4`):
Fichero ships ~90 tools and ~50 workflows and previously showed none of them
outside the canvas (`:6-11`); each verb's visibility is a projection of the
selection through the workflow's server-declared `accepted_inputs`, computed in
`WorkflowBarPolicy` with no SwiftUI so it is testable without a window (`:8-12`).
Clicking a verb **appends to an assembled chain rather than running immediately**
— "it shouldn't run right away, it should construct the chain" (`:39-41`,
attributed 2026-08-28) — the run is a deliberate press of the run button.
Folder order/icons for the bar's verb groups are server-declared, not
hard-coded client-side: `fichero-server/src/fichero_server/resources/workflow_folders.json`
lists 12 folders with `sort_order`/`icon` in the order the actual processing
route takes (image editing → detect segments → transcribe → clean up →
translate → describe → extract → catalogue → organize → books → convert →
export), explicitly so "a folder absent from this list sorts after the known
route and takes the fallback glyph, so a user's own folder still appears rather
than vanishing" (`workflow_folders.json:2`).

**Default/locked workflows and folders** — Default Workflows live under a
locked, system-seeded container folder; `Models/SidebarItem.swift:215-258` marks
that container and its subfolders `isLockedSystemFolder`/
`isDefaultWorkflowFolder` so the sidebar renders them purple and refuses drops
(`Models/Document.swift:597-606` `isLockedSystemNode`). `SidebarItemBuilder.swift:47-114`
computes which folder ids ARE that locked container so a preset workflow row
renders as read-only chrome without a per-row network round trip.

**Engine** — `fichero-server/src/fichero_server/workflows/` has ~30 modules:
`registry.py`/`registry_builtins.py` (tool catalog), `builder.py` (graph
construction from a `WorkflowDef`), `runtime.py`/`executor.py` (execution —
`executor.py` is flagged dead code by the 2026-07-29 review, test-only
importers), `activity_store.py`/`activity.py` (run rows, status, timelines),
`validation.py` (connection-legality rules the canvas is supposed to mirror),
`default_workflows.py` (seeds the presets), `subworkflow.py` (nested workflow
refs), `run_comparison.py`/`model_comparison.py` (the Compare Models feature).

## Behaviors (`workflows.*` ids)

### A. The canvas editor

- `workflows.canvas.renders-nodes-edges-ports` — **[PARTIAL]** (implemented,
  unpinned; #4797) the canvas draws every node, edge, and port for the
  workflow's graph (`Views/Workflow/Canvas/WorkflowCanvasView+NodesLayer.swift`,
  `+EdgesLayer.swift`, `WorkflowPortView.swift`).
- `workflows.canvas.locked-preset-is-read-only` — **[OK]** a locked default
  workflow cannot be saved from the canvas: `WorkflowSavePolicy.canAutoSave`
  refuses when either the editor's or the canonical copy's system flag is set
  (`WorkflowSavePolicy.swift:8-10`); the server also 403s the write
  independently. (The GitHub issue this originally shipped against has since
  been repurposed on GitHub for an unrelated, still-open "default workflow
  folders not visually protected" bug, so this line no longer cites a number.)
  Pinned: `WorkflowReadOnlySavePolicyTests`.
- `workflows.canvas.duplicate-to-edit` — **[PARTIAL]** (implemented, unpinned;
  #4797) duplicating a locked preset makes an editable copy in a personal
  folder and opens it for editing (`WorkflowToolbar.swift:27-52`,
  `WorkflowEditor.swift:217-224`).
- `workflows.text-reflow.ai-refinement-works` — **[OK]** (**Owner ruling 2026-11-02, #5921: REMOVE the option.** Step 1.5: `use_ai_refinement`, `_refine_with_llm` and its Activity note are deleted from `workflows/tools/text_reflow.py`, the tool no longer claims a model, and a stored workflow that still names the key is accepted and ignored with no error; no preset or app setting named it. Pinned by `fichero-server/tests/unit/workflows/test_text_reflow_has_no_ai_option_5921.py`.) Was: (#5921, found 2026-10-20 by the M4 run of the pause tests) the Text Reflow step's optional AI refinement (`use_ai_refinement`) has never worked: it imports `call_llm_with_cache` from `fichero_server.llm`, which defines no such function, so every run raised ImportError, swallowed into "return the heuristic text". Rule: an option that is on either refines or says why it could not; a broken import is not a provider failure. Today: a page with the option on keeps its reflowed text and the run says once, as an Activity warning, "AI refinement isn't available yet (#5921)" (not one per page, and no raw import error); fixing or removing the option is a separate owner decision. Pinned by `fichero-server/tests/unit/jobs/test_a_paused_page_is_paused_not_failed_5919.py` (the tripwire test, delete when #5921 is closed).
- `workflows.canvas.edge-legality-matches-engine` — **[OK]** (fixed: 76595815b6 made the engine's table the one owner and decided the six conversions, #4478; 12632c83b7 made the canvas derive `canConnect` from the served table, #4477; verified 2026-11-02: `PortConnectionRules.canConnect` has no table of its own.) Was: the canvas's
  `canConnect` allows five conversions the engine's `validate_port_connection`
  rejects (`json→text`, `array→json`, `array→text`, `image→file`,
  `image→files`), so the canvas lets a user draw and save an edge the engine
  refuses only at RUN time (2026-08-02 review, Finding 1 — carried here as
  design evidence, not re-verified against current line numbers this session).
  ISSUE: #4478 ("Decide the six port conversions the old editor permitted —
  per-pair, from tool behaviour, engine-side only").
- `workflows.canvas.ports-come-from-registry` — **[BROKEN-partial]** the
  engine's tool registry is the source of truth for a node's ports
  (`enrich_node_with_ports`), but the canvas fabricates a fallback `files`
  input port when a node has no port data (`WorkflowPortView.swift`,
  `NodePopover.swift` per the 2026-08-02 review) — a second, client-owned copy
  of the tool contract that can silently disagree with the served one.
  **(#4736)** — filed 2026-09-18 with the exact behavior id as its title,
  found while mapping this milestone's issues; #2443 "Audit workflow node
  editor for parity with backend workflow capabilities" remains the closest
  umbrella, superseded here → #4736 is the precise tracking issue.
- `workflows.canvas.hidden-tools-in-palette` — **[GAP]** not every tool the
  engine can run appears in the canvas's node palette. ISSUE: #2440 ("Show the
  hidden tools").
- `workflows.canvas.16-palette-tools-cannot-execute` — **[OK]** (fixed: 18c5b3cc68 "honest palette", #4322; verified 2026-11-02: `GET /api/workflows/tools` serves `list_executable_tools()` only, 128 of 144 registered, the 16 unimplemented ones are not offered.) Was: ~16
  palette-visible node kinds (`if`, `switch`, `loop`, `filter`, `merge`, the
  five export nodes, `custom_llm`, …) are declared in
  `registry_builtins.py` with no `@register_tool` implementation and served
  unfiltered by `GET /api/workflows/tools`, failing only at graph-build time
  (2026-07-29 review F11 — carried as design evidence, not re-verified this
  session). (#4746).
- `workflows.canvas.fan-out-editable` — **[GAP]** a node's fan-out (per-page vs
  whole-document) is an opaque property today, not something a user can see or
  change. ISSUE: #2442.
- `workflows.canvas.every-node-editable-tool` — **[GAP]** some node kinds are
  opaque (not backed by an editable tool config). ISSUE: #2441.
- `workflows.canvas.arrange-and-resize` — **[GAP]** no resize handles,
  trackpad pan, or "arrange"/"tidy" auto-layout commands on the canvas. ISSUE:
  #4340.
- `workflows.canvas.version-history` — **[GAP]** no snapshot/diff history of a
  workflow's definition changes over time. ISSUE: #4342.
- `workflows.canvas.dry-run` — **[PARTIAL]** (Step 2.3, #4370) `POST /api/workflow-execution/dry-run` asks the same checks `/execute` makes (`_execution_problems`, one function) and answers `ok`, every problem in words, the steps and which call a model, the declared scope; it starts no run, calls no model and writes nothing. Pinned by `fichero-server/tests/unit/workflows/test_dry_run_to_spec.py`. The editor's Test button is Swift, not yet built. Was: no "Test / Dry Run" affordance to
  validate a workflow before spending a real run. ISSUE: #4370.
- `workflows.canvas.dry-run-button` — **[GAP]** (#4370, Step 4.6) the editor has a Test button that calls the dry run and shows its problems in words, the steps that call a model and the scope sentence, before any run is spent.
- `workflows.canvas.cost-estimate-up-front` — **[GAP]** no shown cost/call
  estimate before running from the editor. ISSUE: #1818. The estimate itself (time,
  cost and greenhouse gas, each measured, estimated or unknown) is owned by
  `activity.run.where-and-estimate`; this line is the editor showing it.
- `workflows.canvas.switching-workflow-blocks-the-stale-editor` — **[BROKEN]** (#4893, found
  2026-09-19 while wiring #4882) switching the active workflow starts an async load, but
  `editingWorkflow` — the canvas's own key — still holds the PREVIOUS workflow's nodes and id
  until that load lands, while the title/chrome already show the new one. The canvas stays fully
  editable during this window: an edit lands on the previous workflow's content under the new
  workflow's label, and the editor's own 300ms debounced autosave (`WorkflowEditor`, `.onChange(of:
  editingWorkflow)`, the original debounced-autosave feature, since closed) can fire and save
  that stray edit before the real load replaces it. No
  edit is ever written to the WRONG workflow's row (the save targets the workflow's own id) — the
  defect is that the user edited a workflow they did not believe they were looking at, an
  every-frame-perfect violation, not a data-corruption one. **Second, related finding, same
  issue**: two separate autosave paths exist for the same object — the original debounced
  autosave feature
  and the leave/quit autosave (#4882's tested "never without a baseline, never when the editor
  holds a different workflow" guard) — one should own saving, with the other routed through it
  and inheriting its guards, not duplicating them. A snapshot guard (skip a stale load result if
  the editor changed since the load began) was considered and explicitly NOT applied, per the
  issue's own account — it would hide the symptom (still shows wrong content briefly) rather
  than fix the window itself.

### B. Tool/node configuration

- `workflows.node-config.*` — see `docs/contributor_manual/specs/ui/workflow-node-config.md`
  (APPROVED — the ratified, shipped node-popover chapter of this surface;
  its F1–F16 findings and behavior ids are the authoritative source for field-
  and prompt-level behavior and are not restated here).

### C. Running and the run log

- `workflows.run.output-log-live` — **[PARTIAL]** (implemented, unpinned;
  #4797) `WorkflowOutputLog` shows live per-node execution progress, reading
  persisted `WorkflowExecutionObserver` state first so it survives a view
  switch (`WorkflowOutputLog.swift:16-27`).
- `workflows.run.source-tools-excluded-from-file-columns` — **[PARTIAL]**
  (implemented, unpinned; #4797) source tools (`files`, `collection`,
  `folder`, `search`) are excluded from the output log's per-file columns
  because they emit no file-level events (`WorkflowOutputLog.swift:29-35`).
- `workflows.run.scope-widening-confirmed` — **[OK]** a resolved run scope that
  would widen beyond the user's selection is parked for confirm/cancel rather
  than run silently (`Views/Workflow/Editor/WorkflowEditor.swift:33-40`,
  `+Actions.swift`). Fixed #4396/#4523 (closed 2026-09-18 — verified against
  code, not just the tag). Pinned: `WorkflowEditorRunGateTests`.
- `workflows.run.wrong-scope-runs-whole-folder` — **[OK]** (was BROKEN,
  re-verified 2026-09-18) running a workflow on one selected file no longer
  runs it over the whole containing folder: the confirm gate specifically
  covers the "empty selection on a `.collection`-input workflow" case this
  behavior named, and the dispatched run uses the CONFIRMED scope rather than
  re-resolving it. Pinned: `WorkflowEditorRunGateTests`.
- `workflows.run.provenance-run-id-on-artifacts` — **[OK]** (built: 428c4ee77f, #4313 — `workflows/node_context.py` stamps run_id, step_name, workflow_id and a per-run sequence on the live path; pinned by `fichero-server/tests/unit/workflows/test_run_artifact_provenance.py`, 5 pass 2026-11-02, incl. a stubbed run whose artifacts link to it.) Was: artifacts carry
  `run_id`/`step_name` fields but the live execution path never populates them
  (2026-07-29 review F1 — carried as design evidence; the "Runs on N documents"
  provenance ruling from the workflows-done-right mandate depends on this).
  ISSUE: #4312 (EPIC: "Every run tells you what it did — provenance, trace, and
  honest controls").
- `workflows.run.pause-is-dead-end` — **[OK]** (built: 393600d9ee, #4316 — a paused run is cancelled directly (`_cancel_settled_run`), deleted, and resumes from its checkpoint; pinned by `tests/unit/workflows/test_run_lifecycle_vocabulary.py` (cancel and delete a paused run) and `test_pause_inside_a_long_node.py`, 45 pass with the next line's tests, 2026-11-02.) Was: a paused run cannot be
  cancelled, deleted, or reliably resumed (2026-07-29 review F3). Folded into
  #4312.
- `workflows.run.stuck-processing-on-cancel-fail` — **[OK]** (built: d16c75f879, #4315 — every terminal path calls `finalize_run_documents`, so processing documents return to pending; pinned by `tests/unit/workflows/test_finalize_run_documents.py` (cancelled and failed runs) and `tests/unit/api/test_workflow_cancel.py`.) Was: a
  cancelled/failed run can leave its documents at `processing` forever, never
  calling the completion path that flips status back (2026-07-29 review F2).
  Folded into #4312.
- `workflows.run.condition-is-text-not-code` — **[OK]** a branch condition is evaluated by an allowlist AST walk (`workflows/safe_condition.py`): comparisons, `and`/`or`/`not`, arithmetic and literals only; a call, attribute, subscript or unknown name raises and the branch is false. A repeat of a string, list or tuple that would build more than 10,000 items is refused the same way, never allocated. Pinned by `fichero-server/tests/unit/workflows/test_workflows_safe_condition.py`.
- `workflows.run.controls-are-fire-and-forget` — **[GAP]** (#4402) pause/resume/stop
  buttons fire the endpoint and apply no local state update, so Resume can
  appear to do nothing. Stop reaching a long call or a running page is owned by
  `activity.run.stop-reaches-in-flight-calls` (`ui/activity-pane.md`); this line keeps
  the buttons' own state (2026-07-29 review F7). Folded into #4312. **Partial
  progress, verified at HEAD 2026-09-19 (moved here from the `activity` legacy
  milestone fold, #4402):** the underlying cancellation check is no longer
  scoped to the parallel fan-out branch alone — `builder.py` now checks
  `cancellation_requested(run_id)` at a second, shared per-item
  progress-reporting callback reached by every per-item tool loop, with a code
  comment citing #4402 by number and explaining the generalization ("checking
  here reaches all of them without editing thirty loops, and cannot drift out
  of sync with them the way thirty separate checks would"). `pause_requested`
  shares the identical boundary, checked after cancel ("a run that was both
  paused and stopped is stopped"). This narrows the GAP but does not close it:
  the local-state-update half of this behavior (Resume appearing to do
  nothing) is untouched, and coverage of a single long call with no per-item
  loop, or a purely serial non-looping node boundary, was not independently
  re-verified.
- `workflows.run.trace-view-in-the-app` — **[GAP]** (#4312, Step 4.4) the app shows a run's trace read-only: each planned step with its status (including `not_run`), its artifacts and how long it took, from `GET /api/workflow-execution/threads/{id}/run` (`steps`, `progress_timeline`, `diagram_svg_url`).
- `workflows.run.trace-view` — **[PARTIAL]** (engine built, #4284: `GET /api/workflow-execution/threads/{id}/run` serves one record per planned step, `not_run` explicit, joining snapshot, timeline and artifacts, with the diagram and usage; pinned by `fichero-server/tests/unit/workflows/test_run_steps.py` and `test_run_step_failure_legibility.py`, 23 pass 2026-11-02; the app's view is `workflows.run.trace-view-in-the-app`, Step 4.4.) Was: no read-only "what actually happened"
  per-run trace view exists yet, though the review found most of the needed
  data (checkpoints, `progress_timeline`, Mermaid diagrams) already persisted
  — three leaks to plug, not new architecture (2026-07-29 review §3.3). ISSUE:
  #4312 (trace is one leg of the EPIC).
- `workflows.run.scoreboard-quality-and-cost` — **[PROPOSED]** (DEFERRED, manager ruling 2026-11-02: no definition of "quality" yet; the issue stays open; see Deferred under Build order) no per-workflow
  scoreboard tracking quality/cost over time. ISSUE: #4344.
- `workflows.run.cost-tracking-per-node` — **[PARTIAL]** (Step 2.2, #4343) each step record of `GET /api/workflow-execution/threads/{id}/run` carries `model_calls`, `total_tokens`, `cost_usd` and `cost_priced` from its timeline entry, present only when the step called a model, `cost_usd` null (never 0) when nothing could be priced; the run's own total is `run_usage` beside it. Pinned by `fichero-server/tests/unit/workflows/test_cost_per_node_to_spec.py`. The app's trace shows them in Step 4.4. Was: no per-node/per-workflow
  spend visibility. ISSUE: #4343.
- `workflows.run.comparison-node` — **[PROPOSED]** (DEFERRED, manager ruling 2026-11-02: creative-director triage undecided; the issues stay open; see Deferred under Build order) (#4797) **RESHAPED (creative-director ruling, 2026-09-18, same as
  `research.md`'s `research.compare-folds-into-chat`):** the RESULT side of this design is
  retired — there is no persisted comparison node, view or window; a comparison's result is two
  sibling artifacts shown in two Reader panes with a diff lens. The PRODUCING side survives: a
  "run with A and B" action (today's Compare Models node-popover action, `node-config.md` F13)
  over two prompts or two workflows. How much of #4328 (node design), #2526 (comparison as a
  sidebar-level capability) and #1339 (loove integration — loove itself stays a window, a
  diagnostic matrix) survives that reshaping is a creative-director triage, not decided here;
  the three issues stay open. → #4705 owns the pane-side replacement (its own not-yet-numbered
  increment).

### C2. Selection routing — reaching the editor at all

> Placement (which pane renders what) stays `modes-to-panes.md`'s job, per this spec's own
> scope note above. This one behavior is about whether a workflow SELECTION reaches the editor
> at all, from two different entry points — a prerequisite to placement, not a placement
> question itself.

- `workflows.selection.library-row-opens-editor` — **[BROKEN]** (#4882) selecting a workflow in
  the SIDEBAR opens the node editor correctly. Selecting the SAME workflow as a row inside the
  LIBRARY view does not — the proper interface does not appear (maintainer test, 2026-09-19
  morning). Under `modes-to-panes.md`'s "nodes not modes" ruling, a workflow is one node, and
  the pane plan should give the same surfaces wherever it is selected, regardless of whether
  the selection came from the sidebar tree or a Library row. **Cause, verified at the tree:**
  (1) In every Library view mode, the workflow-opening route lives in `openDocument`
  (`LibraryView+Selection.swift`), reached ONLY from `handleDoubleClick`, wired to
  `.onTapGesture(count: 2)` (`LibraryView+TableView.swift:39`, `+IconMode.swift:54,125`,
  `+ListView.swift:98,156`, verified in each file). A single click only calls `handleTap`,
  which writes the selection binding and nothing else. The sidebar, by contrast, routes on a
  single click. (2) Design root, same family as `panes.model.per-pane-scope-and-kind-unread`
  above: `PaneContentPlan.plan` (`Views/Shell/PaneContentPlan.swift:151-165`, verified)
  special-cases an entity SELECTION under `.library` mode (`if entitySelection, case .library =
  mode`) but has no equivalent branch for a selected-but-not-yet-mode-switched workflow node —
  so the ratified rendition (canvas in Source, run log in Reader) appears only once something
  else flips `AppViewMode` to `.workflow`; a mere Library-row SELECTION never does that.
  Expected per "nodes not modes": selecting a workflow node should give those surfaces
  directly, with no mode flip and no double-click required. (3) Secondary, narrower, also
  verified: `SidebarView+ViewComponents.swift`'s `applySidebarSelectionProposal` skips the
  reroute when the proposed primary destination equals the current one
  (`if selectionState.selectedDestination != primary { … } else { // No reroute }`,
  `:189-205`) — so re-revealing the same already-selected workflow routes nothing. Unverified,
  flagged rather than guessed: whether the `.sidebarRevealDocument` observer stays mounted
  with the sidebar collapsed.
- `workflows.bar.scope-uses-the-real-primary-selection` — **[BROKEN]** (#4905) a workflow-scope
  decision must read the SAME primary selection the row the user actually acted on — never an
  arbitrary element of a `Set` (the 2026-08-09 rule this spec's own `panes-workspaces.md`
  cousin behaviors also depend on: a wrong candidate here is the same defect class as a wrong
  primary row anywhere else in the app). A guardrail enforces this, `scripts/
  check_selection_grammar.py`, and it is currently RED: `ContentView+WorkflowScope.swift:63`
  draws `candidateId = selection.first` — an arbitrary-element draw from a `Set`, not the
  published primary (`shellPrimarySelectionId`). Verified NOT from recent work: this file's
  last real change predates this week by two weeks. *Test:* the guardrail itself.

### D. The workflow bar

- `workflows.bar.selection-projected-through-accepted-inputs` — **[OK]** which
  verbs the bar shows is a pure function of the current selection against each
  workflow's server-declared `accepted_inputs`, computed in `WorkflowBarPolicy`
  with no SwiftUI (`WorkflowBar.swift:8-12`). Pinned: `WorkflowBarPolicyTests`.
- `workflows.bar.context-menu-runs-the-clicked-target` — **[OK]** (#4419, #4552, #4585) Run Workflow from a
  Sidebar or Library row's context menu runs on the whole selection when the clicked row is in it, and otherwise on
  the clicked row alone, the menu saying the selection was set aside; a folder gives its files at every depth; an
  empty or unloaded folder runs on the folder itself, never on nothing; several targets make one run with each file
  once, in the library's order. `WorkflowRunTargetResolver.resolve` and `selectionScope`
  (`fichero/fichero/Models/WorkflowRunTargetResolver.swift`), called from `SidebarItemRow+WorkflowMenu.swift` and
  `LibraryView+ContextMenu.swift`. Pinned: `fichero/Tests/Unit/general/Models/WorkflowRunTargetResolverTests.swift` (`testClickInsideSelectionRunsTheWholeSelection`,
  `testClickOutsideSelectionNarrowsAndDeclaresIt`, `testFolderResolvesDescendantsAtEveryDepth`,
  `testEmptyFolderResolvesToItselfRatherThanNothing`, `testSelectedFileAndFolderUnionIsDeduplicated`),
  `fichero/Tests/Unit/general/Models/WorkflowContextMenuTargetsTests.swift`. Folded 2026-12-04 from the plan of 2026-07-24, which said direct children only;
  the code and its tests since take every depth (#4419).
- `workflows.bar.unsaved-sequence-is-run-steps` — **[GAP]** (#4797; owner 2026-11-28) the sequence a person
  assembles in the bar and has not saved is titled "Run steps…"; saving it makes a Recipe; no label, menu item or
  tooltip of the bar says "chain" or "workflow". *Test (to write):* WorkflowBarWordsTests,
  theUnsavedSequenceIsRunStepsAndSavingMakesARecipe.
- `workflows.bar.click-appends-not-runs` — **[PARTIAL]** (implemented,
  unpinned; #4797) clicking a verb appends it to an in-progress chain; running
  is a separate, deliberate action (`WorkflowBar.swift:39-41`).
- `workflows.bar.folder-order-and-icons-served` — **[PARTIAL]** (implemented,
  unpinned; #4797) the bar's verb-group order and glyphs come from the server
  (`resources/workflow_folders.json`), not a client-side hard-coded list, so a
  server-added folder is orderable/iconable without an app release.
- `workflows.bar.labels-toggle-persists` — **[PARTIAL]** (implemented,
  unpinned; #4797) the bar's Show/Hide Labels choice writes back through
  `onSetLabels` rather than being a session-only UI toggle
  (`WorkflowBar.swift:33-36`).
- `workflows.bar.model-pin-per-step` — [OK] a step in the assembled chain can
  be pinned to a specific configured model (`modelChoices:
  [WorkflowBarModelChoice]`, `WorkflowBar.swift:26-27`). Pinned:
  `WorkflowBarModelPinTests`.
- `workflows.bar.step-popover-run-glance` — **[PARTIAL]** (built, pinned, the
  pinning suite not yet run; #5564) a chain chip's popover is a glance, not a
  list: while any step of the chain runs it shows ONLY the step running now —
  its name, the step inside it, the page by file name, its state and why (the
  engine's reason, e.g. its wait for memory); when nothing runs and the step
  has run, ONLY the chain's recent errors with their reasons, newest first, at
  most three (or that it finished with none). Everything else is one click
  away: "Details" opens the run's Activity details by the same selection and
  window the Activity table's ⓘ uses. A step that has not run keeps its "what
  it does" view. Read from the chain and `ActivityStore.runTrees`, no new
  request beyond loading a tree not yet held (`WorkflowStepRunGlance`,
  `WorkflowStepInspectPopover.swift`). Pinned: `WorkflowStepRunGlanceTests`.

- `workflows.bar.lists-tools-as-well-as-steps` — **[GAP]** (#4797; owner 2026-12-10; app) the bar lists tools as
  well as steps, each named in words (a step by the steps' table, a tool by the tools' names table,
  `designer.names.tools-have-a-names-table`), and a tool chosen there runs alone on the selection with its own
  instructions. It waits on Fichero Server running one tool alone (`recipes-window.tools.one-tool-runs-alone`): today
  a run names a saved workflow, so the bar's verbs are shipped steps only. *Test (to write):* WorkflowBarPolicyTests,
  theBarListsToolsBesideSteps.
- `workflows.bar.dims-by-ingredients` — **[GAP]** (#4797; owner 2026-12-10; app) a step or tool the selection cannot
  feed is shown dimmed with help that names the missing ingredient ("Needs lines"), from the same projection of the
  selection through `accepted_inputs` that decides today which verbs show
  (`workflows.bar.selection-projected-through-accepted-inputs`); the app keeps no second rule. Whether such a verb is
  dimmed or left out is one setting of that projection, and this line sets it to dimmed. *Test (to write):*
  WorkflowBarPolicyTests, aVerbTheSelectionCannotFeedIsDimmedAndSaysWhatItNeeds.
- `workflows.bar.edit-instructions-opens-recipes` — **[GAP]** (#4797, #6052; owner 2026-12-10; app) Option-click, or
  Edit Instructions… in a verb's menu, opens that step or tool in the Recipes window (`recipes-window.window.ways-in`);
  the bar edits no instructions itself. *Test (to write):* WorkflowBarWordsTests,
  editInstructionsOpensTheRecipesWindowOnThatRow.

### E. Default/locked workflows and folders

- `workflows.defaults.locked-container-refuses-drops` — **[OK]** the Default
  Workflows container and its subfolders render locked/purple and refuse drops
  (`Models/SidebarItem.swift:215-258`, `Models/Document.swift:597-606`).
  Pinned: `DefaultWorkflowLockTests`.
- `workflows.defaults.folder-click-opens-custom-view` — **[BROKEN]** clicking a
  legacy preset folder can open the custom workflow view instead of the
  expected folder browse, and legacy preset folders can be stuck at the tree
  root with no lock applied. ISSUE: #4186.
- `workflows.defaults.duplication-regrown` — **[PARTIAL]** the shipped preset set
  has regrown near-duplicate presets (e.g. multiple topologically-identical
  transcription presets; Catalogue exists in three shapes) — a pruning pass is
  design work, not a bug fix (2026-07-29 review F15). Today no two presets are the
  same graph with the same settings, and the five groups that share a topology are
  pinned in `test_preset_family_to_spec.py` so the set cannot grow unnoticed; which
  members to prune waits on a ruling. (#4738).
- `workflows.defaults.transcribe-family-consistent-ensemble-pattern` — **[GAP]** the
  transcribe preset family should share one pattern where the input is hard: cross-model
  ensemble → critical review surfacing disagreement → resolve only the disputed spans →
  keep uncertainty visible with provenance. Today each accuracy-critical transcriber
  (Manuscript, Paleography, HTR, Auto-Detect, Spanish Script v1/v2) applies review/ensemble
  ad hoc rather than a shared, documented graph shape; the plain/clean-input presets
  (Transcribe, Transcribe Typescript, Clean Up Text) correctly stay simple and are not in
  scope for this behavior. ISSUE: #3906.
- `workflows.defaults.ensemble-workflow-validated-end-to-end` — **[GAP]** the paleography
  ensemble workflow (the first concrete instance of the pattern above) needs a recorded,
  numeric end-to-end validation, not just a passing test: gold-standard CER against a
  paleographer-verified page, a real dispute-rate measurement on a harder (blotted/
  procesal-encadenada) page, and a cheap-tier ($vision_small local model) calibration
  measurement — with the numbers written into the workflow's own notes. ISSUE: #3905.
- `workflows.defaults.chains-not-persisted` — **[PARTIAL]** workflow chains
  assembled interactively are in-memory only — lost on restart, and can leak
  across libraries/users. Step 3.4: a chain made with a library named is stored in that
  library (`ChainStore`, a `LibrarySetting` row), survives a restart and is not seen from
  another library; pinned by `test_defaults_resolution_to_spec.py`. Left: a caller that
  names no library still gets the process's in-memory chains, and per-user scoping inside
  one library is not done. ISSUE: #3181.
- `workflows.defaults.scope-contract-undeclared` — **[PARTIAL]** a workflow has no
  declared contract for its source kind, fan-out, or where its output attaches
  — needed so scope-widening bugs (the class the confirm/cancel gate patched
  point-fashion, `workflows.run.scope-widening-confirmed`) get closed
  structurally rather than one at a time. ISSUE: #4397.
  **Engine built (Step 1.1): `workflow_scope` in `workflows/validation.py` — `config.scope` when declared, else folder-level when a node's tool is in `FOLDER_LEVEL_TOOLS` (`catalogue`), else per file — served as `scope` and `scope_sentence` on every workflow; the run menu (Step 4.1) is the Swift half.**
  **Ruled 2026-10-04 (#4397):** each workflow declares its scope, per file or once per folder; a
  folder-level run's output is attached to the folder; the run menu says which before the person
  runs it (`workflows.defaults.declared-scope`).
- `workflows.defaults.declared-scope` — **[PARTIAL]** (#4397) every workflow declares whether it runs
  per file or once per folder. A once-per-folder run attaches its output to the folder, not to a
  file in it, and the run menu names the scope ("Runs on each of N files" or "Runs once on this
  folder") before anything runs. (Ruled 2026-10-04.)

### F. Folders of workflows (library/organization)

- `workflows.folders.route-ordered-not-alphabetical` — **[PARTIAL]**
  (implemented, unpinned; #4797) the server-declared folder order follows the
  actual processing route (image editing → … → export), not alphabetical or
  client-invented order (`workflow_folders.json:2`).
- `workflows.folders.unknown-folder-still-visible` — **[PARTIAL]** (implemented,
  unpinned; #4797) a folder absent from the served list sorts after the known
  route with a fallback glyph rather than being hidden (`workflow_folders.json:2`).
- `workflows.folders.empty-states-suggest-a-workflow` — **[GAP]** an empty
  state (e.g. a folder with nothing transcribed) does not yet offer the
  workflow that would fill it. ISSUE: #4387.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | `WorkflowSavePolicy.canAutoSave`, `WorkflowBarPolicy` selection projection, `WorkflowOutputLog` source-tool exclusion | `fichero/Tests/Unit/general/Views/Workflow/*Tests.swift` |
| Availability (Swift) | y | canvas/inspector/run-log reachable given a workflow selection | same, `AppSource.root()` |
| Backend (pytest) | y | `validate_port_connection`, `activity_store` run status/timeline, default-workflow seeding | `fichero-server/tests/unit/workflows/**` |
| MCP | n | workflows are not currently exposed as MCP tools beyond `fichero_workflow_*` wrappers — out of scope for this spec | — |
| CLI | y | `fichero workflow run`/`status`/`list` wire the same endpoints the UI uses | `fichero-cli/tests/test_workflow_*.py` |
| Click-around (XCUITest, Mac) | y | open a workflow, add/connect a node, run it, read the output log | `fichero/Tests/UI/general/<WorkflowFlow>UITests.swift` |
| iPhone (iOS) | n (canvas editing is Mac-only today; the bar/run log may reach iOS later) | — | — |
| iPad | n (same) | — | — |
| Load (#4634) | n | not yet scoped for this surface | — |

Pure-policy tests first: `WorkflowSavePolicy.canAutoSave` and `WorkflowBarPolicy`
are both already designed to be tested without a window (no SwiftUI in either) —
the highest-leverage, cheapest tests to land first, ahead of any XCUITest.

## Build order

Steps a long-running builder can take from the heading, engine before Swift, one commit per step. A step flips its behaviours' tags only with its test green; `Depends on` defaults to the step before. Open question 4 (hide non-executable tools) is already met by #4322, and `workflows.canvas.16-palette-tools-cannot-execute` and `workflows.canvas.edge-legality-matches-engine` are [OK] (above). The step that needs the owner is 1.5.

### Stage 1 — engine: declared scope, honest runs, provenance

Engine only, one pytest per step. Each step flips its tags only with its test green. Tests are `fichero-server/tests/unit/workflows/test_*_to_spec.py`, each named for the step's behaviours and written first (red).

#### Step 1.1 — Declared scope on every workflow (#4397)
- Behaviours: `workflows.defaults.scope-contract-undeclared`, `workflows.defaults.declared-scope`
- Tests: fichero-server/tests/unit/workflows/test_declared_scope_to_spec.py (exists)
- Size: S

#### Step 1.2 — A run's id and step name reach its artifacts (#4312)
- Behaviours: `workflows.run.provenance-run-id-on-artifacts`
- Tests: fichero-server/tests/unit/workflows/test_run_artifact_provenance.py
- Size: M

#### Step 1.3 — A paused run can be cancelled, deleted and resumed; a failed run frees its documents (#4312)
- Behaviours: `workflows.run.pause-is-dead-end`, `workflows.run.stuck-processing-on-cancel-fail`
- Tests: fichero-server/tests/unit/workflows/test_run_lifecycle_vocabulary.py, fichero-server/tests/unit/workflows/test_finalize_run_documents.py
- Size: M

#### Step 1.4 — Stop reaches every boundary, including a serial node with no per-item loop (#4402)
- Behaviours: `workflows.stop-cancels-at-every-boundary`
- Tests: fichero-server/tests/unit/workflows/test_stop_at_every_boundary_to_spec.py
- Size: M

#### Step 1.5 — Text Reflow's AI refinement refines or says why; remove the option (owner ruling 2026-11-02, #5921)
- Behaviours: `workflows.text-reflow.ai-refinement-works`
- Tests: fichero-server/tests/unit/workflows/test_text_reflow_has_no_ai_option_5921.py
- Size: S

#### Step 1.6 — The served requires_vision is true, false or unknown, with the OpenAPI and Swift regeneration for Stage 1 (#4506)
- Behaviours: `workflows.requires-vision-unknown`
- Tests: fichero-server/tests/unit/workflows/test_served_contract_to_spec.py, fichero-server/tests/unit/workflows/test_requires_vision_unknown_4506.py
- Size: S

### Stage 2 — engine: trace, cost, dry run

Engine only; the served shapes land with one OpenAPI regeneration at the end of the stage.

#### Step 2.1 — A read-only trace of what a run did (#4312)
- Behaviours: `workflows.run.trace-view`, `workflows.run.output-log-live`
- Tests: fichero-server/tests/unit/workflows/test_run_steps.py, fichero-server/tests/unit/workflows/test_run_step_failure_legibility.py
- Size: M

#### Step 2.2 — Cost per node and per workflow, and the estimate up front (#4343, #1818)
- Behaviours: `workflows.run.cost-tracking-per-node`, `workflows.canvas.cost-estimate-up-front`, `workflows.canvas.cost-chip-counts-vision-and-unpriced`
- Tests: fichero-server/tests/unit/workflows/test_cost_per_node_to_spec.py
- Size: M

#### Step 2.3 — Test / Dry Run (#4370)
- Behaviours: `workflows.canvas.dry-run`
- Tests: fichero-server/tests/unit/workflows/test_dry_run_to_spec.py
- Size: M

#### Step 2.5 — Measure the source node's memory before changing it (#4390)
- Behaviours: `workflows.source-node-memory-measured`
- Tests: fichero-server/scripts/measure_source_node_memory.py
- Size: S

`fichero-server/scripts/measure_source_node_memory.py` builds a temporary library (never the app's database) and prints peak RSS; proven at 50 pages on the Pro (2.0 MB of page text held in state, 3.4 MB RSS growth, linear in pages). The 500-page baseline is run on the M4 iMac, not the Pro (command in the handoff); the result (500 pages x 40 KB: 20,480,000 B of page text in state, +44.7 MB peak RSS) is in `docs/contributor_manual/design/workflow-source-node-memory.md`. (Step 2.4, the scoreboard and the comparison node, is deferred: see Deferred.)

#### Step 2.6 — The source node emits ids and hydrates documents per batch (#4390)
- Behaviours: `workflows.source-node-hydrates-lazily`
- Tests: fichero-server/tests/unit/workflows/test_source_node_hydrates_lazily_to_spec.py
- Depends on: 2.5
- Size: M

### Stage 3 — engine: presets and defaults

Engine only.

#### Step 3.1 — Every shipped preset proven on both axes; (Untested) only until then (#4369, #4501)
- Behaviours: `workflows.defaults.every-preset-proven-on-both-axes`, `workflows.preset-validated`
- Tests: fichero-server/tests/unit/workflows/test_presets_proven_to_spec.py
- Size: M

#### Step 3.2 — Near-duplicate presets pruned and the transcribe family follows one ensemble pattern (#4738)
- Behaviours: `workflows.defaults.duplication-regrown`, `workflows.defaults.transcribe-family-consistent-ensemble-pattern`, `workflows.defaults.ensemble-workflow-validated-end-to-end`
- Tests: fichero-server/tests/unit/workflows/test_preset_family_to_spec.py
- Size: M

#### Step 3.3 — Translate double-checks by default; extraction has a consistency pass (#3907, #3909)
- Behaviours: `workflows.defaults.translate-crosschecks-by-default`, `workflows.defaults.extraction-has-consistency-pass`, `workflows.translate-from-artifact-menu-runs`
- Tests: fichero-server/tests/unit/workflows/test_translate_and_extraction_checks_to_spec.py
- Size: M

#### Step 3.4 — Defaults resolve from the app; user definitions are user-level; chains persist (#4450, #4277, #3181)
- Behaviours: `workflows.defaults-resolve-from-the-app-not-the-library`, `workflows.defaults.recipes-user-level-runs-library-pinned`, `workflows.defaults.chains-not-persisted`
- Tests: fichero-server/tests/unit/workflows/test_defaults_resolution_to_spec.py
- Size: M

#### Step 3.5 — The bar's Catalogue item runs; folder order and empty states are served (#3387, #4387)
- Behaviours: `workflows.bar.catalogue-menu-item-runs`, `workflows.bar.folder-order-and-icons-served`, `workflows.folders.route-ordered-not-alphabetical`, `workflows.folders.unknown-folder-still-visible`, `workflows.folders.empty-states-suggest-a-workflow`
- Tests: fichero-server/tests/unit/workflows/test_bar_and_folders_served_to_spec.py (not yet written)
- Size: M

### Stage 4 — Swift: the run surface

Swift, after the Stage 1-3 regeneration. Pure types are verified with a standalone `swiftc` script; the landing check builds the rest.

#### Step 4.1 — The run menu names the scope before anything runs (#4397)
- Behaviours: `workflows.bar.scope-uses-the-real-primary-selection`, `workflows.bar.click-appends-not-runs`
- Tests: fichero/Tests/Unit/general/Models/WorkflowRunScopeTests.swift (exists)
- Size: S

#### Step 4.2 — Pause, Resume and Stop show their state at once (#4402)
- Behaviours: `workflows.run.controls-are-fire-and-forget`, `workflows.bar.step-popover-run-glance`, `workflows.bar.labels-toggle-persists`, `workflows.run.source-tools-excluded-from-file-columns`
- Tests: fichero/Tests/Unit/general/Workflow/WorkflowRunControlsTests.swift (not yet written)
- Size: S

#### Step 4.3 — Selecting a workflow opens its editor; switching never blocks on a stale one (#4882, #4893)
- Behaviours: `workflows.selection.library-row-opens-editor`, `workflows.canvas.switching-workflow-blocks-the-stale-editor`, `workflows.defaults.folder-click-opens-custom-view`
- Tests: fichero/Tests/Unit/general/Workflow/WorkflowSelectionTests.swift (not yet written)
- Size: M

#### Step 4.4 — The app shows a run's trace, read-only (#4312)
- Behaviours: `workflows.run.trace-view-in-the-app`
- Tests: fichero/Tests/Unit/general/Workflow/WorkflowRunTraceTests.swift (not yet written)
- Size: M

#### Step 4.6 — The editor's Test button shows what a dry run found (#4370)
- Behaviours: `workflows.canvas.dry-run-button`
- Tests: fichero/Tests/Unit/general/Workflow/WorkflowDryRunTests.swift (not yet written)
- Depends on: 2.3
- Size: S

#### Step 4.7 — The bar's unsaved sequence is "Run steps…"; saving it makes a Recipe (#4797)
- Behaviours: `workflows.bar.unsaved-sequence-is-run-steps`
- Tests: WorkflowBarWordsTests (to write)
- Size: S

#### Step 4.8 — The bar dims by ingredients and offers Edit Instructions… (#4797)
- Behaviours: `workflows.bar.dims-by-ingredients`, `workflows.bar.edit-instructions-opens-recipes`
- Tests: WorkflowBarPolicyTests, WorkflowBarWordsTests (to write)
- Work: after `recipes-window.md` Step 1.2, which makes the window Edit Instructions… opens.
- Size: S

#### Step 4.9 — The bar lists tools as well as steps (#4797)
- Behaviours: `workflows.bar.lists-tools-as-well-as-steps`
- Tests: WorkflowBarPolicyTests (to write)
- Work: after `recipes-window.md` Step 4.2 (Fichero Server runs one tool alone) and `../source/processing-model.md` Step 1.2 (the tools' names).
- Size: S

### Stage 5 — Swift: the canvas

Swift.

#### Step 5.1 — The canvas draws ports from the registry only, shows every executable tool, and renders nodes and edges as designed (#4736, #2440, #4797)
- Behaviours: `workflows.canvas.renders-nodes-edges-ports`, `workflows.canvas.hidden-tools-in-palette`, `workflows.canvas.every-node-editable-tool`, `workflows.canvas.ports-come-from-registry`
- Tests: fichero/Tests/Unit/general/Workflow/WorkflowCanvasPortsTests.swift (not yet written)
- Size: M

#### Step 5.2 — Fan-out is editable; edges are selectable and deletable; a node says what it reads and writes (#2442, #2524, #1660)
- Behaviours: `workflows.canvas.fan-out-editable`, `workflows.canvas.edges-selectable-and-deletable`, `workflows.canvas.node-shows-reads-and-writes`
- Tests: fichero/Tests/Unit/general/Workflow/WorkflowCanvasEdgesTests.swift (not yet written)
- Size: M

#### Step 5.3 — Arrange and resize; version history; duplicate to edit pinned (#4340, #4342)
- Behaviours: `workflows.canvas.arrange-and-resize`, `workflows.canvas.version-history`, `workflows.canvas.duplicate-to-edit`
- Tests: fichero/Tests/Unit/general/Workflow/WorkflowCanvasHistoryTests.swift (not yet written)
- Size: M

#### Step 5.4 — One icon for a workflow node, protected folders look protected (#4516, #4514)
- Behaviours: `workflows.nodes-have-one-icon-in-sidebar-and-library`, `workflows.default-folders-visibly-protected`
- Tests: fichero/Tests/Unit/general/Workflow/WorkflowNodeIconTests.swift, fichero/Tests/Unit/general/Workflow/WorkflowSavePolicyTests.swift (not yet written)
- Size: S


### Deferred (manager ruling 2026-11-02; not dropped, the issues stay open)

- #4344, `workflows.run.scoreboard-quality-and-cost`: there is no definition of "quality" yet, so there is nothing to build a scoreboard from.
- #4328, `workflows.run.comparison-node`: the creative director's triage of what survives the 2026-09-18 reshaping is undecided.

## Rulings

- **2026-10-04 (maintainer, #4397):** each workflow declares its scope (per file, or once per
  folder); a folder-level run's output is attached to the folder; the run menu says which before
  the person runs it (`workflows.defaults.declared-scope`).

## Decisions

- 2026-11-28 owner: q.3 The bar that runs several things over a selection: what is its unsaved chain called? Answer: "Run steps…"; saving the sequence makes a Recipe. (moved from the questions list, #8514)
- undated: Decision with no spec home or a partial one: Recipes: models check each other, never themselves; disputed spans go to a stronger model; zooming in as the accuracy lever (deleted 2026-07-16 paleography transcription workflow, b6e91e7476). First worked example of a compound tool; belongs in the vocabulary spec. Phase 2. (moved from the master plan of 2026-11-28, §15.1 row 7, #8514)

## Open questions for the creative director

1. **Answered** (design lead 2026-10-04, applying the spec's lean): Keep it a separate spec with its own milestone, `workflow-node-config`. **Should `workflow-node-config.md` fold wholesale into this spec, or stay a
   separate sub-spec it's cross-referenced from?** Recommendation: keep it
   separate for now (it's APPROVED and shipped; folding it in would force a
   Status downgrade or a split-status file) but give it its own
   `Milestone: workflow-node-config` so it stops being a milestone-orphan, and
   have this spec's milestone `workflows` be the umbrella the creative
   director tracks both under.
2. **Answered** (design lead 2026-10-04, applying the spec's lean): Rename #252 to `workflows` and close the duplicate. **Which of the two open "Workflow View" (#252, 24 open) and "Workflows"
   (29 open) milestones becomes the canonical `workflows` milestone this spec
   points at?** Recommendation: rename #252 to `workflows` (larger, more
   actively triaged) and re-target #… 's open issues onto it, closing the
   duplicate.
3. **Answered** (design lead 2026-10-04, applying the spec's lean): Before the canvas moves to a Preview pane. **Is the canvas edge-legality fix (engine-owned table, client consumes it)
   worth doing before or after the modes-to-panes canvas-relocation
   (increment 2)?** Recommendation: before — moving the canvas to a narrower
   Preview pane (per modes-to-panes) makes a wrong, silently-drawable edge even
   easier to create by accident in cramped space.
4. **Should the ~16 non-executable palette tools (#4312 area, review F11) be
   hidden from the palette immediately, or left visible with a "not yet
   runnable" affordance while they're built out?** Recommendation: hide
   immediately — a palette entry that fails at graph-build time is worse than
   an absent one; re-add as each tool ships a real `@register_tool`.
5. **Answered** (design lead 2026-10-04, applying the spec's lean): File it now as a small scoped issue; it is filed as #4738. **Does `workflows.defaults.duplication-regrown` (near-duplicate presets)
   get its own issue now, or wait for the broader "Workflow verification
   program" (#4369) to surface it as one of its findings?** Recommendation:
   file it now as a small, scoped issue — pruning is cheap and #4369 is a
   large audit that may not land soon.
6. **Answered** (design lead 2026-10-04, applying the spec's lean): Re-check by hand before trusting the tag; that re-check was done on 2026-09-18 and is pinned by `WorkflowEditorRunGateTests`, so the [OK] stands. **Is `workflows.run.wrong-scope-runs-whole-folder` (#4396) actually closed
   by the `widensBeyondSelection` confirm/cancel flow already in
   `WorkflowEditor.swift:33-36`, or still reproducible?** This spec could not
   confirm live behavior this session (no running engine); needs a quick
   manual re-check before the behavior tag is trusted either way.
7. **Answered** (design lead 2026-10-04, applying the spec's lean): Yes to typed inputs and outputs, chains checked before they run and one general segment-cut-and-hand-off step, after tracing the duplicate paths first and fixing the `kraken_model` parameter drift. **Recorded request, not decided here** (from the source-model spec work, branch
   `spec/page-model`, `specs/source/models-chains-and-projects.md` — not in this tree): that
   workflow steps declare a job with a TYPED input and output, that a chain is checked before
   it runs (not only at each node's own runtime), and that ONE general "cut each segment's
   picture and hand it to any reader" step replace what the request describes as three or four
   duplicate paths (`economy_htr`, `align_transcript`'s own special case, and Kraken's own
   segment-then-read pair). **The "duplicate paths" claim itself is UNVERIFIED by this spec** —
   not independently traced to confirm those specific tools actually duplicate one another's
   segment-cutting logic; recorded as asked, not investigated. Separately, VERIFIED: a real
   parameter-name drift exists between `kraken_model` and `kraken_recognition_model` —
   `transcribe.py`'s own tool input schema and its default-workflow JSON both name the field
   `kraken_model`, but it's passed through as `kraken_recognition_model=inputs.get
   ("kraken_model")` into `vision_base.py`'s own parameter of that (different) name — both
   names genuinely exist in the codebase today, confirmed by grep, not a hypothetical. See also
   `workflow-node-config.md`, which owns the node-popover half of this surface.

8. **Superseded by `../source/processing-model.md` section J (owner, 2026-12-13, #8125): 46 of the 59 shipped graphs are retired and the rest become one step for many saved graphs; the later ruling wins and "none are pruned" no longer holds.** Was: **Ruled** (manager, owner-delegated, 2026-11-02): **Which near-duplicate presets are pruned (#4738)?** None. Presets that differ only in config are real choices for people; they stay and are pinned by `test_preset_family_to_spec.py`. **Proposal for the owner, not acted on:** the three `analyze` presets (Modernización, Regesto, Translate to English) and the four `detect_regions` presets differ only in prompt or engine, so they look like one preset with a choice, not four; if the owner agrees, that is a UI change (a chooser) and not a deletion. No preset is removed.
9. **Ruled** (same): **What is the one ensemble pattern for the transcribe family (#3906)?** N transcribe nodes (different readers) feeding one critical-review node that compares them, feeding one resolve node that touches only the disputed spans, using existing nodes and no new node types. It is specified here and not yet shipped as a preset; `workflows.defaults.transcribe-family-consistent-ensemble-pattern` stays [GAP] until a preset has that shape.
10. **Ruled** (same): **Is `workflows.defaults.ensemble-workflow-validated-end-to-end` (#3905) claimed?** No. Its CER, dispute-rate and cheap-tier numbers need a run against a real model; nothing here has made one. The issue stays open.

## Sources folded in

Per the manager's instruction to fold still-true design content from agent-work
files triaged `MERGE-INTO-SPEC → Workflows` in
`INVENTORY_mode_specs.md` §3/§5, and to list which are now superseded (a report
only when written; the tracked notes named here were read again and deleted in November 2026):

- The node-editor review of 2026-08-02 (a working note, since deleted) — **superseded**
  for its Finding 1 (edge-legality divergence) and Finding 2 (fabricated
  fallback ports), both carried into §A above as `[BROKEN]`/`[BROKEN-partial]`
  behaviors. Its Finding 3 (no tests assert canvas/engine agreement) is carried
  into this spec's Test matrix as the pure-policy-first recommendation.
- The workflow results review of 2026-07-29 (a working note, since deleted) — **superseded** for its §2
  P0/P1 findings (F1–F11) folded into §C `workflows.run.*` behaviors above, and
  its §3 target-design sections (results surfacing, provenance-first artifact
  browser, per-step trace, activity model) which back the `[GAP]` tags and the
  #4312 EPIC cross-reference. Its §3.5 node-editor findings are folded into §A
  alongside the 2026-08-02 review. NOT superseded: its P2 findings F14–F20
  (artifact ordering, default-workflow duplication F15, AI-tier/preflight
  gaps F16, LangChain observability F17, sub-workflow DB-vs-JSON drift F18,
  stubbed E2E tests F19, activity-plumbing races F20) are evidence for this
  spec's `[GAP]`s; with the review deleted, the issues cited beside those `[GAP]`s are the record.
- The workflow issue drafts (a working note, since deleted) — the issue-draft
  source for many of the ISSUE numbers cited above (#4312 and its siblings were filed
  from it); the issues are the record, and the drafts were not folded into
  this spec.
- The text-workflows exercise report (a working note, since deleted) — **partially folded**: its
  quality findings (programmatic cleaner destroying tally-page numbers,
  DeepL host/quota misdiagnosis, translation prompt trailing-space tune,
  Capture-OCR-and-Transcribe wrong-file bug) are all backend/tool-behavior
  fixes already committed (see its own "Commits" section) rather than open
  design gaps — NOT carried into this spec's Behaviors, since they are
  fixed-and-shipped tool internals, not surface design. Its "Open
  rulings / not fixed" section (library-scoped settings collide across
  concurrent runs; CLI short-id resolution for `workflow run`; economy-preset
  fresh-install refusal) feeds `workflows.defaults.scope-contract-undeclared`
  (#4397) and is worth a future pass, not carried as its own behavior id here
  to avoid inventing an id for content that is process-note-shaped, not
  surface-shaped.
- The workflow exercise report of 2026-09-02 (a working note, since deleted) — **not
  folded**: it is the earlier sibling of the text-workflows report, covering the same
  class of tool-execution defects (already fixed/committed per its own account) rather
  than surface design.
- The July 2026 context-menu run-workflow design and its plan (working notes, since deleted) — folded as
  `workflows.bar.context-menu-runs-the-clicked-target` (2026-12-04); the resolver's rule changed after the plan: a
  folder gives its files at every depth, not its direct children only.

Not folded (per the inventory's own "not reviewed line-by-line" budget note):
the manual-capability-reference and grand-sweep notes (read in November 2026 and deleted;
neither left Workflows design to fold) and
`agent-work/design/view-unification-notes.md` — these came up in the original
broad grep as cross-cutting UI surveys, not Workflows-specific; worth a second
pass in a future revision of this spec, not read this session.

## Issue map (milestone `workflows` #293, redone 2026-09-18 after the truncated-fetch bug
was fixed — see `scripts/spec_pipeline.py`'s `GH_ISSUE_FETCH_LIMIT`)

Every OPEN issue on this milestone (56, the real count — the first pass under-counted at 29
because the fetch silently truncated at 1000 issues), mapped to the behavior it covers or
marked UNCOVERED. `nodeconfig.*` issues (milestone `workflow-node-config` #298, its own spec)
are out of scope for this table — see that spec's own behaviors, all already cited.

| Issue | Title | Behavior | Note |
|-------|-------|----------|------|
| #4186 | Default Workflows: legacy preset folders stuck at root, no locks, folder click opens custom view | `workflows.defaults.folder-click-opens-custom-view` | cited |
| #4312 | EPIC: Every run tells you what it did — provenance, trace, honest controls | `workflows.run.provenance-run-id-on-artifacts`, `.pause-is-dead-end`, `.stuck-processing-on-cancel-fail`, `.controls-are-fire-and-forget`, `.trace-view` | cited (5 behaviors) |
| #4340 | Canvas follow-ons: resize handles, trackpad pan, arrange commands | `workflows.canvas.arrange-and-resize` | cited |
| #4342 | Workflow version history: snapshots + visual diff | `workflows.canvas.version-history` | cited |
| #4343 | Cost tracking: per-node and per-workflow spend | `workflows.run.cost-tracking-per-node` | cited |
| #4344 | Per-workflow scoreboard: quality and cost tracked over time | `workflows.run.scoreboard-quality-and-cost` | cited |
| #4370 | Test / Dry Run button on a workflow | `workflows.canvas.dry-run` | cited |
| #4387 | Empty states should offer the workflow that fills them | `workflows.folders.empty-states-suggest-a-workflow` | cited |
| #4397 | Workflows need a declared scope contract | `workflows.defaults.scope-contract-undeclared` | cited |
| #4402 | Cancellation check is scoped to the parallel fan-out branch only, not every boundary | `workflows.run.controls-are-fire-and-forget` | cited — moved here 2026-09-19 from the `activity` legacy milestone fold, per the ruling that an issue lives on the milestone of the spec that owns its behaviour |
| #4478 | Decide the six port conversions the old editor permitted | `workflows.canvas.edge-legality-matches-engine` | cited |
| #4893 | Workflow editor stays editable over the previous workflow's nodes while the next loads, and two separate autosaves exist | `workflows.canvas.switching-workflow-blocks-the-stale-editor` | cited — new 2026-09-19 |
| #4736 | `workflows.canvas.ports-come-from-registry` — client fabricates fallback ports | `workflows.canvas.ports-come-from-registry` | cited |
| #4738 | `workflows.defaults.duplication-regrown` — near-duplicate default presets regrown | `workflows.defaults.duplication-regrown` | cited |
| #4746 | `workflows.canvas.16-palette-tools-cannot-execute` | `workflows.canvas.16-palette-tools-cannot-execute` | cited |
| #4797 | ui/workflows.md: 9 behaviors implemented but unpinned | `workflows.canvas.renders-nodes-edges-ports`, `.canvas.duplicate-to-edit`, `.run.output-log-live`, `.run.source-tools-excluded-from-file-columns`, `.bar.click-appends-not-runs`, `.bar.folder-order-and-icons-served`, `.bar.labels-toggle-persists`, `.folders.route-ordered-not-alphabetical`, `.folders.unknown-folder-still-visible` | cited (this pass's own bucket issue, 9 behaviors) |
| #1818 | Show workflow cost estimate up front | `workflows.canvas.cost-estimate-up-front` | cited |
| #2440 | Show the hidden tools (tool/node palette not showing all available tools) | `workflows.canvas.hidden-tools-in-palette` | cited |
| #2441 | Every workflow node must be an editable tool | `workflows.canvas.every-node-editable-tool` | cited |
| #2442 | Make workflow fan-out editable + understandable | `workflows.canvas.fan-out-editable` | cited |
| #2443 | Audit workflow node editor for parity with backend workflow capabilities | `workflows.canvas.ports-come-from-registry` | cited (umbrella; #4736 above is the precise fallback-port claim) |
| #3181 | Chains are in-memory only — lost on restart, leak across libraries/users | `workflows.defaults.chains-not-persisted` | cited |
| #4328 | Comparison node: document-aware ports, persisted results, current model defaults | `workflows.run.comparison-node` | **RESHAPED this pass — needs CD triage** — the result is panes + a diff lens now (CD ruling, 2026-09-18), never a node; the behavior line is retired, pointing at → #4705 |
| #2526 | Comparison is a sidebar-level capability, not buried in the workflow tool | (reshaped, see #4328) | **NEEDS CD TRIAGE** — the ruling itself compares two prompts OR two workflows, which is this issue's claim |
| #1339 | Comparison framework: integrate loove | (reshaped, see #4328) | **NEEDS CD TRIAGE** — same ruling; loove itself stays a window (diagnostic matrix), per the ruling |
| #3907 | Translation workflows: cross-check default; consolidate Translate/DeepL/Double-Check | — | **UNCOVERED** — cluster: transcription/translation presets |
| #3909 | Extraction / Catalogue workflows: verify / consistency pass | — | **UNCOVERED** — cluster: transcription/translation presets |
| #4306 | Translate from artifact context menu fails with an error | — | **UNCOVERED** — cluster: transcription/translation presets |
| #4633 | Transcribe fan-out: cloud provider 401 after several images | — | **UNCOVERED** — cluster: transcription/translation presets |
| #970 | OCR bounding boxes: persist per-text-region bbox, tie KG claims to them | — | **UNCOVERED** — cluster: bounding-box capture |
| #1659 | Align clean transcript ↔ Apple Vision bboxes → highlight entities on the page | — | **UNCOVERED** — cluster: bounding-box capture |
| #1834 | Capture line-level bounding boxes during transcription | — | **UNCOVERED** — cluster: bounding-box capture (near-duplicate of #970/#2104 — worth a triage pass on its own) |
| #2104 | Transcription (VLM / Apple Intelligence) must capture per-region bounding boxes | — | **UNCOVERED** — cluster: bounding-box capture (near-duplicate of #970/#1834) |
| #4309 | Capture text bounding boxes on first pass in all vision workflows | — | **UNCOVERED** — cluster: bounding-box capture |
| #754 | Analysis tool: Sentiment classifier | — | **UNCOVERED** — cluster: tool capabilities & registry |
| #755 | Analysis tool: Plagiarism / near-duplicate detection across library | — | **UNCOVERED** — cluster: tool capabilities & registry; redirected here 2026-09-19 from `kg-enrichment.md`'s legacy milestone fold (a weaker fit there — this is a new ANALYSIS TOOL, a workflow-registry capability, not an entity-attribute enrichment) |
| #1648 | Export a workflow as a portable LangGraph project | — | **UNCOVERED** — cluster: tool capabilities & registry |
| #1836 | [Apple] Upgrade fm-bridge to Foundation Models 2026 | — | **UNCOVERED** — cluster: tool capabilities & registry |
| #4310 | Audit unused langchain/langgraph capabilities | — | **UNCOVERED** — cluster: tool capabilities & registry |
| #4329 | Conversion workflows: export to HTML, SVG, Markdown | — | **UNCOVERED** — cluster: tool capabilities & registry |
| #4368 | Native Apple image ops via the bridge (replace OpenCV/model paths) | — | **UNCOVERED** — cluster: tool capabilities & registry |
| #4399 | EPIC: multi-level cataloguing — describe box/archive/folder/item | — | **UNCOVERED** — cluster: tool capabilities & registry |
| #1665 | Catalogue pauses after transcribe on imported pages, skips KG writer | — | **UNCOVERED** — cluster: Catalogue pipeline / KG-writer staging |
| #1668 | Workflow checkpoint reports artifacts/KG but fresh library persists zero rows | — | **UNCOVERED** — cluster: Catalogue pipeline / KG-writer staging |
| #1669 | Separate Catalogue workflow into artifact→entity extraction→merge→SVO/KG stages | — | **UNCOVERED** — cluster: Catalogue pipeline / KG-writer staging |
| #1676 | Split SVO/KVO claim generation into a persisted post-entity workflow stage | — | **UNCOVERED** — cluster: Catalogue pipeline / KG-writer staging |
| #3387 | Catalogue menu item does nothing and prior steps do not update document content | — | **UNCOVERED** — cluster: Catalogue pipeline / KG-writer staging |
| #115 | [QA] Workflow Editor Surface Audit | — | **UNCOVERED** — cluster: workflow data-model & verification |
| #3949 | Routed workflows fail validation after a DB round-trip | — | **UNCOVERED** — cluster: workflow data-model & verification |
| #4277 | Design: workflow recipes are user-level, runs are library-pinned | — | **UNCOVERED** — cluster: workflow data-model & verification |
| #4369 | Workflow verification program: every preset proven on both axes | — | **UNCOVERED** — cluster: workflow data-model & verification |
| #1660 | Workflow node editor: make each node clear about what it consumes + produces | — | **UNCOVERED**, below-threshold pair with #2524 — node-editor structural clarity (2 issues, not clustered) |
| #2524 | Workflow node editor: clickable/editable edges, editable fan-out, graph = actual execution | — | **UNCOVERED**, below-threshold pair with #1660 |
| #257 | Resolve remaining blockers on the coherent AI layer | — | **UNCOVERED** — too vague/broad to be workflows-specific; recommend the manager re-scope or re-home |
| #1594 | Real-data processing: Jesuit Mapping + a multi-volume diary — local CLI pipeline | — | **UNCOVERED** — a specific research project's data pipeline, not a general workflows behavior; recommend re-homing off this milestone |
| #2094 | EPIC: All models managed in Settings → Models | — | **UNCOVERED** — a Settings/Models surface epic, not workflows; recommend re-homing |
| #2591 | node-model: fold workspaces/tasks/issues/aliases/bookmarks/saved-searches into node types | — | **UNCOVERED** — the cross-cutting node-model EPIC (modes-to-panes/node-model territory); recommend re-homing, not a workflows sub-spec |
| #4330 | Rendition model and two-axis navigation in Preview | — | **UNCOVERED** — reads as `panes-workspaces`/Preview rendition work; recommend re-homing |
| #4339 | Library: Finder-style grouping (group-by in the sort menu) | — | **UNCOVERED** — a Library browsing feature; recommend re-homing |

**Coverage: 22 of 59 cited (#4402 added 2026-09-19, moved here from the `activity` legacy
milestone fold; #4893 filed and cited 2026-09-19; #755 redirected in 2026-09-19 from the
`kg-enrichment` legacy milestone fold, uncited/UNCOVERED same as its cluster sibling #754), 3
RESHAPED and awaiting CD triage (Comparison — the result side retired by the CD ruling), 34
UNCOVERED** (37 total orphan issues by `check`'s
rule-f count, since the 3
reshaped issues are now also uncited and correctly show up as orphans too —
22+3+34=59, 34+3=37 rule-f lines). Clustered by theme (creative-director instruction: propose a sub-spec only for a
cluster with ≥4 issues; PROPOSAL ONLY, not written, no milestone created):

- **Transcription/translation presets** (#3907, #3909, #4306, #4633 — 4 issues): quality and
  reliability of the shipped preset workflows themselves (cross-check defaults, verify/
  consistency passes, fan-out key propagation, context-menu translate). **Proposed sub-spec:
  `workflows-transcription-presets`** — intent: "each shipped preset workflow (Transcribe,
  Translate, Extract, Catalogue) behaves correctly and consistently under its own declared
  contract, including parallel/fan-out execution." Issue list: #3907, #3909, #4306, #4633.
- **Bounding-box capture** (#970, #1659, #1834, #2104, #4309 — 5 issues, at least two of
  which read as duplicates of each other): per-region/line-level bounding boxes captured
  during transcription and tied to KG claims. **Proposed sub-spec:
  `workflows-bounding-box-capture`** — intent: "every vision workflow persists the bounding
  box it read a value from, at the granularity (region/line/word) the tool actually reports,
  and KG claims carry that anchor." First step before writing it: triage #970/#1834/#2104
  for exact duplication. Issue list: #970, #1659, #1834, #2104, #4309.
- **Tool capabilities & registry** (#754, #755, #1648, #1836, #4310, #4329, #4368, #4399 — 8
  issues): what tools exist and where their capabilities come from (native Apple ops
  replacing OpenCV, conversion formats, cataloguing, a sentiment-classifier tool, a
  plagiarism/near-duplicate-detection tool, exporting a
  workflow as a portable LangGraph project, an fm-bridge upgrade, an audit of unused
  langchain/langgraph capacity). **Proposed sub-spec: `workflows-tool-capabilities`** —
  intent: "the tool catalogue's capabilities are declared, audited, and exploited (no unused
  engine capacity, no missing conversions), independent of the canvas/run/bar UI this spec
  already covers." Issue list: #754, #755, #1648, #1836, #4310, #4329, #4368, #4399.
- **Catalogue pipeline / KG-writer staging** (#1665, #1668, #1669, #1676, #3387 — 5 issues):
  the Catalogue workflow's multi-stage pipeline (artifact → entity extraction → merge →
  SVO/KG) drops rows, pauses, and doesn't persist a checkpoint's claimed writes. **Proposed
  sub-spec: `workflows-catalogue-pipeline`** — intent: "Catalogue's stages are separated,
  each stage's output is verified persisted before the next runs, and a stall/failure is
  visible rather than silent." Issue list: #1665, #1668, #1669, #1676, #3387.
- **Workflow data model & verification** (#115, #3949, #4277, #4369 — 4 issues): a
  recipe/run ownership design doc, a DB round-trip validation bug, a QA surface audit, and a
  cross-preset verification program — all about whether the workflow OBJECT MODEL has a
  declared, verified contract. **Proposed sub-spec: `workflows-data-model-verification`** —
  intent: "a workflow's recipe/run/scope contract is declared once and verified end-to-end
  (DB round-trip, QA audit, cross-preset check), not assumed." Issue list: #115, #3949,
  #4277, #4369.
- **Below threshold, not proposed** (#1660, #2524 — 2 issues): workflow node-editor
  structural clarity (what a node consumes/produces, editable edges/fan-out). Recommend
  folding into whichever of the clusters above ends up owning canvas/node-editor scope, once
  one exists.
- **Recommend re-homing off this milestone entirely** (#257, #1594, #2094, #2591, #4330,
  #4339 — 6 issues): too vague to be workflows-specific (#257), a specific research project's
  data pipeline rather than a general behavior (#1594), a Settings/Models epic (#2094), the
  cross-cutting node-model EPIC that belongs to modes-to-panes/node-model territory (#2591),
  Preview rendition work that reads as `panes-workspaces`' surface (#4330), and a Library
  browsing feature (#4339). None of these six are workflows-canvas/run/bar/defaults/folders
  behaviors as this spec defines them.

## Future (ideas, not scheduled)
- (#754) Sentiment-classifier analysis tool; nice-to-have tool, spec clusters it under tool capabilities
- (#755) Near-duplicate/plagiarism detection tool across library; nice-to-have analysis tool
- (#1339) loove integration into comparison; spec rules loove stays a separate window/diagnostic matrix, comparison result reshaped to panes + diff lens
- (#1836) Foundation Models 2026 image input/skills in fm-bridge; vendor-upgrade exploration, not scheduled
- (#2526) Compare as sidebar destination; spec reshaped comparison to panes + diff lens (CD ruling 2026-09-18), awaiting CD triage
- (#4310) Audit of unused langchain/langgraph capacity; engineering exploration, not a behaviour
- (#4328) Comparison node: spec behaviour `workflows.run.comparison-node` RESHAPED (panes + diff lens) awaiting CD triage; node exists at model_comparison.py
- (#4329) Export to HTML/SVG/Markdown workflows; vision-level tool addition overlapping specs/export

## Triaged from the backlog (2026-10-04)
- `workflows.canvas.node-shows-reads-and-writes` — **[GAP]** (#1660) each node in the editor states what it consumes and what it produces and persists (artifact, KG rows, none)
- `workflows.canvas.edges-selectable-and-deletable` — **[GAP]** (#2524) an edge can be clicked, inspected, deleted and rewired, and the graph shows per-page vs all-together execution (fan-out part already `workflows.canvas.fan-out-editable`)
- `workflows.bar.catalogue-menu-item-runs` — **[GAP]** (#3387) choosing Workflow > Catalogue runs Catalogue after the earlier steps, and the earlier steps' results are visible on the document first
- `workflows.defaults.translate-crosschecks-by-default` — **[PARTIAL]** (#3907) Translate and Translate (DeepL) include the double-check pass; Translate / DeepL / Double-Check are consolidated to one preset. Done (manager ruling 2026-11-02): one Translate preset runs transcribe, translate, then the double-check; "Translate + Double-Check" and "Translate (DeepL)" are retired and their ids, names and file keys resolve to Translate. Left: DeepL is no longer a shipped choice (the `translate` tool still takes it), which the owner may want back as a provider choice on the Translate node.
- `workflows.defaults.extraction-has-consistency-pass` — **[PARTIAL]** (#3909) Catalogue/Extract workflows run a verify pass (repeated-name spelling, sum checks) and report disagreements. Extract Table and Accounts → Spreadsheet now end in the no-model Consistency Check; the Catalogue stages do not yet.
- `workflows.defaults.routed-workflow-survives-round-trip` — **[OK]** (#3949) a workflow with route_map edges saved and read back keeps route_map/route_key, and the store lists it with no validation error. Pinned: `fichero-server/tests/unit/workflows/test_routed_workflow_round_trip_3949.py` (3 passed 2026-10-17, through the real store and the shipped `transcribe_auto_detect`). The launch-time log was from rows written before `route_map` was persisted; whether any such stale row survives on a real library is not checked here.
- `workflows.defaults.recipes-user-level-runs-library-pinned` — **[GAP]** (#4277) workflow definitions are user-level and offered in every open library; a run is pinned to the target library's engine; raw files are imported then run **Not built in Step 3.4:** this is a design change (where a user's own definitions live, and how a run pins to a library's engine), so it waits on a design; the step built the other two behaviours.
- `workflows.defaults.every-preset-proven-on-both-axes` — **[PARTIAL]** (Step 3.1: the STRUCTURE axis is proven for all 61 shipped presets, no model call: a sound graph, legal connections, only executable tools, a valid scope; `fichero-server/tests/unit/workflows/test_presets_proven_to_spec.py`, 185 pass 2026-11-02. The MODEL axis needs real calls and real output, so it is not claimed: 47 presets stay labelled "(Untested)".) (#4369) every shipped preset has a test of the model call and of the graph structure, and redundant presets are pruned
- `workflows.preset-validated` — **[PARTIAL]** (Step 3.1: the label rule is pinned: the served `untested` is exactly `not config.tested`, for every preset; 14 of 61 are validated) (#4501) each shipped preset is validated and only then loses its (Untested) label; the 14 deterministic presets are done (f236db745), the rest are not.
- `workflows.requires-vision-unknown` — **[PARTIAL]** (#4506) when a sub-workflow cannot be resolved the engine says "could not determine" rather than False: `workflow_requires_vision_or_unknown` returns None (pinned: `fichero-server/tests/unit/workflows/test_requires_vision_unknown_4506.py`), and the served `requires_vision` is now true, false or null (`tests/unit/workflows/test_served_contract_to_spec.py`; OpenAPI and the Swift contract regenerated, Step 1.6). The app treats unknown as "may need a vision model" and shows the model picker (manager ruling 2026-11-02): `WorkflowResponse.visionIsUnknown`, `WorkflowSidebarItem.visionIsUnknown` (carried by every `WorkflowStore` path) and a "May need vision" badge in the step popover (`SidebarSearchTypesTests`, `RunWorkflowSubmenuOverrideTests`; Swift written, not run here). The rule differs by path on purpose. On the service path (the live list) a missing or null `requires_vision` means unknown, because the generated client drops a null when it encodes, so the two cannot be told apart there; an app and its engine always share a contract identity, so an older engine that never sent the key does not reach that path (`SidebarSearchTypesTests.testTheServiceReadsAMissingOrNullVisionRequirementAsUnknown`). The decoders keep a missing key as false (fail open, no badge) only so a persisted sidebar cache written before the field existed still opens (`testWorkflowSidebarItemReadsAnUnknownVisionRequirement`).
- `workflows.source-node-memory-measured` — **[PARTIAL]** (#4390, manager ruling 2026-11-02) the source node's peak RSS on a 500-page folder is measured (+44.7 MB, 20.5 MB of page text in state) and written in a short design note; the script is `fichero-server/scripts/measure_source_node_memory.py`.
- `workflows.source-node-hydrates-lazily` — **[PARTIAL]** (#4390) the workflow source node emits ids and a tool's call hydrates the documents it reads, so state no longer holds every selected document's page_content; hydration is per node call, not yet per batch inside a tool. Built: (2026-11-04, the 06:00 verify-all reds) a library path with no library leaves the references as they are (tests `fichero-server/tests/unit/workflows/test_document_refs_hydration.py::test_references_stay_when_the_library_path_has_no_library`, `fichero-server/tests/unit/workflows/test_no_token_execution_paths.py`), and a segment's work unit (it carries `segment_target`) is never slimmed, so a line, word or sign read still lands on its segment (tests `fichero-server/tests/unit/workflows/test_document_refs_hydration.py::test_a_segments_work_unit_is_kept_whole_and_a_page_is_slimmed`, `fichero-server/tests/unit/workflows/test_run_on_any_level_5604.py`).
- `workflows.run.scope-is-never-a-workflow` **[BROKEN]** (#4961): pressing Run while a workflow row is selected never sends the workflow or its folder as the run's scope; the run uses the documents the person was looking at, or refuses in the bar before starting, saying there is nothing to run on.
- `workflows.bar.no-model-override-without-a-model-step` **[BROKEN]** (#4963): the workflow bar sends no model choice to a workflow that has no language or vision step (Detect Segments with Kraken), and its model control shows, disabled with the reason, that it does not apply there.
- `workflows.run.apple-vision-takes-the-cascade-language` **[BROKEN]** (#5018): an Apple Vision step with no language asked for takes the page's language from the cascade, or records it as unknown, instead of failing on 'auto'; a model the provider serves only in batch is never offered for a live run, and a run never fails at its end because a step returned more than the state cap. (Item 1 is #5019, item 3 #5021.)
- `workflows.run.missing-source-says-which-and-why` **[PARTIAL]** (#5019; engine half pinned: `fichero-server/tests/unit/execution/test_missing_source_names_the_page_5019.py`; the app's launch-time access retry is still owed): when a page's image cannot be found, the run names the page and the folder the engine cannot reach, and the app retries its folder access grant until the engine answers at launch, so a slow start never leaves a library without its files. (The iCloud misdiagnosis and the empty-path refusal landed in 3b03cd31a, b520257c0.)
- `workflows.run.runner-adds-little-per-page` **[GAP]** (#5264): a run's time is mostly the model's own: the runner adds only a few milliseconds per page around each call, and nothing blocks the engine's event loop while a run goes. (Hosted pages run twelve at a time, 7b5a4dc1e, and embedding left the save, 2e63da0db; ~60-80 ms per page of runner time remains.)

## Triaged from the August handoffs and the flight handoff (2026-10-17)
- `workflows.defaults-resolve-from-the-app-not-the-library` — **[PARTIAL]** (#4450) a default workflow is part of the app and exists in every library on every host; seeding it per library lets it drift. A workflow the person built stays per library. Resolution pinned by `fichero-server/tests/unit/workflows/test_defaults_resolution_to_spec.py` (Step 3.4: a default resolves in a library that holds no copy; a person's own global workflow never reaches another library). Left: the seeder still copies each preset into every library, which is the drift.
- `workflows.nodes-have-one-icon-in-sidebar-and-library` — **[PARTIAL]** (#4516) a workflow node shows the same SF Symbol in the sidebar and the library views, distinct from a document and a folder. Test: a new WorkflowNodeIconTests.swift in `fichero/Tests/Unit/` (to write).
- `workflows.default-folders-visibly-protected` — **[PARTIAL]** (#4514, `WorkflowSavePolicy.swift`) default workflow folders look protected in library views as in the bar. Test: a new WorkflowSavePolicyTests.swift in `fichero/Tests/Unit/` (to write).
- `workflows.translate-from-artifact-menu-runs` — **[PARTIAL]** (#4306) Translate from an artifact's context menu starts the run instead of failing with an error. Engine half pinned by `fichero-server/tests/unit/workflows/test_translate_and_extraction_checks_to_spec.py` (the action runs against the project db it is handed; an unknown document is a 404); the app half is `DocumentScopeGuardTests`.
- `workflows.stop-cancels-at-every-boundary` — **[OK]** (Step 1.4: a node's start is checked too, so a serial node with no per-item loop stops or pauses before its one call; `_make_node_function` in `workflows/builder.py`; pinned by `fichero-server/tests/unit/workflows/test_stop_at_every_boundary_to_spec.py`. A single call already running is not interrupted: that is a provider call's own length.) Was **[PARTIAL]** (#4402) see `workflows.run.controls-are-fire-and-forget` above for what is built; a serial node with no per-item loop is still unproved. Test: a new test_cancellation_boundaries.py in `fichero-server/tests/unit/workflows/` (to write).
- `workflows.canvas.cost-chip-counts-vision-and-unpriced` — **[PARTIAL]** (#5742) the cost chip adds image (vision) tokens to text tokens and shows "unknown" for a model with no price entry (gemini-3-flash-preview), never a low or zero figure. Test: a new test_workflow_cost_estimate_vision.py in `fichero-server/tests/unit/core/` (to write).

## Found by the code audit of the node editor (2026-11-27)

Behaviours the editor has, or should have, that no line above states. Seven were fixed by the audit and one it found is still broken; the rest were already built.

- `workflows.canvas.edit-keeps-mappings-with-edges` — **[OK]** (#2524) removing an edge on the canvas (its context menu, the Delete key, or dragging it off its input port) or removing a node also removes the input mappings that read the removed source, and a mapping that reads another source stays. The engine wires a node from its input mappings when it has any and from its edges only when it has none, so a mapping left behind would still feed the node at run. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowGraphEditsTests.swift.
- `workflows.canvas.one-edge-per-port-pair` — **[OK]** (#2524) connecting an output port to an input port that already holds that edge adds nothing; a drawn connection and the connection made when a node is added after the selected one both write the edge with its input mapping. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowGraphEditsTests.swift.
- `workflows.canvas.node-popover-follows-its-node` — **[OK]** (#115) the node popover reads and writes its node by id: after the node is deleted from the popover it writes nothing, and it never reads or writes the node that took the deleted one's place in the list. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowGraphEditsTests.swift.
- `workflows.canvas.duplicate-node-ids-do-not-crash` — **[OK]** (#115) a workflow whose nodes share an id (the engine does not refuse one) opens on the canvas; its steps are numbered in visual order, as a cyclic graph's are. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowGraphLayoutTests.swift.
- `workflows.inspector.run-rows-are-runs` — **[OK]** (#115) the inspector's Run tab shows one row for each run of the workflow, told apart by the run's thread. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowInspectorListsTests.swift.
- `workflows.inspector.chain-in-execution-order` — **[OK]** (#115) the inspector's Chain tab numbers the steps in execution order, the same numbers as the canvas badges and the editor's list. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowInspectorListsTests.swift.
- `workflows.list.icon-double-click-opens` — **[BROKEN]** (#115) in the workflow list's icon view a click selects a workflow and a double click opens it in the editor. Today the double click does nothing: the single-tap gesture is attached before the double-tap one (`WorkflowListView+Views.swift`, `iconGridView`) and takes every click. The list view opens on a single click. Test: a UI test, to write with the fix.
- `workflows.list.table-sorts-by-its-headers` — **[OK]** (#115) in the workflow list's table view, clicking the Name, Nodes or Connections header sorts the rows by that column. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowListViewControlsTests.swift.
- `workflows.canvas.steps-numbered-in-execution-order` — **[OK]** (#4322) each node on the canvas carries its step number in execution order (a topological sort, ties broken left to right then top to bottom); a cyclic graph is numbered in visual order. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowGraphLayoutTests.swift.
- `workflows.canvas.tidy-layout` — **[OK]** (#4323) Tidy Layout lays the graph out left to right by execution order, one column per depth, and can be undone. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowGraphLayoutTests.swift.
- `workflows.canvas.added-node-lands-after-its-anchor` — **[OK]** (#4323) a node added from the palette is placed after the selected node, or after the last step when nothing is selected, and never on top of another node. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowGraphLayoutTests.swift.
- `workflows.canvas.drop-lands-under-the-cursor` — **[OK]** (#4323) a tool dropped on a zoomed or panned canvas lands under the cursor. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowCanvasMathTests.swift.
- `workflows.canvas.parallel-edges-stay-apart` — **[OK]** (#4322) two edges between the same two points are drawn as separate curves. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowCanvasMathTests.swift.
- `workflows.canvas.edge-fan-badges-from-registry` — **[OK]** (#4322) an edge shows a fan-out or merge badge derived from the served tool registry (the source port's data type and each tool's batch support), and no badge when the cardinality is unknown. Test: fichero/Tests/Unit/general/Views/Workflow/EdgeFanRoleTests.swift.
- `workflows.canvas.grows-to-fit-its-nodes` — **[OK]** (#3191) the canvas is as large as its nodes need plus a margin, never smaller than its minimum. Test: fichero/Tests/Unit/general/Models/WorkflowCanvasSizeTests.swift.
- `workflows.inspector.palette-gated-categories` — **[OK]** (#1220) the palette shows every built-in category; the MCP and agent categories appear only with their feature flags, and the palette says how many tools a flag hides. Test: fichero/Tests/Unit/general/Views/Workflow/WorkflowInspectorPaletteGateTests.swift.
- `workflows.canvas.edits-are-undoable` — **[GAP]** (#115) adding, moving, duplicating and deleting a node, and adding and deleting a connection, each register one undo step named for the edit. Built (`WorkflowUndoProxy`, `registerUndo` in `WorkflowCanvasView`); no test drives an edit and its undo.
- `workflows.canvas.diagram-preview` — **[GAP]** (#115) Preview Diagram shows the workflow's LangGraph diagram and its generated Python beside it, says why when neither could be loaded, and offers Retry. Built (`WorkflowDiagramPreview`, `WorkflowMermaidView`); no test. Today a diagram that fails to load beside code that loads shows "No diagram" with no reason.
