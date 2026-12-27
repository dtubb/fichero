# One Path — one canonical path per job, and the old path goes when the new one lands — Design Spec (#7174)

> Milestone: one-path
> Manual: docs/contributor_manual/review-checklist.md — a contributor rule set, read by whoever reviews a batch. No
> user-manual section: a removal in this spec changes nothing a person sees.

> **Status: DRAFT, awaiting the owner's approval (owner request 2026-11-30: a whole-codebase review for code that should
> not exist, written as a spec so the builder can take it over).** Evidence for every line is in
> `reviews/2026-11-30-duplicate-and-dead-code.md` (read at `5e0333fe8e`; file and line, callers, and the history of when
> the second path came in). This spec holds what is owed: one line per finding, the questions, and the removal order.
> Tags: **[GAP]** the old path is still in the tree · **[OK]** it is gone and a test holds it gone.
>
> Scope with other specs: the guards that COUNT dead and duplicate code are `harness/code-organization.md`, section G
> (`code-org.dead.*`, `code-org.dup.*`, `code-org.review.monthly-numbers`). This spec owns the REMOVALS those counts
> fall by, and the rule for new work. Three findings are already a behaviour of another spec and stay there (table
> "Owned by another spec"); they get no second line here. The shape the API is left in once the route modules of
> section D are gone (the areas, the names, the door for a write, the classes of an operation the app does not call) is
> `architecture/server-api.md`; this spec keeps the removals.

## Intent

In the past the project built two systems for one job, kept old code after the new code landed, and wrote the same
thing several times. At `5e0333fe8e` that is about 45,000 source lines, 6% of app and engine source: about 10,800 with
no caller, about 10,800 that only a test reaches, and about 23,000 behind a choice between two paths. A contributor who
changes a job must find one place that does it. Two trees are in scope: the SwiftUI app (`fichero/`) and the Python
engine with its CLI and MCP packages (`fichero-server/`, `fichero-cli/`, `fichero-mcp/`).

## The rule

1. **One canonical path per job.** A store, client, cache, renderer, settings path, job runner, model registry or
   picker exists once. The spec of the surface names it.
2. **A replacement lands with the removal of the old path.** The step that makes the new path the one in use deletes
   the old one and moves every caller, in that step. Where the removal is too large for the step, the step files the
   removal as an issue under this milestone and adds its line here, tagged [GAP]. Nothing is "kept for now" without
   that line.
3. **The engine owns the logic** (`CONSTITUTION.md`, hard constraint 2). A table, a rule or a parser of engine words
   that exists in Swift and in Python is the Swift copy's removal: the app reads the served value.
4. **Code only a test reaches is dead** (`code-org.dead.test-only-code`): it goes with its test, unless it is a test
   seam kept on purpose, which carries a one-line waiver (`code-org.dead.waiver`).
5. **A removal batch changes no behaviour.** A fix found on the way is its own issue, never part of a batch
   ("Found on the way" below).

## Prior art (reuse, do not invent)

- **Dead code by tool, sampled before it is believed** (`harness/code-organization.md`, "Prior art"): `vulture` for
  Python, `periphery` for Swift once it runs nightly, jcodemunch for the import graph, the repository's own
  `scripts/check_dead_files.py` and `scripts/check_endpoint_coverage_matrix.py`. Every tool's list is sampled by hand
  and the share that was real is written beside it (the table under "Baseline").
- **Branch by abstraction, then delete the branch** (Fowler; the strangler pattern): the second path is allowed while a
  replacement is built, and the work is not finished until the first path is gone. Rule 2 is that last step made
  a condition of landing.
- **Ratchets** (`check_swiftlint_warning_ratchet.py`, #4446): a committed count that never rises. The counts of this
  spec's baseline are ratcheted by the guards of `code-org` section G; nothing here adds a second counter.

## Baseline (2026-11-30 at `5e0333fe8e`)

The monthly audit adds a column to each table; a count that rose names the batch that raised it.

| Measure | Count | Source lines |
|---|---:|---:|
| Dead Swift files, no reference in app or tests | 32 | 4,878 |
| Dead Swift files, reached only by tests | 26 | 3,509 |
| Dead Swift declarations outside those files, no reference | 301 | 3,177 |
| Swift declarations named only in tests | 280 | 3,307 |
| Dead engine modules (no caller, or only their own test) | 7 | 2,556 |
| Engine modules built and never wired in | 7 | 824 |
| Dead Python symbols, no reference | 97 | 936 |
| Python symbols named only in tests | 191 | 3,991 |
| Unreachable Python code | 3 sites | about 95 |
| Operations with no hand-written caller (generated CLI command and MCP tool only) | 260 of 1,021 | 5,136 handler lines |
| Route modules in which no route has a hand-written caller | 13 | 4,234 |
| Parallel systems (two or more implementations of one job) | 30 | about 23,000 |
| Duplicate function clusters, exact body, Swift | 65 (137 members) | 911 |
| Duplicate function clusters, exact body, Python | 23 (58 functions) | 378 |
| Helper families written several times, Python | 26 | about 1,450 removable |
| Feature flag accessors with no reader, app | 15 (6 more read only by tests) | about 150 |
| Compatibility shims, both trees | 11 (7 engine modules, 4 app types) | about 460 |
| **Removable, no caller anywhere** | | **about 10,800** (+1,907 test) |
| **Removable, only tests reach it** | | **about 10,800** (+ about 2,000 test) |
| **Removable, two paths for one job** | | **about 23,000** |

How far each tool can be trusted, on the sample that was read by hand:

| Tool | Hits | Sample read | Real | False-positive rate | Commonest false positive |
|---|---:|---:|---:|---:|---|
| `vulture` at confidence 80, engine source | 19 | 19 | 8 (3 of 3 unreachable code, 5 of 16 unused variables) | 58% | a parameter a base class or callback signature requires |
| `vulture` at confidence 60, "unused function" | 1,362 | 25 | 0 | 100% | registered by decorator (`@router.*`, `@action`, `@command`); never use this list |
| Python reference count (AST names and strings, all trees) | 288 symbols, 24 modules | 20 | 20 | 0% (4% before one fix) | `from m import f as g` hid the call |
| jcodemunch `find_dead_code`, engine files | 21 | 21 | 14 | 33% | loaded by string or path; guard data |
| jcodemunch `find_dead_code`, Swift | 1,920 | 0 | — | unusable | Swift has no per-file imports, so every file reads as unimported |
| jcodemunch `get_dead_code_v2`, engine at 0.67 | 3 files | 3 | 2 | 33% | new unwired work, not old code |
| jcodemunch `find_similar_symbols`, engine | 23 clusters | 23 | 7 | 70% | route handlers of one shape |
| jcodemunch `find_similar_symbols`, app | 0 | 0 | — | unusable | needs embeddings the index does not have |
| jcodemunch `get_endpoint_impact` | not used | — | — | — | routes are prefix-composed; the contract was crossed with callers by script |
| Swift reference count (tokeniser, declaration extents) | 616 | 45 | 43 | 4% | a system protocol witness with no textual caller |
| Exact-body function hash, Swift | 65 clusters | 30 | 30 | 0% | — |
| Shape hash, Swift (identifiers blanked) | 150 clusters | 30 | 8 | 73% | enum-to-string tables and initialisers |
| Exact-body function hash, Python | 23 clusters | 12 | 11 | 8% | — |
| Shape hash, Python | 43 clusters | 20 | 11 | 45% | one-statement action routes |
| Contract crossed with callers | 306 operations | 24 | agrees with the guard on 301 | 2% | a route that wraps an action the app invokes by name |

`periphery` and `vulture` are not installed on the worker, and no build ran, so the Swift numbers are a floor from
reference counting, not a compiler's answer. A row marked "script" in the review is read by its batch before it goes.

## What the person sees

Nothing new, and nothing less. No step of this spec adds, removes or renames a menu, window, pane, toolbar item or
shortcut that a person can open today: every view that goes is one no control builds. The one exception is named on
its line and waits for its question: retiring schedules and file triggers (question 4) would take the Automation menu. On each surface a removal
touches (the Inspector's knowledge sections, the Activity pane, the canvas modes, Set Up, the model pickers) the
content, the empty state, the loading state and the error state read as they did before the step. The Stage 4 steps
that take operations out of the contract change what a script or an agent can call, and say so in their line.
Acceptance for every step: the tests named on its line pass on the commit before and on the commit after with no
edit to an assertion about what is shown, and a step that cannot meet that is a behaviour change and leaves this spec
for an issue of its own.

## Behaviours

Every line names the path that stays, what goes, the callers to move and its test. The test of a removal has two
halves: **gone** (the removed name is referenced nowhere: `git grep -w` over the four packages and `fichero/` finds
nothing outside this spec and the review) and **unchanged** (the named tests pass before and after, and the contract
is byte-identical under `scripts/check_openapi_route_set_current.py` unless the line says the contract changes). Engine
paths are under `fichero-server/src/fichero_server/`, app paths under `fichero/fichero/`.

### A. No caller anywhere (no decision needed)

- `one-path.engine.one-log-setup` [GAP] (#7174) — The engine's log set-up is `basicConfig` in `__main__.py` with
  `core/engine_log.py`. Goes: `core/logging.py` (510 lines: `FicheroLogger`, `JSONFormatter`, `configure_logging`).
  Callers to move: none in source or tests. Test: gone; unchanged is the engine start, `tests/perf/test_engine_cold_start_perf.py`.
- `one-path.dead.engine-unreached-modules` [GAP] (#7174) — Goes: `verification_targets.py` (128 lines, written for a shell gate
  no script names) with its own test file, the empty package `fichero_cli/commands/__init__.py`, and three sites after a
  `return`: `api/routes/ingest/image_editing.py:486` (about 89 lines), `llm/__init__.py:4331`,
  `llm/orchestration_policy.py:334`. Callers: none. The engine file list is regenerated with
  `scripts/regen_engine_embed_filelist.py`.
  Test: gone; unchanged: `tests/unit/api/test_routes_image_editing.py`.
- `one-path.dead.engine-workflow-state` [GAP] (#7174) — Goes: `workflows/state.py` (497 lines, no importer), the scheduler and
  file-watcher start-up code nobody calls (`workflows/scheduler.py:760-788`, `workflows/file_watcher.py:815-844`:
  `init_scheduler`, `shutdown_scheduler`, `init_file_watcher`, `shutdown_file_watcher`), and the five
  `Database._migrate_*` delegates (`db/__init__.py:8880-8903`). Callers: none. The schedules family itself is
  `one-path.engine.one-scheduler-and-watcher`.
  Test: gone; unchanged: `tests/unit/api/test_routes_schedules.py` and the folders `tests/unit/workflows/`, `tests/unit/db/`.
- `one-path.engine.one-workflow-runner` [GAP] (#7174) — A workflow runs through `execution/runner.py`. Goes:
  `workflows/executor.py` (806 lines: `WorkflowExecutor`, `ResourcePool`, `SSEEventAdapter`; the old executor of
  2025-12-25, which `ui/activity-pane.md` "Migration order" step 6 deletes). Callers to move: none in source; its test
  file `test_workflow_executor` (1,181 lines) goes with it, and one case each in `test_chaining` and
  `test_workflow_code_bugs`, in the same commit.
  Test: gone; unchanged: `tests/unit/api/test_routes_chains.py` and the folder `tests/unit/jobs/`.
- `one-path.engine.one-graph-layer` [GAP] (#7174) — The graph layer over the knowledge graph is `knowledge/graph.py`, which
  serves the 12 `/api/kg/graph/*` routes. Goes: `knowledge/graph_reasoning.py` (455 lines) with its test file
  `test_graph_reasoning` (460). Callers to move: none in source.
  Test: gone; unchanged: the graph route tests under `tests/unit/kg/`.
- `one-path.engine.one-match-scorer` [GAP] (#7174) — Entity matches are scored in `knowledge/dedupe.py`. Goes:
  `<knowledge/probabilistic_scorer.py>` (160 lines; `kg/kg-confidence-and-provenance.md` says it "is called by nothing")
  with its test file `test_probabilistic_scorer` (202) and one import in `test_kg_untested_symbols`. Callers: none in source.
  Built: deleted by #6766.
  Test: gone; unchanged: the dedupe tests under `tests/unit/kg/`.
- `one-path.dead.engine-symbols-workflows-knowledge` [GAP] (#7174) — Goes: the 45 symbols with no reference in `workflows/`,
  `workflows/tools/`, `knowledge/`, `formats/` and `fichero_cli/` (529 lines; the review's appendix A), 19 of them
  wrapper methods of `fichero_cli/client.py` that no command calls. Each is searched by name before it goes. Callers: none.
  Test: gone; unchanged: each package's unit tests and `fichero-cli/tests/`.
- `one-path.dead.engine-symbols-api-llm-db` [GAP] (#7174) — Goes: the 52 symbols with no reference in `api/`, `llm/`,
  `models/`, `db/` and the rest (407 lines; appendix A), and five unused parameters (`api/main.py:468`,
  `execution/jobs.py:2814`, `importers/derivatives.py:1273`, `transfer/copy.py:79`,
  `workflows/tools/text_reflow.py:84`). Callers: none; a call site that passes a dropped parameter is edited with it.
  Test: gone; unchanged: `tests/unit/api/`, `tests/unit/llm/`, `tests/unit/models/`, `tests/unit/db/`.
- `one-path.dead.app-action-library-views` [GAP] (#7174) — Goes: `Views/Library/Actions/ActionPickerView.swift`,
  `ActionLibraryView.swift`, `ActionDetailView.swift`, `ActionRowView.swift` and
  `Services/ActionLibraryService+ActionCreation.swift` (864 lines; each view is built only by its own `#Preview`).
  Callers: none. Stays: `ActionLibraryService` and its other extensions, which the stores use.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Models/ActionStoreTests.swift`.
- `one-path.app.one-citations-pane` [GAP] (#7174) — A document's references show in `CitationsInspectorPane`. Goes: the four
  files `Views/Inspector/Source/Info/DocumentInspectorInfoTab+Bibliography.swift`, `+BibliographyRow`, `+Citations` and
  `+ReferenceEditSheet` (645 lines). Callers: none.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Inspector/KnowledgeGraphInspectorSectionTests.swift`.
- `one-path.dead.app-entity-service-wrappers` [GAP] (#7174) — Goes: `Services/EntityService+KnowledgeGraph.swift` and
  `Services/EntityService+Claims.swift` (579 lines of endpoint wrappers with no caller). Stays: the stores that call the
  generated client.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Models/ClaimStoreRoutingTests.swift`.
- `one-path.dead.app-loose-files` [GAP] (#7174) — Goes: `Services/PerformanceService.swift` with its one mount at
  `Views/Shell/ContentView/ContentView.swift:702` (nothing reads the instance), `Services/IntegrationsService+AppSpecific.swift`,
  `Views/Reader/Page/ReadingPaneView+Zoom.swift`, `Views/Shell/ContentView/ContentView+KnowledgeSurface.swift`,
  `Views/Workflow/Nodes/WorkflowNodeCard.swift` with the dead property that builds it, and
  `Views/Workflow/Canvas/WorkflowEdgeView+Edges.swift` (about 660 lines).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Reader/ReaderPageActivationTests.swift`.
- `one-path.app.entity-detail-extensions-audit` [GAP] (#7174) — An entity's detail shows in the Inspector's knowledge sections;
  `EntityDetailView` is built nowhere (`ClaimSummaryCardView.swift:27` calls it "unreachable — #4828"). Goes:
  `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Audit.swift`, `+Metadata` and `+FilterChips` (591 lines).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Library/ClaimSummaryCardTests.swift`.
- `one-path.app.entity-detail-extensions-claims` [GAP] (#7174) — Same survivor. Goes: `EntityDetailView+Claims.swift`,
  `+Notes`, `+Sections` and `EntityKindChartView.swift` in the same folder (630 lines).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Inspector/ClaimDisplayContractTests.swift`. *Note (#4832):* the test file also gained the readable entry's source-request cases; its claim-display cases are unchanged.
- `one-path.dead.app-declarations-services-a-to-d` [GAP] (#7174) — Goes: the declarations with no reference in `Services/`
  files named A to D (`ActivityService` to `DocumentService`; 602 lines; the review's appendix C). The script's word on
  an unread row is checked by `git grep -w` before it goes; a system protocol witness stays.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Services/ActivityServiceTests.swift`.
- `one-path.dead.app-declarations-services-e-to-m` [GAP] (#7174) — As above for `Services/` files named E to M
  (`EntityService+…` to `ModelComparisonService`; 544 lines).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Services/ImportServiceTests.swift`.
- `one-path.dead.app-declarations-services-n-to-z` [GAP] (#7174) — As above for `Services/` files named N to Z
  (`ProviderAPIService` to `WorkflowService`; 553 lines).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Transport/APIClientTests.swift`.
- `one-path.dead.app-declarations-models` [GAP] (#7174) — Goes: the declarations with no reference in `Models/` (72, 428
  lines), `App/` (4, 22) and the client package (4, 15).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Models/BatchStoreTests.swift`.
- `one-path.flags.accessors-nobody-reads` [GAP] (#7174) — A feature flag has a reader outside `FeatureManager*` and its tests
  (`code-org.dup.flag-has-a-reader-and-an-end` is the guard). Goes, cut from `features.yaml` and regenerated: the 15
  accessors of `Models/FeatureManager+Accessors.swift` nobody reads (about 150 lines). The seven
  `isWorkflowTools…Enabled` ones are checked against `isWorkflowToolExplicitlyEnabled`, which may read them by name,
  and stay if it does.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Models/FeatureTierFailClosedTests.swift`.
- `one-path.dead.app-declarations-views-activity-to-preview` [GAP] (#7174) — Goes: the declarations with no reference under
  `Views/Activity` to `Views/Preview` in name order (633 lines; the largest are `ChatViewToolbar` and
  `ImageMarqueeOverlay`).
  Test: gone; unchanged: the feature folders' tests under `fichero/Tests/Unit/general/Views/`.
- `one-path.dead.app-declarations-views-reader-to-workflow` [GAP] (#7174) — Goes: the same under `Views/Reader` to
  `Views/Workflow` (380 lines, 302 of them in `Views/Shell`).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Shell/AdaptiveShellPolicyTests.swift`.
- `one-path.dead.small-leftovers` [GAP] (#7174) — Goes: the empty test file `InspectorPathTests` (one blank line since
  2026-09-27), the empty skipped class `TestSSRFDNSRebinding`, and three stale file references in `project.pbxproj`
  (`InstallToolsWindow`, `FicheroUICapture`, `AppleScriptRunCommands`), removed with `scripts/remove-swift-file.rb`,
  never by hand.
  Test: gone; unchanged: `scripts/check_test_plans_runnable.py` still lists every test.

### B. Only tests reach it (the code and its test go together)

Each symbol is read first. A seam kept on purpose (a pure decision function written so a test can reach it, a cache
reset a test calls) stays with a one-line waiver; everything else goes with the cases that name it, in one commit.

- `one-path.app.entity-detail-view` [GAP] (#7174) — Survivor: the Inspector's knowledge sections. Goes:
  `EntityDetailView.swift`, `EntityDetailView+Biography.swift` and `EntitySourceGroupsView.swift` (810 lines), with
  `EntitySourceGroupsLinkTests` and the cases of three other test classes that name them.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Inspector/KnowledgeGraphInspectorSectionTests.swift` (its other cases).
- `one-path.app.claim-review-sheets` [GAP] (#7174) — Goes: `ContradictionTriageSheet.swift`, `ClaimReviewQueueSheet.swift`,
  `HeuristicReviewSheet.swift` and `Views/Inspector/Knowledge/EntityKindBlock.swift` (849 lines; no view builds them),
  with the cases that name them.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Models/KGFocusStateTests.swift`.
- `one-path.app.integrations-service` [GAP] (#7174) — Goes: `Services/IntegrationsService.swift`,
  `Services/IntegrationsServiceTypes.swift` and `Models/MCPServer.swift` (609 lines), with `IntegrationsServiceTypesTests`,
  `MCPServerTests` and one case of the host-reconfiguration tests.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Transport/ServiceHostReconfigurationTests.swift` (the other services).
- `one-path.tests-only.app-small-models` [GAP] (#7174) — Goes, each with the test file named for it: `SegmentEditCommand`,
  `SegmentSelection`, `Representation`, `DragDropModel` (ruling 3 of `harness/code-organization.md`), `ActivityOneBar`,
  `WorkflowSuggestionPolicy`, `ReaderMark`, `NavigationHistoryManager` (replaced by `NavigationHistoryModel` three days
  after it landed, #1261), `RunFailurePrompt`, `CompareInLineEdit`, `StatsResponse` (766 lines under `Models/`).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift`.
- `one-path.tests-only.app-small-views` [GAP] (#7174) — Goes, with their test files: `Views/Activity/RunControls.swift`,
  `PDFThumbnailView`, `PageImageGrid` (the same ruling 3) and `CatalogueArtifactPreviews` (285 lines).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Preview/PDFHandlingTests.swift` (its other cases).
- `one-path.tests-only.app-declarations-services-a-to-k` [GAP] (#7174) — Goes: the declarations only tests name in
  `Services/` files named A to K (567 lines; the review's appendix D), with the cases that name them.
  Test: gone; unchanged: the remaining cases of the service's own test class.
- `one-path.tests-only.app-declarations-services-l-to-z` [GAP] (#7174) — As above for `Services/` files named L to Z (415
  lines; `ModelComparisonTypes` and `ProviderServiceTypes` hold 266 of them).
  Test: gone; unchanged: the remaining cases of the service's own test class.
- `one-path.tests-only.app-declarations-models-a-to-p` [GAP] (#7174) — As above for `Models/` files named A to P (560 lines).
  Test: gone; unchanged: the remaining cases of each model's test class.
- `one-path.tests-only.app-declarations-models-q-to-z` [GAP] (#7174) — As above for `Models/` files named Q to Z (333 lines),
  `App/` (17) and the client package (28).
  Test: gone; unchanged: the remaining cases of each model's test class.
- `one-path.tests-only.app-declarations-views-about-to-preview` [GAP] (#7174) — As above under `Views/About` to
  `Views/Preview` (647 lines; `EntityDigestView`, 220 lines and 5 test files, is the largest and is read first).
  Test: gone; unchanged: the feature folders' remaining tests.
- `one-path.tests-only.app-declarations-views-reader-to-sidebar` [GAP] (#7174) — As above under `Views/Reader` to
  `Views/Sidebar` (740 lines; `PairingCardView` 178). `Views/Sharing/AgentConsent/` is left out: it waits on
  `one-path.leftovers.unwired-modules`.
  Test: gone; unchanged: the feature folders' remaining tests.
- `one-path.tests-only.engine-workflow-tools` [GAP] (#7174) — Goes: the 17 symbols only tests name in `workflows/tools/` (579
  lines; old helpers a newer path replaced, such as `_extract_claims_for_entity`), with the cases that name them.
  Test: gone; unchanged: the folder `tests/unit/workflows/`.
- `one-path.tests-only.engine-workflows` [GAP] (#7174) — The same for the 24 symbols in `workflows/` outside `tools/` (484
  lines; 7 in `workflows/workflow_store.py`).
  Test: gone; unchanged: the folder `tests/unit/workflows/`.
- `one-path.tests-only.engine-db` [GAP] (#7174) — The same for the 17 symbols in `db/` (535 lines), among them
  `MigrationRunner.migrate_legacy_notes_to_annotations` and `backfill_renditions_from_metadata` in
  `db/migrations/runner.py` (292 lines; whether a migration may be dropped is question 10, so those two wait for it).
  Test: gone; unchanged: the folder `tests/unit/db/`.
- `one-path.tests-only.engine-llm` [GAP] (#7174) — The same for the 19 symbols in `llm/` (402 lines: `chat_batch`,
  `vision_batch`, three cloud OCR parsers, and the thread install path of `llm/local_model_catalog.py:323-447`, whose
  docstring says every model downloads through `POST /api/local-models/download`, #5620). `clear_transformers_pipelines`
  is a seam and stays.
  Test: gone; unchanged: the folder `tests/unit/llm/`.
- `one-path.tests-only.engine-media-models` [GAP] (#7174) — The same for `media/` (12 symbols, 291 lines; 8 in
  `media/ocr_geometry.py`) and `models/` (19, 257).
  Test: gone; unchanged: the folders `tests/unit/media/`, `tests/unit/models/`.
- `one-path.tests-only.engine-knowledge-and-doors` [GAP] (#7174) — The same for `knowledge/`, `remote_read/`, `actions/`,
  `api/` and `loaders/` (30 symbols, 775 lines). `invalidate_graph_cache` is a seam and stays.
  Test: gone; unchanged: the folders `tests/unit/knowledge/`, `tests/unit/remote_read/`, `tests/unit/actions/`.
- `one-path.tests-only.engine-the-rest` [GAP] (#7174) — The same for the 52 symbols in the other packages and the package root
  (668 lines; `errors.py` 125, `core/` 79, `fichero_cli/` 78).
  Test: gone; unchanged: each package's unit tests.

### C. Two paths for one job, and a spec or rule names the one that stays

- `one-path.dup.engine-image-and-vision-helpers` [GAP] (#7174) — One helper each in `workflows/tools/`: `_normalise_format`,
  `_extension_for_format` and `_save_image` exist 9, 7 and 7 times in the image tools (`enhance_images.py:66` and
  eight siblings), and the vision tool body (read 12 inputs, call `process_vision` with the same 20 arguments) 11 times
  (`quality.py:123-163` and ten siblings). Stays: one copy beside `process_vision` in `workflows/tools/vision_base.py`
  and one in a shared image helper; every tool imports it. About 400 lines go.
  Test: gone is `code-org.dup.no-second-copy-of-a-function` falling by these clusters; unchanged: `tests/unit/workflows/`.
- `one-path.dup.engine-route-helpers` [GAP] (#7174) — One helper each in `api/routes/`: `_resolve_action_ctx` (9 route
  modules, 56 call sites; `citation/citations.py:40`), the four claim-queue routes of about 55 lines
  (`claim/curation.py:1166`, `:1223`, `:1280`, `:1333`) and the 17 undo inverses that differ only in the action name
  (`document/annotations.py:786` and others). About 385 lines go; the contract is unchanged.
  Test: gone as above; unchanged: `tests/unit/api/test_action_undo.py`.
- `one-path.dup.engine-small-helpers` [GAP] (#7174) — One copy each of: the AppleScript record and date parsers
  (`integrations/bookends.py:337`, `devonthink.py:316`, `tinderbox.py:510`), the embedding row (4 copies in
  `db/embeddings.py` and `db/__init__.py`), the save tail of `audio_base.py` and `video_base.py`,
  `_descendant_doc_ids` (5), `_new_id` (22 files; `models/__init__.py:159` stays), the run-step response models, and
  thirteen small names with 2 to 5 copies (`_sha256`, `_safe_isoformat`, `_dehyphenate`, `_now`, …). About 650 lines
  go, one family per commit.
  Test: gone as above; unchanged: each package's unit tests.
- `one-path.dup.app-sibling-views` [GAP] (#7174) — One view or helper where sibling views carry exact copies (about 700
  lines): the Inspector detail views (`emptyState` 4 times, `errorBox` 3, `runMutation` 2), the KG Map and Timeline
  views (87 lines), the Claims and Entities tables (60), Schedule and Trigger run history (75), three Summarize node
  configs (60), the `EntityService` call-and-switch boilerplate (90) and the `ResearchService` loaders (100).
  Test: gone as above; unchanged: `fichero/Tests/Unit/general/App/AutomationVerbsMenuTests.swift` and the folders' tests.
- `one-path.dup.app-engine-dates-and-helpers` [GAP] (#7174) — An engine timestamp is parsed by `LenientISO8601DateTranscoder`
  (`parseEngineDate` in `Services/APIClient.swift:11-31` until that file goes). Goes: the 13 hand-written "try
  fractional seconds, then plain" parsers, and the extra copies of `engineWords(_:)` (8), the loopback-host check (3),
  `normalized(_:)` (4), `clamp(_:)` (4) and `formatInterval` (3); about 220 lines.
  Test: gone as above; unchanged: `fichero/Tests/Unit/general/Services/ActivityServiceTests.swift`.
- `one-path.app.dead-and-doubled-converters` [GAP] (#7174) — A wire value is the generated `Components.Schemas` type. Goes now
  (about 100 lines): `listBatchesAsInfo`, `getBatchAsInfo`, `pauseBatchAsInfo`, `cancelBatchAsInfo` and
  `convertToBatchInfo` (`Services/BatchService.swift:237-262`, no caller), and the second copy of the four converters
  that are identical in `Services/DocumentService+DocumentConversion.swift:113-185` and
  `Services/ImportService+Conversions.swift:61-103`. The other mirror types wait on `one-path.app.generated-types-only`.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Models/DocumentModelTests.swift`.
- `one-path.shims.app-action-and-automation-services` [GAP] (#7174) — Actions go through `ActionLibraryService`, automation
  through `AutomationService`. Goes: `Services/ActionsService.swift` ("Thin compatibility shim … (#1711)"; 30 files to
  repoint) and `Services/AutomationAPIService.swift` (105 lines, every method forwards; 3 callers), and
  `SearchService.searchCompatible` (`Services/SearchService.swift:177`; its one caller `Models/SearchStore.swift:97`).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Services/ActionInvokeServiceTests.swift`.
- `one-path.shims.app-one-client` [GAP] (#7174) — The app's one client is `FicheroClient`. Goes: `Services/APIClient.swift`
  (151 lines; `App/AppState/AppState.swift:182` calls it the "App-wide APIClient for legacy services") after the 43
  files that take it are repointed, folder by folder, and the `AppState` backend Booleans (`AppState.swift:45-60`,
  "read-only shims over `engine.phase`") after their readers read `engine.phase`.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Transport/ServiceHostReconfigurationTests.swift`.
- `one-path.shims.engine-moved-modules` [GAP] (#7174) — A moved module leaves nothing behind
  (`code-org.folders.python-no-shim-modules`). Goes: the six modules under `workflows/` that replace themselves in
  `sys.modules` with the `fichero_builder` module of the same name (`brief_tool.py`, `check_tool.py`, `jail.py`,
  `land_tool.py`, `policy_hook.py`, `start_tool.py`; since 2026-11-01), `citations/renderer.py` (a star import of
  `knowledge/renderer.py`; one importer, `citations/__init__.py:3`), `_langchain_timeout_budget`
  (`llm/__init__.py:4016`, no call) and the lazy re-export table of `workflows/__init__.py:39-102`. Callers to move:
  the seven engine test files (2,534 lines) that test builder code under the old names move to `fichero-builder/tests/`
  or go where that folder already has the case.
  Test: gone; unchanged: the builder's own tests and `tests/unit/citations/`.
- `one-path.app.one-model-picker` [GAP] (#7174) — A model is picked through the `SharedModelRow` family under
  `Views/Shell/Toolbar/SharedModelPicker/`. Goes: the view `ModelPicker` (`Views/Workflow/Nodes/ModelPicker.swift:56`,
  built only at its own `#Preview`, `:235`; about 170 lines). Stays, moved to its own file: the nested `ModelChoice`
  and `ProviderOption`, which other files use.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Workflow/NodeModelListParityTests.swift`.
- `one-path.app.one-model-catalogue` [GAP] (#7174) — Models are found through the recipe finder (`ui/models-and-compute-window.md`:
  "no second catalogue exists"). Goes: `Views/Settings/AI/AIProviders/AIModelCatalog.swift` (314),
  `Services/ModelService.swift` (132) and `Services/ModelServiceTypes.swift` (99). Caller to move:
  `AIProviderAddModelsSheet.swift:27`, onto the finder.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift`.
- `one-path.cli.client-methods-nobody-calls` [GAP] (#7174) — A CLI command reaches a route through the generated surface
  (`openapi_surface_generated.py`). Goes: the 29 methods of `fichero_cli/client.py` that no command or MCP tool calls
  (167 lines; the names are in the review's appendix A and section 1.1). The other 81 wait on
  `one-path.cli.one-route-one-command`.
  Test: gone; unchanged: `fichero-cli/tests/` and `fichero-mcp/tests/test_mcp_generated.py`.
- `one-path.engine-owns.run-state-words` [GAP] (#7174) — The engine owns the words of a run's state
  (`workflows/run_status.py:21-73`, in the schema "so the app can replace its hand-rolled status enums with the
  generated one"). Goes: the eleven Swift parsers of those strings (`Views/Activity/Monitor/ActivityMonitorPhase.swift:30-43`,
  `Services/ActivityTypes.swift:203-230` and nine more), replaced by the generated enum. The parser that reads an
  unknown state as "completed" is a bug filed apart, fixed before this line's batch.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Models/ActivityStateWordsTests.swift`.
- `one-path.engine-owns.served-tables` [GAP] (#7174) — The app reads a table the engine serves. Goes: the static language list
  (`Views/LooveCoverage/LooveCoverageLanguageCatalog.swift:50-216`; `GET /api/recipes/languages` serves it), the tool
  icon tables written three times (`WorkflowNodeCard.swift:48-73`, `WorkflowNodeRow.swift:96-121`,
  `WorkflowNodeView+Styling.swift:10-81`; `GET /api/workflows/tools`), the Set Up stage table
  (`Views/Activity/Detail/ActivityDetails+RunStages.swift:11-41`; `GET /api/recipes/stages`) and the provider logo table
  (`Views/Shell/Toolbar/ModelChipToolbarItem.swift:340-352`; the served `logo_asset`, which also puts the 7 unused image
  sets to use). About 450 lines, one table per commit. Where the served table and the Swift one differ today (the
  engine's `leave-out` and `sharing` stages, `docx`, the three "Into what" defaults) the difference is a fix filed
  apart and lands first.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/LooveCoverageCatalogTests.swift`.

### D. Two paths for one job, and no spec names the one that stays (each waits for its question)

- `one-path.dead.waived-view-files` [GAP] (#7174) — Question 2. Would go: `WorkflowExecutionView.swift` (338; the Activity
  pane replaced it, #2546), `WorkflowChainListView.swift` and its four parts (501), `ScrollWheelZoom.swift` (89) and
  `SimpleWorkflowView.swift` (58): 986 lines, with their waivers in `scripts/check_dead_files.py`. Deleted on 2026-11-15
  and restored the same day because the ruling of 2026-11-14 named six other types.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Models/WorkflowArchitectureBoundaryTests.swift` less one line.
- `one-path.app.one-canvas-renderer-2d` [GAP] (#7174) — Question 3. Survivor if yes: `CanvasSceneView`. Would go:
  `Views/Library/ViewModes/Canvas/2D/Legacy/` (4 files, 914 lines), the `else` branch at
  `Views/Library/LibraryView+CanvasModes.swift:134` and the flag `canvasRealityKit2DEnabledInternal`
  (`Models/FeatureManager.swift:284`; defaults to true, set true again by the release profile, no control writes it).
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Library/Canvas2DProjectionTests.swift`.
- `one-path.app.one-canvas-renderer-3d` [GAP] (#7174) — Question 3. Survivor if yes: `CanvasSpaceView`. Would go:
  `Views/Library/ViewModes/Canvas/3D/SpaceSceneView.swift:1-1042`, the `else` branch at `LibraryView+CanvasModes.swift:186`
  and the flag `canvasRealityKit3DEnabledInternal` (`FeatureManager.swift:294`). Stays, moved to its own file:
  `SpaceTextureCache` (`SpaceSceneView.swift:1043-1169`), which the new renderers use.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Views/Library/Canvas3DCameraProjectionTests.swift`.
- `one-path.contract.route-modules-orchestration` [GAP] (#7174) — Question 1. Would go, with the operations leaving the
  contract and the generated CLI and MCP surfaces regenerated: `api/routes/workflow/orchestration.py` (10 routes, 524
  lines, 2026-04-11) and `api/routes/document/campaigns.py` (3, 234). No hand-written caller in the app, CLI, MCP, web
  or scripts; the app never called them in its history (`git log -S` on the generated names).
  Test: gone; the contract diff lists exactly the removed operations and no other.
- `one-path.contract.route-modules-explain-and-cache` [GAP] (#7174) — Question 1. As above: `api/routes/search/explain.py` (4
  routes, 540), `api/routes/workflow_execution/cache.py` (4, 147), `api/routes/mcp/tools.py` (1, 60).
  Test: gone; the contract diff lists exactly the removed operations.
- `one-path.contract.route-modules-georeference-and-projects` [GAP] (#7174) — Question 1. As above:
  `api/routes/document/georeference.py` (4, 462), `api/routes/system/projects.py` (4, 298).
  Test: gone; the contract diff lists exactly the removed operations.
- `one-path.contract.route-modules-links-and-comments` [GAP] (#7174) — Question 1. As above: `api/routes/library/links.py` (6,
  454), `api/routes/kg/comments.py` (1, 140).
  Test: gone; the contract diff lists exactly the removed operations.
- `one-path.contract.route-modules-folders-and-memory` [GAP] (#7174) — Question 1. As above:
  `api/routes/document/folders.py` (5, 439), `api/routes/system/agent_memory.py` (5, 388).
  Test: gone; the contract diff lists exactly the removed operations.
- `one-path.contract.scattered-routes-nobody-calls` [GAP] (#7174) — Question 1. The operations with no hand-written caller
  outside those modules (about 200 of the 260; the review's appendix E lists them by route module), among them the 66
  typed routes that wrap a registered action. Each gets an app caller, a hand-written command, a line in the
  endpoint-coverage known-gaps file saying why the generated command is its caller, or leaves the contract. The count
  is `code-org.dead.route-names-its-caller`. One deprecated operation, `POST /api/kg/sparql`
  (`api/routes/kg/sparql.py:231-246`), has one caller to move (`fichero_cli/__main__.py:4516`) and goes whatever the answer.
  Test: the count of that guard falls to the number of reasoned entries; the contract diff lists the removed operations.
- `one-path.contract.one-door-per-action` [GAP] (#7174) — Question 1. For the 23 actions the app reaches both by typed route
  and by name through `POST /api/actions/invoke`, the app uses one door (for example `rights.withdraw` at
  `Views/Inspector/Source/Sections/InspectorRightsSection.swift:44` beside `POST /api/rights/{record_id}/withdraw` at
  `api/routes/document/rights.py:333`). `harness/audited-action-layer.md` makes `ActionRegistry.invoke` the one
  mutation path and does not say which door a client uses.
  Test: a source scan of the app finds each action reached by one door only.
- `one-path.engine.one-scheduler-and-watcher` [GAP] (#7174) — Question 4. The engine has one job scheduler
  (`execution/jobs.py`) and one folder watcher (`sync_folder.py:574-603`). Beside them: `workflows/scheduler.py` (788,
  APScheduler), `workflows/file_watcher.py` (844, watchdog) and their routes (439 and 434), 2,616 lines with the app's
  Automation menu as caller. Kept: they start at engine start and send their work through the job queue. Retired:
  they go with the menu.
  Test: gone or folded; unchanged: `tests/unit/api/test_routes_schedules.py` for whichever stays.
- `one-path.engine.one-undo-log` [GAP] (#7174) — Question 9. Undo is the action registry's
  (`POST /api/actions/audit/{id}/undo`). Goes by an existing ruling (`harness/audited-action-layer.md`:
  "`mutations.py::undo_mutation` is ruled to retire (2026-10-04)"): `MutationLog` (`models/knowledge.py:1721`) with
  its undo route (`POST /api/kg/mutations/{id}/undo`) and its 7 write sites. Waits for the answer: the entity-curation
  audit undo (`api/routes/kg/entity_curation.py:669`, `:812`). About 400 lines.
  Test: gone; unchanged: `tests/unit/api/test_action_undo.py`.
- `one-path.engine.one-url-guard` [GAP] (#7174) — Question 13. A URL the engine fetches is judged by
  `security/url_security.py`. Goes: the second guard at `api/routes/research/tools.py:68-193` (about 120 lines), which
  also refuses a `/../` path and a blocked scheme inside the query or fragment. Which rules the one guard keeps is the
  question; until it is answered the same URL is judged differently by door.
  Test: gone; unchanged: `tests/unit/security/test_url_security.py` with the kept rules as cases.
- `one-path.engine.builder-owns-workers` [GAP] (#7174) — Question 12. Builder workers are started by `fichero-builder`. Would
  go: `api/routes/workers.py` (113 lines, three dev-tier routes), `workflows/worker_process.py` (290) and
  `db/worker_addresses.py`; the actions `worker.start`, `worker.stop` and `worker.tell` are named nowhere else.
  Test: gone; the contract diff lists the three operations.
- `one-path.leftovers.app-launch-migrations` [GAP] (#7174) — Question 10. The app runs eight migrations at every launch: the
  `fichero.engine.host` key rename (#4227), library paths re-keyed to NFC (`Models/LibraryManager+Persistence.swift:54-101`,
  #3076), `Models/MultiuserMigration.swift` (#5914), provider keys copied out of the engine's keychain service
  (`Services/ProviderKeyStore.swift:144-225`), the purge of a retired sidebar key at every `SidebarView.init`
  (`Models/SidebarState.swift:99-119`, #4104), a decode-only legacy workspace shape
  (`Views/Shell/WindowLayout/WindowWorkspace.swift:65-116`, #4685), a second first-run key and three legacy aliases.
  No document says when one may be dropped. About 350 lines.
  Test: gone; unchanged: a launch over a fixture preferences file of the oldest supported version still opens its library.
- `one-path.leftovers.engine-migrations` [GAP] (#7174) — Question 10. The engine has four migration mechanisms
  (`db/migrations/schema.py` at every open with no version table, `db/migrations/runner.py` behind `/api/migrations`,
  `maintenance/`, and one-time folds inside `Database`). Would go on the answer: the two runner migrations only tests
  reach and `api/routes/system/migrations.py` (6 routes, 435 lines, no hand-written caller). Three migrations that run
  twice per open (`db/__init__.py:1163-1165`, `db/manager.py:259-261`) are a fix filed apart.
  Test: gone; unchanged: the folder `tests/unit/db/` over a fixture library of the oldest supported schema.
- `one-path.flags.engine-switches` [GAP] (#7174) — Question 11. A switch has a second value somebody sets. Would go with the
  branch each guards: `FICHERO_STREAM_ELEMENTWISE` (`workflows/builder.py:427-437`; off since 2026-08-12, set only by
  tests; the Activity spec's migration step 5 says "per-page streaming on and its flag deleted") and
  `FICHERO_EMBEDDINGS_INT8` (`db/embeddings.py:1310-1313`; set nowhere, guarding four quantise blocks and two stored
  columns). About 110 lines.
  Test: gone; unchanged: the folders `tests/unit/workflows/`, `tests/unit/db/`.
- `one-path.leftovers.unwired-modules` [GAP] (#7174) — Question 7. Built and never wired in, only their own tests import them:
  `llm/apple_translation.py` (183), `llm/apple_guided_schemas.py` (158), `training/bakeoff_lines.py` (243),
  `training/one_trainer.py` (70), `training/tune_places.py` (78), `training/resumable.py` (64), `execution/ghg.py`
  (28), and in the app `Views/Sharing/AgentConsent/` (138 lines of sheet). Each is finished (a caller in the product)
  or dropped with its test; one answer each.
  Test: each module has a caller outside its own test, or is gone.
- `one-path.leftovers.in-memory-transport` [GAP] (#7174) — Question 15. The app's one transport is the socket. Would go:
  `fichero/fichero-api-client/Sources/FicheroAPIClient/InMemory/` (6 files, 723 lines, inside
  `#if os(macOS) && FICHERO_INMEMORY`, which `Package.swift` sets false) and five test files (1,186 lines) inside the
  same condition, which never compile. A comment says the code is "kept, not deleted" (#5271).
  Test: gone; unchanged: the client package's tests.
- `one-path.dup.platform-twins` [GAP] (#7174) — Question 8. A coordinator's logic exists once, in a platform-neutral
  extension; the macOS and iOS files hold only what differs. Today six pairs share about 800 identical lines
  (`Views/Reader/Knowledge/DocumentKGWebPaneCoordinatorMacOS.swift` and its iOS twin 371 in 14 functions; the PDF
  coordinator 139; the canvas views and renderers 208; the cursor-tracking image views 88), and the iOS twins fell
  behind (`reviews/2026-11-28-view-choosers.md`, 2.2).
  Test: gone as `code-org.dup.no-second-copy-of-a-function`; unchanged: `fichero/Tests/Unit/general/Models/DocumentKGPaneRouteTests.swift`.
- `one-path.app.generated-types-only` [GAP] (#7174) — Question 5. A wire value is the generated type or a `typealias` of it
  (30 exist). Beside them: hand-written structs with 63 converter functions (1,049 lines) and 67 initialisers from a
  generated type (810); the 27 `*Types`, `*Mappers` and `*Conversion*` files under `Services/` total 5,244 lines. The
  June reform plan says "OpenAPI models only" and no guard holds it. Owed on a yes: the guard, with today's mirror
  types as a baseline that only falls.
  Test: the guard's self-test refuses a new hand-written mirror of a schema type.
- `one-path.cli.one-route-one-command` [GAP] (#7174) — Question 6. `harness/surfaces-from-openapi.md` says "no route has both a
  generated tool and a hand-written one" for MCP (`openapi.mcp.one-route-one-tool`). In the CLI 110 methods of
  `fichero_cli/client.py` (1,133 lines) each wrap one route the generated surface also has. On a yes the 81 with a
  caller are repointed to the generated command and go.
  Test: gone; unchanged: `fichero-cli/tests/`.
- `one-path.app.one-focus-state` [GAP] (#7174) — Question 14. The focused claim or entity is `KGFocusState`
  (`kg/kg-entity-inspector.md` names it). Would fold into it: `Models/ClaimFocusState.swift` (85 lines). Also here:
  the SSE reconnect loop written three times (`Services/ActivityStreamService.swift`,
  `Services/LibraryChangeStream.swift`, `Services/WorkflowStreamService.swift:264`) becomes one, and the second
  in-flight table `SpaceTextureCache` keeps over `StorageService` goes. About 200 lines.
  Test: gone; unchanged: `fichero/Tests/Unit/general/Models/KGFocusStateTests.swift`.

### E. The rule for new work, and the audit

- `one-path.rule.replacement-removes-the-old-path` [GAP] (#7174) — A step that lands a replacement removes the old path in the
  same step, with every caller moved, or files the removal as an issue under this milestone and adds its [GAP] line
  to this spec in the same batch. Held three ways: the reviewer's checklist (`docs/contributor_manual/review-checklist.md`)
  asks "what did this replace, and is it gone or filed?"; a worker's DONE message says what it reused and what it
  deleted; and the counts of the baseline never rise in a batch (the ratchets of `code-org` section G), so a batch
  that adds a second path or orphans the first is red unless it lowers the count elsewhere or carries a waiver naming
  the removal issue. Not built: the checklist line, and the ratchets it rests on.
  Test owed: the checklist carries the question; a batch that adds a function nobody calls fails the per-batch ratchet.
- `one-path.rule.monthly-audit` [GAP] (#7174) — This spec is audited again each month with the same tools and the same counts
  table (the method is "How to rerun this review each month" in the review; the one command is
  `code-org.review.monthly-numbers`). The audit adds a dated column to both baseline tables, reads a fresh sample of
  at least 20 rows per tool and writes the share that was real, adds a [GAP] line for each new finding, flips to [OK]
  each line whose removed names are gone, and files a question only where no spec names the path that stays. It is
  listed as recurring in the experiments ledger (#7174).
  Test owed: the newest column of the counts table equals what the one command prints at the commit the column names.

### Owned by another spec (no line here; the manager raises the issue that exists)

| Finding | Owning behaviour | What goes | Callers to move |
|---|---|---|---|
| Chains, the second chaining mechanism | `source.chain.is-a-workflow` [GAP] (#4949), `source/models-chains-and-projects.md` | `execution/chaining.py` (301), `api/routes/workflow/chains.py` (1,369 lines, 11 routes) | the app's `Models/ChainStore.swift` and `Services/ChainService.swift`, the generated CLI and MCP surfaces; stored chains are converted |
| `/api/tasks`, a second door onto the job table | `activity.every-kind-reports` [PARTIAL], `activity.pause.one-start-stop` [PARTIAL], `ui/activity-pane.md` | the status and list routes of `api/routes/workflow/tasks.py` (797 lines, 15 routes), `workflows/tasks.py`, `workflows/task_types.py`; the six workers stay | none in the app; `api/routes/search/core.py:1738`, the generated surfaces |
| Set Up forked at 31 flag checks in 17 files | `wide.release.behind-one-flag` [PARTIAL], `source/wide-onboarding.md` | the narrow branch at each `isWideSetUpEnabled` site, then the flag | the 17 files |
| Three records of one run | `activity.one-job-model` [PARTIAL] | no removal proposed yet | — |

### Found on the way (bugs; never part of a removal batch)

Each changes what a person sees, so each is its own issue: `FicheroApp.swift:445` tests `APP_STORE` where the project
defines `FICHERO_APP_STORE`, so "Check for Updates…" stays in the App Store build's menu; a saved schedule does not
fire after a relaunch until a request reaches `/api/schedules`; an unknown run state reads as "completed"
(`Views/Sidebar/State/ActivityDataProcessing.swift:170`); a served `docx` file type becomes nil
(`Services/ImportService+Conversions.swift:28`); "Into what" has three defaults; the URL guard differs by door; three
schema migrations run twice at every open; one `.md` file shows headings in the Reader (`Views/Components/MarkdownText.swift`)
and not in Preview (`Views/Preview/MarkdownCanvas.swift`).

## Build order

Removal batches of about 300 to 800 source lines, never mixed with a behaviour change. Every step is proved by its
own Tests line plus the same four things: the removed names are gone (`git grep -w`), the contract is byte-identical
(`scripts/check_openapi_route_set_current.py`) unless the step says it changes, the app builds, and the dead-code
guards' baselines fall and never rise. A step that deletes an engine module regenerates the engine file list
(`scripts/regen_engine_embed_filelist.py`). The counting guards are Stage 3 of `harness/code-organization.md` and land
before Stage 1 here, so nothing rises while it is lowered. Stage 4 steps start when their question is answered.

### Stage 1 — no caller anywhere

#### Step 1.1 — the unused log set-up and unreached engine modules
- Behaviours: `one-path.engine.one-log-setup`, `one-path.dead.engine-unreached-modules`
- Tests: fichero-server/tests/perf/test_engine_cold_start_perf.py, fichero-server/tests/unit/api/test_routes_image_editing.py
- Size: M (about 730 lines, 64 test lines)

#### Step 1.2 — workflow state and start-up code nobody calls
- Behaviours: `one-path.dead.engine-workflow-state`
- Tests: fichero-server/tests/unit/api/test_routes_schedules.py
- Size: M (about 580 lines)

#### Step 1.3 — the old workflow executor
- Behaviours: `one-path.engine.one-workflow-runner`
- Tests: fichero-server/tests/unit/api/test_routes_chains.py
- Size: M (806 lines, about 1,200 test lines, one commit)

#### Step 1.4 — the second graph layer and the unused scorer
- Behaviours: `one-path.engine.one-graph-layer`, `one-path.engine.one-match-scorer`
- Tests: fichero-server/tests/unit/kg/test_mutations.py
- Size: M (615 lines, 662 test lines)

#### Step 1.5 — engine symbols with no reference, workflows and knowledge
- Behaviours: `one-path.dead.engine-symbols-workflows-knowledge`
- Tests: fichero-mcp/tests/test_mcp_generated.py
- Size: M (529 lines)

#### Step 1.6 — engine symbols with no reference, the rest
- Behaviours: `one-path.dead.engine-symbols-api-llm-db`
- Tests: fichero-server/tests/unit/api/test_action_undo.py
- Size: S (407 lines)

#### Step 1.7 — the Action library views
- Behaviours: `one-path.dead.app-action-library-views`
- Tests: fichero/Tests/Unit/general/Models/ActionStoreTests.swift, fichero/Tests/Unit/general/Services/ActionLibraryServiceTests.swift
- Size: M (864 lines)

#### Step 1.8 — the old bibliography and citation panels
- Behaviours: `one-path.app.one-citations-pane`
- Tests: fichero/Tests/Unit/general/Views/Inspector/KnowledgeGraphInspectorSectionTests.swift
- Size: M (645 lines)

#### Step 1.9 — entity service wrappers nobody calls
- Behaviours: `one-path.dead.app-entity-service-wrappers`
- Tests: fichero/Tests/Unit/general/Models/ClaimStoreRoutingTests.swift
- Size: M (579 lines)

#### Step 1.10 — loose dead app files
- Behaviours: `one-path.dead.app-loose-files`
- Tests: fichero/Tests/Unit/general/Views/Reader/ReaderPageActivationTests.swift, fichero/Tests/Unit/general/Models/WorkflowArchitectureBoundaryTests.swift
- Size: M (about 660 lines)

#### Step 1.11 — entity detail extensions, first half
- Behaviours: `one-path.app.entity-detail-extensions-audit`
- Tests: fichero/Tests/Unit/general/Views/Library/ClaimSummaryCardTests.swift
- Size: M (591 lines)

#### Step 1.12 — entity detail extensions, second half
- Behaviours: `one-path.app.entity-detail-extensions-claims`
- Tests: fichero/Tests/Unit/general/Views/Inspector/ClaimDisplayContractTests.swift
- Depends on: 1.11
- Size: M (630 lines)

#### Step 1.13 — dead declarations in Services, A to D
- Behaviours: `one-path.dead.app-declarations-services-a-to-d`
- Tests: fichero/Tests/Unit/general/Services/ActivityServiceTests.swift, fichero/Tests/Unit/general/Models/BatchStoreTests.swift
- Size: M (602 lines)

#### Step 1.14 — dead declarations in Services, E to M
- Behaviours: `one-path.dead.app-declarations-services-e-to-m`
- Tests: fichero/Tests/Unit/general/Services/ImportServiceTests.swift
- Size: M (544 lines)

#### Step 1.15 — dead declarations in Services, N to Z
- Behaviours: `one-path.dead.app-declarations-services-n-to-z`
- Tests: fichero/Tests/Unit/general/Transport/APIClientTests.swift
- Size: M (553 lines)

#### Step 1.16 — dead declarations in Models, and flags nobody reads
- Behaviours: `one-path.dead.app-declarations-models`, `one-path.flags.accessors-nobody-reads`
- Tests: fichero/Tests/Unit/general/Models/FeatureManagerTests.swift, fichero/Tests/Unit/general/Models/FeatureTierFailClosedTests.swift, fichero/Tests/Unit/general/Models/FeatureManagerToolAllowlistTests.swift
- Size: M (about 615 lines)

#### Step 1.17 — dead declarations in Views, Activity to Preview
- Behaviours: `one-path.dead.app-declarations-views-activity-to-preview`
- Tests: fichero/Tests/Unit/general/Views/Inspector/KnowledgeGraphInspectorSectionTests.swift
- Size: M (633 lines)

#### Step 1.18 — dead declarations in Views, Reader to Workflow
- Behaviours: `one-path.dead.app-declarations-views-reader-to-workflow`
- Tests: fichero/Tests/Unit/general/Views/Shell/AdaptiveShellPolicyTests.swift
- Size: S (380 lines)

#### Step 1.19 — small leftovers
- Behaviours: `one-path.dead.small-leftovers`
- Tests: scripts/check_test_plans_runnable.py
- Size: S (under 50 lines)

### Stage 2 — only tests reach it

#### Step 2.1 — the entity detail view
- Behaviours: `one-path.app.entity-detail-view`
- Tests: fichero/Tests/Unit/general/Views/Inspector/KnowledgeGraphInspectorSectionTests.swift, fichero/Tests/Unit/general/Views/Library/OwningLibraryScopeTests.swift
- Depends on: 1.12
- Size: M (810 lines)

#### Step 2.2 — the claim review sheets
- Behaviours: `one-path.app.claim-review-sheets`
- Tests: fichero/Tests/Unit/general/Models/KGFocusStateTests.swift, fichero/Tests/Unit/general/Views/Library/ClaimSourceLandingTests.swift
- Size: M (849 lines)

#### Step 2.3 — the integrations service
- Behaviours: `one-path.app.integrations-service`
- Tests: fichero/Tests/Unit/general/Transport/ServiceHostReconfigurationTests.swift
- Depends on: 1.10
- Size: M (609 lines)

#### Step 2.4 — small models only tests use
- Behaviours: `one-path.tests-only.app-small-models`
- Tests: fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift, fichero/Tests/Unit/general/Models/ActivityStateWordsTests.swift
- Size: M (766 lines)

#### Step 2.5 — small views only tests use
- Behaviours: `one-path.tests-only.app-small-views`
- Tests: fichero/Tests/Unit/general/Views/Preview/PDFHandlingTests.swift
- Size: S (285 lines)

#### Step 2.6 — tests-only declarations in Services, A to K
- Behaviours: `one-path.tests-only.app-declarations-services-a-to-k`
- Tests: fichero/Tests/Unit/general/Services/ActivityServiceTests.swift
- Depends on: 1.13, 1.14
- Size: M (567 lines)

#### Step 2.7 — tests-only declarations in Services, L to Z
- Behaviours: `one-path.tests-only.app-declarations-services-l-to-z`
- Tests: fichero/Tests/Unit/general/Transport/APIClientTests.swift
- Depends on: 1.14, 1.15
- Size: S (415 lines)

#### Step 2.8 — tests-only declarations in Models, A to P
- Behaviours: `one-path.tests-only.app-declarations-models-a-to-p`
- Tests: fichero/Tests/Unit/general/Models/BatchStoreTests.swift
- Depends on: 1.16
- Size: M (560 lines)

#### Step 2.9 — tests-only declarations in Models, Q to Z
- Behaviours: `one-path.tests-only.app-declarations-models-q-to-z`
- Tests: fichero/Tests/Unit/general/Models/RecipeSetupStoreTests.swift
- Depends on: 1.16
- Size: S (378 lines)

#### Step 2.10 — tests-only declarations in Views, About to Preview
- Behaviours: `one-path.tests-only.app-declarations-views-about-to-preview`
- Tests: fichero/Tests/Unit/general/Views/Inspector/KnowledgeGraphInspectorSectionTests.swift
- Depends on: 1.17
- Size: M (647 lines)

#### Step 2.11 — tests-only declarations in Views, Reader to Sidebar
- Behaviours: `one-path.tests-only.app-declarations-views-reader-to-sidebar`
- Tests: fichero/Tests/Unit/general/Views/Shell/AdaptiveShellPolicyTests.swift
- Depends on: 1.18
- Size: M (740 lines)

#### Step 2.12 — tests-only engine symbols, workflow tools
- Behaviours: `one-path.tests-only.engine-workflow-tools`
- Tests: fichero-server/tests/unit/workflows/test_elementwise_streaming.py
- Depends on: 1.5
- Size: M (579 lines)

#### Step 2.13 — tests-only engine symbols, workflows
- Behaviours: `one-path.tests-only.engine-workflows`
- Tests: fichero-server/tests/unit/api/test_routes_chains.py
- Depends on: 1.5
- Size: S (484 lines)

#### Step 2.14 — tests-only engine symbols, db
- Behaviours: `one-path.tests-only.engine-db`
- Tests: fichero-server/tests/unit/models/test_background_tasks.py
- Depends on: 1.6
- Size: M (535 lines, 292 of them after question 10)

#### Step 2.15 — tests-only engine symbols, llm
- Behaviours: `one-path.tests-only.engine-llm`
- Tests: fichero-server/tests/perf/test_engine_cold_start_perf.py
- Depends on: 1.6
- Size: S (402 lines)

#### Step 2.16 — tests-only engine symbols, media and models
- Behaviours: `one-path.tests-only.engine-media-models`
- Tests: fichero-server/tests/unit/models/test_background_tasks.py
- Depends on: 1.6
- Size: M (548 lines)

#### Step 2.17 — tests-only engine symbols, knowledge and the doors
- Behaviours: `one-path.tests-only.engine-knowledge-and-doors`
- Tests: fichero-server/tests/unit/kg/test_mutations.py
- Depends on: 1.5
- Size: M (775 lines)

#### Step 2.18 — tests-only engine symbols, the rest
- Behaviours: `one-path.tests-only.engine-the-rest`
- Tests: fichero-mcp/tests/test_mcp_generated.py
- Depends on: 1.6
- Size: M (668 lines)

### Stage 3 — two paths, the survivor is named

#### Step 3.1 — one image helper and one vision tool body
- Behaviours: `one-path.dup.engine-image-and-vision-helpers`
- Tests: fichero-server/tests/unit/api/test_routes_image_editing.py
- Size: S (about 400 lines)

#### Step 3.2 — one copy of the route helpers
- Behaviours: `one-path.dup.engine-route-helpers`
- Tests: fichero-server/tests/unit/api/test_action_undo.py, scripts/check_openapi_route_set_current.py
- Size: S (about 385 lines)

#### Step 3.3 — one copy of the small engine helpers
- Behaviours: `one-path.dup.engine-small-helpers`
- Tests: fichero-server/tests/unit/api/test_action_undo.py
- Size: M (about 650 lines, one family per commit)

#### Step 3.4 — sibling views share one view
- Behaviours: `one-path.dup.app-sibling-views`
- Tests: fichero/Tests/Unit/general/App/AutomationVerbsMenuTests.swift, fichero/Tests/Unit/general/Views/Inspector/KnowledgeGraphInspectorSectionTests.swift
- Size: M (about 700 lines)

#### Step 3.5 — one date parser, one copy of each app helper, no doubled converter
- Behaviours: `one-path.dup.app-engine-dates-and-helpers`, `one-path.app.dead-and-doubled-converters`
- Tests: fichero/Tests/Unit/general/Transport/APIClientTests.swift, fichero/Tests/Unit/general/Services/ActivityServiceTests.swift, fichero/Tests/Unit/general/Models/DocumentModelTests.swift
- Size: S (about 320 lines)

#### Step 3.6 — the action and automation shims
- Behaviours: `one-path.shims.app-action-and-automation-services`
- Tests: fichero/Tests/Unit/general/Services/ActionInvokeServiceTests.swift, fichero/Tests/Unit/general/App/AutomationVerbsMenuTests.swift
- Depends on: 1.7
- Size: M (about 200 lines removed, 34 files repointed)

#### Step 3.7 — the app's one client
- Behaviours: `one-path.shims.app-one-client`
- Tests: fichero/Tests/Unit/general/Transport/ServiceHostReconfigurationTests.swift, fichero/Tests/Unit/general/Transport/APIClientTests.swift
- Depends on: 3.5, 3.6
- Size: M (about 170 lines removed, 43 files repointed, one folder per commit)

#### Step 3.8 — engine shims of moved modules
- Behaviours: `one-path.shims.engine-moved-modules`
- Tests: fichero-server/tests/unit/workflows/test_check_tool.py
- Size: M (about 130 lines removed, seven test files moved)

#### Step 3.9 — one model picker, one model catalogue
- Behaviours: `one-path.app.one-model-picker`, `one-path.app.one-model-catalogue`
- Tests: fichero/Tests/Unit/general/Views/Workflow/NodeModelListParityTests.swift, fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift
- Size: M (about 715 lines)

#### Step 3.10 — CLI client methods nobody calls
- Behaviours: `one-path.cli.client-methods-nobody-calls`
- Tests: fichero-mcp/tests/test_mcp_generated.py
- Depends on: 1.5
- Size: S (167 lines)

#### Step 3.11 — the app reads the engine's run-state words
- Behaviours: `one-path.engine-owns.run-state-words`
- Tests: fichero/Tests/Unit/general/Models/ActivityStateWordsTests.swift, fichero/Tests/Unit/general/Views/RunTraceStepStatusTests.swift
- Size: S (about 150 lines)

#### Step 3.12 — the app reads the engine's served tables
- Behaviours: `one-path.engine-owns.served-tables`
- Tests: fichero/Tests/Unit/general/Views/LooveCoverageCatalogTests.swift, fichero/Tests/Unit/general/Models/RecipeSetupStoreTests.swift, fichero/Tests/Unit/general/Models/EmbeddingModelChoiceTests.swift
- Size: M (about 450 lines, one table per commit)

### Stage 4 — waits for an answer (one question per step, named in the title)

#### Step 4.1 — the waived dead view files (question 2)
- Behaviours: `one-path.dead.waived-view-files`
- Tests: fichero/Tests/Unit/general/Models/WorkflowArchitectureBoundaryTests.swift, fichero-server/tests/unit/scripts/test_check_dead_files.py
- Size: M (986 lines)

#### Step 4.2 — the legacy 2D canvas renderer (question 3)
- Behaviours: `one-path.app.one-canvas-renderer-2d`
- Tests: fichero/Tests/Unit/general/Views/Library/Canvas2DProjectionTests.swift, fichero/Tests/Unit/general/Views/Library/CanvasBoardTests.swift, fichero/Tests/Unit/general/Views/Library/CanvasCardFacesTests.swift
- Size: M (about 930 lines)

#### Step 4.3 — the legacy 3D canvas renderer (question 3)
- Behaviours: `one-path.app.one-canvas-renderer-3d`
- Tests: fichero/Tests/Unit/general/Views/Library/Canvas3DCameraProjectionTests.swift, fichero/Tests/Unit/general/Views/Library/CanvasArrangementTests.swift
- Depends on: 4.2
- Size: M (about 1,050 lines, the kept cache moved first in its own commit)

#### Step 4.4 — route modules nobody calls: orchestration, campaigns (question 1)
- Behaviours: `one-path.contract.route-modules-orchestration`
- Tests: scripts/check_openapi_route_set_current.py, fichero-mcp/tests/test_mcp_generated.py
- Size: M (758 lines)

#### Step 4.5 — route modules nobody calls: explain, cache, MCP tools (question 1)
- Behaviours: `one-path.contract.route-modules-explain-and-cache`
- Tests: scripts/check_openapi_route_set_current.py, fichero-mcp/tests/test_mcp_generated.py
- Size: M (747 lines)

#### Step 4.6 — route modules nobody calls: georeference, projects (question 1)
- Behaviours: `one-path.contract.route-modules-georeference-and-projects`
- Tests: scripts/check_openapi_route_set_current.py, fichero-mcp/tests/test_mcp_generated.py
- Size: M (760 lines)

#### Step 4.7 — route modules nobody calls: links, comments (question 1)
- Behaviours: `one-path.contract.route-modules-links-and-comments`
- Tests: scripts/check_openapi_route_set_current.py, fichero-mcp/tests/test_mcp_generated.py
- Size: M (594 lines)

#### Step 4.8 — route modules nobody calls: folders, agent memory (question 1)
- Behaviours: `one-path.contract.route-modules-folders-and-memory`
- Tests: scripts/check_openapi_route_set_current.py, fichero-mcp/tests/test_mcp_generated.py
- Size: M (827 lines)

#### Step 4.9 — scattered routes nobody calls, and one door per action (question 1)
- Behaviours: `one-path.contract.scattered-routes-nobody-calls`, `one-path.contract.one-door-per-action`
- Tests: scripts/check_endpoint_coverage_matrix.py, scripts/check_openapi_route_set_current.py
- Depends on: 4.8
- Size: M (re-cut by route module once question 1 is answered; one module per commit)

#### Step 4.10 — one scheduler and one watcher (question 4)
- Behaviours: `one-path.engine.one-scheduler-and-watcher`
- Tests: fichero-server/tests/unit/api/test_routes_schedules.py
- Depends on: 1.2
- Size: M (re-cut once question 4 is answered: 2,616 lines if retired)

#### Step 4.11 — one undo log (question 9)
- Behaviours: `one-path.engine.one-undo-log`
- Tests: fichero-server/tests/unit/kg/test_mutations.py, fichero-server/tests/unit/api/test_action_undo.py
- Size: S (about 400 lines)

#### Step 4.12 — one URL guard (question 13)
- Behaviours: `one-path.engine.one-url-guard`
- Tests: fichero-server/tests/unit/security/test_url_security.py, fichero-server/tests/unit/llm/test_research_ssrf_security.py
- Size: S (about 120 lines)

#### Step 4.13 — the builder owns its workers (question 12)
- Behaviours: `one-path.engine.builder-owns-workers`
- Tests: scripts/check_openapi_route_set_current.py
- Depends on: 3.8
- Size: S (about 460 lines)

#### Step 4.14 — migrations that may stop (question 10)
- Behaviours: `one-path.leftovers.app-launch-migrations`, `one-path.leftovers.engine-migrations`
- Tests: fichero/Tests/Unit/general/Models/FeatureManagerTests.swift, scripts/check_openapi_route_set_current.py
- Depends on: 2.14
- Size: M (about 785 lines)

#### Step 4.15 — engine switches nobody sets (question 11)
- Behaviours: `one-path.flags.engine-switches`
- Tests: fichero-server/tests/unit/workflows/test_elementwise_streaming.py
- Size: S (about 110 lines)

#### Step 4.16 — unwired modules and the compiled-out transport (questions 7 and 15)
- Behaviours: `one-path.leftovers.unwired-modules`, `one-path.leftovers.in-memory-transport`
- Tests: fichero/Tests/Unit/general/Transport/APIClientTests.swift
- Size: M (re-cut once answered: up to 962 and 723 lines)

#### Step 4.17 — platform twins share one body (question 8)
- Behaviours: `one-path.dup.platform-twins`
- Tests: fichero/Tests/Unit/general/Models/DocumentKGPaneRouteTests.swift, fichero/Tests/Unit/general/Services/WebContentProcessRecoveryTests.swift
- Size: M (about 800 lines, one pair per commit)

#### Step 4.18 — generated types only, and one route one command (questions 5 and 6)
- Behaviours: `one-path.app.generated-types-only`, `one-path.cli.one-route-one-command`
- Tests: fichero/Tests/Unit/general/Models/DocumentModelTests.swift, fichero-mcp/tests/test_mcp_generated.py
- Depends on: 3.5, 3.10
- Size: M (the guard and its baseline first; the removals are re-cut from the baseline)

#### Step 4.19 — one focus state, one stream loop (question 14)
- Behaviours: `one-path.app.one-focus-state`
- Tests: fichero/Tests/Unit/general/Models/KGFocusStateTests.swift
- Size: S (about 200 lines)

### Stage 5 — the rule holds for new work

#### Step 5.1 — the reviewer's question and the monthly audit
- Behaviours: `one-path.rule.replacement-removes-the-old-path`, `one-path.rule.monthly-audit`
- Tests: fichero-server/tests/unit/scripts/test_check_dead_files.py
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the app's unit tests named per step pass before and after each removal | `fichero/Tests/Unit/general/` |
| Backend (pytest) | y | the package's unit tests pass before and after; the contract is byte-identical or loses exactly the named operations | `fichero-server/tests/unit/`, `fichero-server/tests/contracts/` |
| MCP / CLI | y | the generated surfaces are regenerated when the contract changes (Stage 4) | `fichero-mcp/tests/`, `fichero-cli/tests/` |
| Click-around, iPhone, iPad, Load | n | no surface is added; nothing a person sees changes | — |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| Contributor | the rule and the reviewer's question | y | `docs/contributor_manual/review-checklist.md` + this spec |
| User, AI / agent, Scripter | — | n (Stage 4 contract removals regenerate the capability reference) | — |

## Decisions

- undated owner: Phase `one-path` (beside every phase) exit: architecture/one-path.md's Stages 1 to 5 landed: no second path left for a job one path does. (moved from the old roadmap data, §phase one-path, #8514)

## Open questions for the owner

Only where no spec names the path that stays. Each names the lines it decides and what each answer does; the number
is the one the review used.

1. **Ruled** (manager 2026-11-30; the owner may change it): the lean: yes for a route that wraps a registered action; no for the 13 whole modules the app never called, each of which needs an app caller, a hand-written command, a spec line or its removal. Where the app can reach an action both ways it uses the typed route. **Does a generated CLI command or MCP tool count as a route's caller?** Decides the six `one-path.contract.*`
   route lines and `one-path.contract.one-door-per-action`. Yes: the 260 operations are the agent surface and stay,
   each with a reason in the known-gaps file, and only the deprecated one goes. No: each needs an app caller, a
   hand-written command, a spec line or a removal. Either way: for an action the app can reach by typed route and by
   name, which door does the app use? Lean: yes for routes that wrap a registered action (they are the typed doors of
   the action surface); no for the 13 whole modules the app never called.
2. **Ruled** (manager 2026-11-30; the owner may change it): the lean: yes. **May the eight waived dead view files go** (`one-path.dead.waived-view-files`, 986 lines)? Lean: yes; nothing
   builds them and the Activity pane replaced the largest.
3. **Ruled** (manager 2026-11-30; the owner may change it): the lean: no; both go with their flags. **Is the legacy canvas "revert path" still wanted** (`one-path.app.one-canvas-renderer-2d`, `-3d`)? No control
   reaches it today. Lean: no; delete both with their flags.
4. **Ruled** (manager 2026-11-30; the owner may change it): kept: `ui/automation.md` specifies schedules and triggers as a feature (dev tier, promoted after #4705's increment). They send through the one job queue, and the second scheduler's own run loop is what goes. **Schedules and file triggers: keep as a feature or retire with the Automation menu**
   (`one-path.engine.one-scheduler-and-watcher`)? Keep: they start at engine start and send through the job queue.
   Retire: 2,616 lines go. No lean: it is a product call.
5. **Ruled** (manager 2026-11-30; the owner may change it): the lean: yes. **Should the "OpenAPI models only" guard of the June reform plan be built**, with today's mirror types as its
   baseline (`one-path.app.generated-types-only`)? Lean: yes.
6. **Ruled** (manager 2026-11-30; the owner may change it): the lean: yes. **Does "one route, one tool" hold for CLI commands as it does for MCP tools**
   (`one-path.cli.one-route-one-command`)? Lean: yes.
7. **Ruled** (manager 2026-11-30; the owner may change it): one test for each: a module that a spec's behaviour line names is finished by that spec's step and stays; a module no spec line names is dropped. The step lists which is which before it deletes anything. **The seven unwired engine modules and the agent-consent sheet: finish or drop**, one answer each
   (`one-path.leftovers.unwired-modules`).
8. **Ruled** (manager 2026-11-30; the owner may change it): the lean: yes. **Should macOS and iOS coordinators share one body by rule** (`one-path.dup.platform-twins`)? Lean: yes; the iOS
   twins already fell behind.
9. **Ruled** (manager 2026-11-30; the owner may change it): the lean: yes, as `mutations.py` is already ruled to. **Does the entity-curation audit undo retire into the action registry's undo**, as `mutations.py` is ruled to
   (`one-path.engine.one-undo-log`)? Lean: yes.
10. **Which launch-time migrations and legacy keys can go, and when may an engine migration be dropped**: a version
    stamp, or idempotent forever (`one-path.leftovers.app-launch-migrations`, `one-path.leftovers.engine-migrations`,
    and two symbols of `one-path.tests-only.engine-db`)?
11. **Ruled** (manager 2026-11-30; the owner may change it): `FICHERO_STREAM_ELEMENTWISE`: turned on and the flag deleted, as migration step 5 of `ui/activity-pane.md` already says. `FICHERO_EMBEDDINGS_INT8`: the flag and its quantise blocks go; the two columns stay unused until a schema step of their own removes them. **`FICHERO_STREAM_ELEMENTWISE`: turn on and delete the flag, or delete it with its branch?
    `FICHERO_EMBEDDINGS_INT8`: drop with its two columns** (`one-path.flags.engine-switches`)?
12. **Ruled** (manager 2026-11-30; the owner may change it): the lean: yes. **Does the engine's dev-worker door (`/api/workers`) go** now that the builder is its own package
    (`one-path.engine.builder-owns-workers`)? Lean: yes.
13. **Ruled** (manager 2026-11-30; the owner may change it): the lean: yes. **Are the route copy's two extra URL refusals wanted on every door** (`one-path.engine.one-url-guard`)? Lean: yes,
    the one guard keeps the stricter rules.
14. **Ruled** (manager 2026-11-30; the owner may change it): the lean: yes. **Does `ClaimFocusState` fold into `KGFocusState`** (`one-path.app.one-focus-state`)? Lean: yes.
15. **Does the compiled-out in-memory transport stay** (#5271; `one-path.leftovers.in-memory-transport`)?
