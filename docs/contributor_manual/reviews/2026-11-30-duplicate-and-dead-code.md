# Duplicate and dead code review: what should not exist (2026-11-30)

Asked for by the owner on 2026-11-30: in the past the project built two systems for one job, kept old code after the
new code landed, and wrote the same thing several times. This review looks for all of it in the SwiftUI app (`fichero/`)
and the Python engine (`fichero-server/`, with the CLI and MCP packages beside it). It is a review and a plan. It
changes no code. The spec lines it adds are in `specs/harness/code-organization.md` under "Duplicate and dead code
(review of 2026-11-30)", all tagged [GAP].

Read at `5e0333fe8e` on 2026-11-30. Sizes: 1,890 app Swift files, 300,066 lines; 840 Python source files in the three
packages, 394,757 lines; 1,362 Swift test files, 166,351 lines; 2,913 Python test files, 488,190 lines; 1,021
operations in the OpenAPI contract.

**The short answer.** About 45,000 source lines (6% of app and engine source) are dead, reached only by a test, or a
second way to do a job. About 10,800 of them, with 1,900 test lines, have no caller at all and need no decision. About
10,800 are kept alive only by tests. About 23,000 sit behind a choice between two paths, and for most of those a spec
already names the path that stays. Copy-paste is the small part: under 1% of app lines and under 1% of engine lines.
The large part is old paths left in place after the new one landed.

## What was read, and how far each tool can be trusted

No build ran (a worker may not build), so nothing below is compiler-backed. "Read" means the declaration and every
remaining mention of its name were read; "script" or "unread" means a script alone says so.

| Tool or method | What it gave | Sample checked | Really dead or duplicate | Commonest false positive |
|---|---|---|---|---|
| `vulture` 2.16 at confidence 80, engine source | 19 hits | all 19 | 3 of 3 unreachable-code hits; 5 of 16 unused variables | a parameter that a base class or callback signature requires (7 of 16) |
| `vulture` at confidence 60, "unused function" | 1,362 hits outside the generated CLI module | 25 at random | 0 of 25 | registered by decorator: `@router.*`, `@action`, `@command` (23 of 25) |
| Python reference count (AST names and strings over all 4,082 `.py` files, plus Swift, shell, TOML, YAML and JSON as text) | 288 symbols, 24 unreached modules | 20 at random after one fix | 20 of 20 (24 of 25 before the fix) | `from m import f as g`: the alias hid the call |
| jcodemunch `find_dead_code`, file level | 2,230 files, confidence capped at 0.6 | all 21 engine `.py` hits | 14 of 21 have no production use | loaded by string or path (4), guard data or a hand-run tool (3) |
| jcodemunch `find_dead_code`, Swift | 1,920 Swift files | not sampled | unusable | Swift has no per-file imports, so every file reads as unimported |
| jcodemunch `get_dead_code_v2`, engine source at 0.67 | 18 symbols in 3 files | all 3 files | 2 of 3 files (`core/logging.py`, `verification_targets.py`) | `execution/ghg.py` is unwired new work, not old code |
| jcodemunch `find_similar_symbols`, engine | 23 clusters (structural mode: the index has no embeddings) | all 23 | 7 of 23 | route handlers of one shape |
| jcodemunch `find_similar_symbols`, app | 0 clusters in 4 runs | none to read | unusable without embeddings | — |
| jcodemunch `get_endpoint_impact` | not used | — | — | the routes are prefix-composed; the operation list of the contract was crossed with callers by script instead |
| Swift reference count, first script (line regex) | 616 declarations | 45 at random | 43 of 45 unused by app code (20 no reference, 23 tests only) | a system protocol witness with no textual caller (`DropDelegate`, `UIScrollViewDelegate`) |
| Swift reference count, second script (tokeniser, declaration extents, fixed point over dead code) | 1,271 candidates | 356 read; all 39 that an independent text recheck questioned | no false positive known among the unflagged; 133 flagged rows left out | — |
| Exact-body function hash, Swift (8+ lines, different files) | 65 clusters, 137 members | first 30 | 30 of 30 | — |
| Shape hash, Swift (identifiers blanked) | 150 clusters, 477 members | first 30 | 8 of 30 | enum-to-string tables and initialisers |
| Exact-body function hash, Python | 23 clusters, 58 functions | 12 | 11 of 12 | — |
| Shape hash, Python (`ast.dump`, names and constants blanked) | 43 clusters, 132 functions | 20 | 11 of 20 | one-statement action routes; prompts that differ only in text |
| Runs of 10+ equal lines, Python | 604 runs, about 3,118 redundant lines | top 20 | 14 of 20 | a shared import header; schema field lists |
| Contract crossed with callers (generated Swift name or path in app code; path or operation id in hand-written CLI, MCP, web and scripts) | 306 operations the app never names | 24 at random, and the repo's own guard | 301 of 306 are in the guard's list | a route that wraps an action the app invokes by name (21 of the 260 with no hand-written caller) |
| `scripts/check_dead_files.py` (existing guard) | 16 candidates, all in its allowlist | compared with this review | it knows 8 of the 58 dead files found here | it judges a file by its primary type only |
| `scripts/check_endpoint_coverage_matrix.py` (existing guard) | 312 operations with no Swift call; 689 operations no spec names | compared with this review | agrees on 301 | — |

`periphery` is not installed on the worker and swiftlint's `unused_declaration` and `unused_import` need a compiler
log, so the Swift numbers are a floor from reference counting, not a compiler's answer.

## The numbers

| Measure | Count | Lines | Status |
|---|---:|---:|---|
| Dead Swift files, no reference in app or tests | 32 | 4,878 | all read |
| Dead Swift files, reached only by tests | 26 | 3,509 | all read |
| Dead Swift declarations outside those files, no reference | 301 | 3,177 | 51 read |
| Swift declarations named only in tests | 280 | 3,307 | 62 read |
| Swift test files named for a dead or test-only type | 19 | 1,097 | script |
| Dead Python modules (no caller, or only their own test, and a spec or comment says the job moved) | 7 | 2,556 | all read |
| Python test files that go with those modules | 4 | 1,907 | all read |
| Python modules built and never wired in (only their own tests import them) | 7 | 824 | all read |
| Dead Python symbols, no reference anywhere | 97 | 936 | word search over the whole tree |
| Python symbols named only in tests | 191 | 3,991 | 34 read |
| Unreachable Python code | 3 sites | about 95 | all read |
| Operations the app never names | 306 of 1,021 | — | the repo's guard says 312 |
| Operations with no hand-written caller at all (generated CLI command and MCP tool only) | 260 | 5,136 handler lines | 188 plain routes (4,188), 66 action wrappers (948), 6 not resolved |
| Route modules in which no route has a hand-written caller | 13 | 4,234 | script |
| Operations marked deprecated | 1 | 16 | `POST /api/kg/sparql` |
| Operations named by no spec | 689 | — | `check_endpoint_coverage_matrix.py` |
| Unused image sets | 7 of 22 | — | all read |
| Unused localisation keys | 0 | — | the app has no string catalogue |
| Parallel systems (two or more implementations of one job) | 30 | about 23,000 | 13 in the engine, 14 in the app, 3 across the contract |
| Duplicate function clusters, exact body, Swift | 65 (137 members) | 911 | 30 of 30 sampled are real |
| File pairs sharing 6 or more identical lines, Swift | 255 | 2,543 | 37 of 40 sampled are real |
| Duplicate function clusters, exact body, Python | 23 (58 functions) | 378 | 11 of 12 sampled are real |
| Helper families written several times, Python (read) | 26 | about 1,450 saved | read |
| Feature flags with no reader, app | 15 (6 more read only by tests) | about 150 | script |
| Engine switches whose value never varies | 2 (2 more always on in the app) | about 110 | read |

Removable in total, by how sure the removal is:

| Tier | Source lines | Test lines | What decides it |
|---|---:|---:|---|
| No caller anywhere | about 10,800 | 1,907 | nothing: rows 1, 2, 3, 15 and 32 below, less the 796 lines of row 1 that wait on a ruling |
| Only tests reach it | about 10,800 | about 2,000 | `code-org.dead.test-only-code` says code and test go together; each symbol is read first because some are test seams kept on purpose |
| Two paths for one job | about 23,000 | not summed | the spec where it names the path that stays; the owner where it does not (questions below) |

## Ranked table

Ranked by lines saved times confidence. "Survivor" is the path that stays. Rows 1 to 3, 15 and 32 need no decision.

| # | What | Do | Source lines | Risk | Survivor | Open question |
|---:|---|---|---:|---|---|---|
| 1 | 32 Swift files nothing references (Action library views, Bibliography and Citation panels, `EntityDetailView` extensions, two `EntityService` wrapper files, `PerformanceService`, old workflow views) | delete | 4,878 | low | the Activity pane, `CitationsInspectorPane`, the node editor | 7 of them (796 lines) carry a waiver "until the owner rules": Q2 |
| 2 | 301 Swift declarations nothing references | delete | 3,177 | low; 250 unread | — | — |
| 3 | 7 dead engine modules: `workflows/executor.py`, `core/logging.py`, `workflows/state.py`, `knowledge/graph_reasoning.py`, `knowledge/probabilistic_scorer.py`, `verification_targets.py`, the empty `fichero_cli/commands/` | delete, with 4 test files | 2,556 (+1,907 test) | low | `execution/runner.py`; `__main__.py` `basicConfig` with `core/engine_log.py`; `knowledge/graph.py`; `knowledge/dedupe.py` | — |
| 4 | 26 Swift files only tests reach (`EntityDetailView` and its sheets, `IntegrationsService`, `MCPServer`, `SegmentEditCommand`, `SegmentSelection`, …) | delete with their tests | 3,509 | low to medium | the Inspector's knowledge sections; nothing for the rest | — |
| 5 | 191 Python symbols only tests name | read each, delete with its test unless it is a test seam | 3,991 | low; 157 unread | — | — |
| 6 | 280 Swift declarations only tests name | read each, delete with its test unless it is a test seam | 3,307 | low; 218 unread | — | — |
| 7 | 188 plain routes with no hand-written caller; 13 whole route modules | delete, or record why a generated command is the caller | 4,188 handler lines | medium | the routes the app calls | Q1 |
| 8 | Two legacy canvas renderers behind two flags that default on and have no control | delete with the flags | about 1,950 | low to medium | `CanvasSceneView`, `CanvasSpaceView` | Q3 |
| 9 | Schedules and file triggers: a second scheduler and a second folder watcher | 59 lines dead now; the family is 2,616 | 59 / 2,616 | low / high | the job queue of `execution/jobs.py` | Q4 |
| 10 | Chains, the second chaining mechanism | fold into workflows | about 1,670 engine, plus the app's chain store and views | high | a workflow with `sub_workflow` nodes | — (spec names it) |
| 11 | 26 helper families written 2 to 22 times in the engine | one helper each | about 1,450 | low | one shared helper | — |
| 12 | Hand-written Swift mirror types and converters beside the generated types | alias the generated type | 1,000 to 1,800; about 100 now | medium to high | the generated `Components.Schemas` types | Q5 |
| 13 | Hand-written CLI client: 110 methods that each wrap one route the generated surface also has | delete the 29 uncalled now (some are also counted in rows 5 and 15); the rest on a rule | 167 / 1,133 | medium | the generated CLI surface | Q6 |
| 14 | `/api/tasks`, a second door onto the job table | retire the status and list routes | 600 to 1,068 | medium | `/api/activity/jobs` | — (spec names it) |
| 15 | 97 Python symbols nothing references | delete | 936 | low | — | — |
| 16 | 7 engine modules built and never wired in | wire or drop | 824 (+865 test) | low | — | Q7 |
| 17 | macOS and iOS twins of one coordinator (6 pairs) | one shared body | about 800 | medium | one platform-neutral extension | Q8 |
| 18 | Small exact duplicates between sibling views; timestamp parsing written 13 times; one helper written several times | one view or helper each | about 920 | low | `LenientISO8601DateTranscoder` for dates | — |
| 19 | 17 engine tables and rules copied into Swift | read the served value | about 600 | mixed | the engine route | — (constitution, rule 2) |
| 20 | A second Hugging Face model catalogue | move the one caller to the finder | about 545 | medium | the recipe finder | — (spec names it) |
| 21 | Three undo logs | retire two | about 400 | medium | the action registry's undo | Q9 |
| 22 | 66 typed routes that wrap a registered action and have no hand-written caller; the app uses both doors for 23 actions | one door per caller | 948 handler lines | medium | not stated | Q1 |
| 23 | Compatibility shims: `ActionsService`, `AutomationAPIService`, `APIClient`, `AppState` Booleans; six `sys.modules` shims and `citations/renderer.py` | repoint callers, delete | about 460 | low to medium | the canonical name each shim names | — |
| 24 | Launch-time migrations and legacy keys in the app; engine migration leftovers | delete what no install needs | about 500 | low | — | Q10 |
| 25 | Flags that never vary: 15 app accessors with no reader, `FICHERO_STREAM_ELEMENTWISE`, `FICHERO_EMBEDDINGS_INT8` | delete the flag and the branch it guards | about 260 | low to medium | the live branch | Q11 |
| 26 | `ModelPicker`, "the one picker used everywhere", built only by its own preview | delete the view | about 170 | low | `SharedModelRow` | — |
| 27 | The engine's dev-worker door (`/api/workers`, `workflows/worker_process.py`) beside `fichero-builder` | delete, repoint 7 test files | about 460 (+2,185 test to repoint or drop) | low | `fichero-builder` | Q12 |
| 28 | The SSRF URL guard written twice, with different rules | one guard that keeps the stricter rules | about 120 | medium (security) | `security/url_security.py` | Q13 |
| 29 | Set Up forked at 31 flag checks | finish the cut | 150 to 300 | planned | the wide Set Up | — (spec names it) |
| 30 | Two focused-claim states; two Markdown renderers; three SSE reconnect loops; thumbnails de-duplicated twice | fold | about 250 | medium | `KGFocusState`; `MarkdownText` | Q14 |
| 31 | The in-memory transport, compiled out by `inMemoryTransport = false` | delete or keep by ruling | 723 (+1,186 test) | low | the socket transport | Q15 |
| 32 | Unreachable code (3 sites), 7 unused image sets, one empty test file, one empty skipped test class, 3 stale project file references | delete | about 95 | low | — | — |

## 1. Parallel systems

### 1.1 In the engine

Paths are under `fichero-server/src/fichero_server/` unless they say otherwise. Spec paths are under
`docs/contributor_manual/specs/`.

**The old workflow executor (row 3).** `workflows/executor.py:1-806` (`WorkflowExecutor`, `ResourcePool`,
`SSEEventAdapter`) and `workflows/state.py:1-497` date from 2025-12-25 and were last touched by the package rename
`14ae4640a5` (2026-07-29). The runner is `execution/runner.py` (first commit 2026-01-09, 142 commits since). Source
callers of the old side: 0. Test callers: `tests/unit/workflows/test_workflow_executor.py` (1,181 lines, the whole
file), one test in `test_chaining.py:97-107` and one in `test_workflow_code_bugs.py:283-299`. `state.py` has no caller
anywhere. Spec: `ui/activity-pane.md`, "Migration order", step 6: "Fold batch, chains and automation into jobs and
delete the dead executors"; `activity.legacy-chain-retired` [OK] says the old chain executor "is deleted with its
passthrough to the standalone executor". The chain executor went in `45bfd39169` (2026-10-28); this file stayed.

**Logging (row 3).** `core/logging.py:1-510` (`FicheroLogger`, `JSONFormatter`, `configure_logging`) has no importer
in source or tests. `core/failure_ledger.py:9-11` says "core/logging.py is not the engine's log set-up; `__main__.py`'s
basicConfig is", and `source/engine-silent-failures.md:82` says `configure_logging` "is called nowhere".

**Two NetworkX layers (row 3).** `knowledge/graph_reasoning.py:1-455` (2026-04-11) is reached only by
`tests/unit/kg/test_graph_reasoning.py` (460 lines). `knowledge/graph.py` (2026-05-11) serves the 12
`/api/kg/graph/*` routes.

**`/api/tasks` beside `/api/activity/jobs` (row 14).** `api/routes/workflow/tasks.py` (797 lines, 15 routes),
`workflows/tasks.py` (157) and `workflows/task_types.py` (114) answer for work that is a job row since 2026-10-03. No
Swift caller today, and `git log -S` on the generated name of `POST /api/tasks/reindex` under `fichero/fichero` is
empty. Other
callers: the generated CLI and MCP surfaces, and `api/routes/search/core.py:1738`, which starts a reindex through
`job_task_queue`. Spec: `activity.every-kind-reports` [PARTIAL], "every kind of work reports through
`/api/activity/jobs`, not a route or list of its own"; `activity.pause.one-start-stop` [PARTIAL], "a kind's own routes
are callers of it or are retired." The six workers in `workflows/task_workers.py` (613) stay.

**Chains (row 10).** `execution/chaining.py` (301, 2026-01-09) and `api/routes/workflow/chains.py` (1,369 lines, 11
routes) against a workflow with `sub_workflow` nodes (`workflows/subworkflow.py`, 8 shipped presets). Spec:
`source/models-chains-and-projects.md`, `source.chain.is-a-workflow` [GAP] (#4949): "a chain is a workflow; the second
chaining mechanism that ships today (`execution/chaining.py`) is folded into the workflow graph and retired." Callers:
the app (`Models/ChainStore.swift`, `Services/ChainService.swift`), generated CLI and MCP. High risk: a person sees it
and stored chains need converting.

**Schedules and file triggers (row 9).** `workflows/scheduler.py` (788, APScheduler), `workflows/file_watcher.py`
(844, watchdog) and their routes (439 and 434) run beside the one job scheduler in `execution/jobs.py` and the other
watchdog watcher at `sync_folder.py:574-603`. Dead now: `workflows/scheduler.py:760-788` and
`workflows/file_watcher.py:815-844`; `init_scheduler` and `init_file_watcher` have no caller (the spec says so too,
`activity.pause.global` [PARTIAL]). A side effect found on the way: a scheduler exists for a library only after a
request reaches `/api/schedules` in that process (`api/routes/workflow/schedules.py:191-203`), so a saved schedule does
not fire after a relaunch until then. That is a bug to file, not a removal.

**Three undo logs (row 21).** `MutationLog` (`models/knowledge.py:1721`, undone by `api/routes/kg/mutations.py:139`,
still written at 7 sites); the entity-curation audit undo (`api/routes/kg/entity_curation.py:669`, `:812`); and the
action registry (`POST /api/actions/audit/{id}/undo`). Spec: `harness/audited-action-layer.md`:
"`mutations.py::undo_mutation` is ruled to retire (2026-10-04)." The spec is silent on the second.

**The SSRF guard, twice (row 28).** `security/url_security.py:11-105` and `api/routes/research/tools.py:68-193`. The
route copy also refuses a `/../` path and a blocked scheme inside the query or fragment; the shared one does not, and
it is what `workflows/tools/research.py` and `loaders/iiif_loader.py` use. The same URL is judged differently by door.

**Two model install paths.** `llm/local_model_catalog.py:323-447` (`LocalModelInstallCoordinator.start_install` and
its thread path, about 115 lines) has no production caller; its own docstring says "every model now downloads through
the one path, `POST /api/local-models/download` (#5620)". Counted in row 5.

**The hand-written CLI client (row 13).** `fichero-cli/src/fichero_cli/client.py` has 110 public methods (1,133 lines)
that each make one request to a contract route, beside `openapi_surface_generated.py`, which has a command per
operation. 29 of them (167 lines) have no caller in the CLI or MCP source. `harness/surfaces-from-openapi.md` states
"no route has both a generated tool and a hand-written one" for MCP only (`openapi.mcp.one-route-one-tool`).

**Four migration mechanisms (row 24).** `db/migrations/schema.py` (about 20 idempotent functions run at every open, no
schema-version table), `db/migrations/runner.py` behind `/api/migrations`, `maintenance/` (6 modules), and one-time
folds inside `Database`. Three migrations run twice per open (`db/__init__.py:1163-1165` and `db/manager.py:259-261`).
Five `Database._migrate_*` delegates (`db/__init__.py:8880-8903`) have no caller.

**Three records of one run.** `WorkflowRunRecord` rows, the LangGraph checkpoint, and `jobs` rows "mirrored from the
run record"; `workflows/run_account.py:1-6` exists because "the two read different records". `activity.one-job-model`
is [PARTIAL]; no removal is proposed here.

**The dev-worker door (row 27).** `api/routes/workers.py` (113 lines, three routes, dev tier),
`workflows/worker_process.py` (290) and `db/worker_addresses.py` start and stop builder workers from the engine. The
builder moved to its own package on 2026-11-01 (`f75f7832de`), leaving six shims under `workflows/` that replace
themselves in `sys.modules` with the `fichero_builder` module of the same name. The actions `worker.start`,
`worker.stop` and `worker.tell` are named nowhere outside `workers.py`; the builder package does not call them. Seven
engine test files (2,534 lines) test builder code through the old names, and the builder's own test folder has no copy.

Looked at and cleared: `loaders/unified.py` is live through a lazy export (`loaders/__init__.py:46-63`, called at
`importers/ingest.py:1233`); `security/authz_kinds.py` is a table its guard test reads; `fichero_server/mcp/` is an MCP
client and `fichero-mcp` the server; settings have one reader and pricing one path; `search/`, `retrieval/` and
`finddocs/` do different jobs. Not examined in depth: caches (74 `lru_cache` uses and four hand-made TTL caches),
thumbnails, text geometry, `formats/`, and the five KG extraction tool files (8 per-section extractors and 12 cleanup
tools are in no shipped workflow; whether the node palette keeps them is the owner's).

### 1.2 In the app

Paths are under `fichero/fichero/`.

**Two canvas renderers per mode (row 8).** `Views/Library/ViewModes/Canvas/2D/Legacy/` (4 files, 914 lines) and
`Canvas/3D/SpaceSceneView.swift:1-1042` are drawn only from the two `else` branches at
`Views/Library/LibraryView+CanvasModes.swift:134` and `:186`. The switches `canvasRealityKit2DEnabledInternal` and
`canvasRealityKit3DEnabledInternal` (`Models/FeatureManager.swift:284`, `:294`) default to true and are set to true
again by the release profile (`Models/FeatureManager+Tiers.swift:83-84`); no control writes them. Spec:
`ui/library-view-modes.md`, `library.modes.canvas-and-space-are-gated-renderer-pairs` [PARTIAL], which records the pair
and gives no end date. `SpaceTextureCache` (`SpaceSceneView.swift:1043-1169`) is used by the new renderers and stays.

**Mirror types beside generated types (row 12).** Two ways are in use: 30 `typealias X = Components.Schemas.…`, and
hand-written structs with 63 converter functions (1,049 lines) and 67 `init(… Components.Schemas …)` initialisers (810
lines). The 27 `*Types`, `*Mappers` and `*Conversion*` files under `Services/` total 5,244 lines. Dead now:
`listBatchesAsInfo`, `getBatchAsInfo`, `pauseBatchAsInfo`, `cancelBatchAsInfo` and `convertToBatchInfo`
(`Services/BatchService.swift:237-262`). Written twice: four converters identical in
`Services/DocumentService+DocumentConversion.swift:113-185` and `Services/ImportService+Conversions.swift:61-103`.
`architecture/fichero/reform_masterplan_2026-06.md`, "6b. PROGRAMMATIC GUARDRAILS", item 2, says "OpenAPI models only";
no guard for it exists.

**A second Hugging Face catalogue (row 20).** `Views/Settings/AI/AIProviders/AIModelCatalog.swift` (314),
`Services/ModelService.swift` (132) and `Services/ModelServiceTypes.swift` (99), with one caller
(`AIProviderAddModelsSheet.swift:27`). `ui/models-and-compute-window.md` says of the recipe finder: "one search, one
kept result, one card shape; nothing is searched twice and no second catalogue exists."

**Model pickers (row 26).** `Views/Workflow/Nodes/ModelPicker.swift` (252 lines) is built only at its own `#Preview`
(`:235`); other files use only its nested `ModelChoice` and `ProviderOption`. The `SharedModelRow` family under
`Views/Shell/Toolbar/SharedModelPicker/` replaced it. Six pickers sit over that row with their own list assembly.

**Platform twins (row 17).** `Views/Reader/Knowledge/DocumentKGWebPaneCoordinatorMacOS.swift` and `…iOS.swift` share
371 identical lines in 14 functions; the PDF coordinator 139; the canvas 2D and 3D views and renderers about 208; the
cursor-tracking image views 88. The review of 2026-11-28 (`reviews/2026-11-28-view-choosers.md`, 2.2) shows the cost:
the iOS twins fell behind.

**Set Up, forked (row 29).** `FeatureManager.isWideSetUpEnabled` is tested at 31 sites in 17 files. Planned:
`source/wide-onboarding.md`, `wide.release.behind-one-flag` [PARTIAL].

**Shims over a canonical service (row 23).** `Services/ActionsService.swift:17-58` ("Thin compatibility shim over the
canonical `ActionLibraryService` (#1711)", used by 30 files); `Services/AutomationAPIService.swift` (105 lines, every
method forwards to `AutomationService`); `Services/APIClient.swift` (151 lines; `App/AppState/AppState.swift:182`
calls it the "App-wide APIClient for legacy services", and 43 files take it while the rest take `FicheroClient`); the
`AppState` backend Booleans (`AppState.swift:45-60`, "read-only shims over `engine.phase`").

**Two focused-claim states, two Markdown renderers, three SSE loops, thumbnails twice (row 30).**
`Models/ClaimFocusState.swift` (85) beside `Models/KGFocusState.swift` (139), where `kg/kg-entity-inspector.md:40-50`
names the second; `Views/Preview/MarkdownCanvas.swift` (33, inline only) beside `Views/Components/MarkdownText.swift`
(216), so one `.md` file shows headings in the Reader and not in Preview; `Services/ActivityStreamService.swift` and
`Services/LibraryChangeStream.swift` share 34 lines, with `Services/WorkflowStreamService.swift:264` a third loop;
`SpaceTextureCache` adds a second in-flight table over `StorageService`.

Looked at and cleared: no `URLSession` call exists in app code (every request goes through the generated client); one
chat, one Activity store; of 267 settings keys only the engine-host keys are defined in more than one place;
`Views/Prototypes` and `Views/LooveCoverage` are live. Not audited: action dispatch against the action registry (169
`.keyboardShortcut` sites), and the pairing, sidebar and onboarding flows line by line.

### 1.3 Across the contract

**Two doors to one action (row 22).** 219 routes are a thin wrapper over `registry.invoke(db, "<name>", …)`. The app
calls the typed route for 138 of them, invokes the action by name through `POST /api/actions/invoke` for 49, and does
both for 23. 66 wrapper routes have no hand-written caller; for 21 of those the app invokes the same action by name
(for example `rights.withdraw` at `Views/Inspector/Source/Sections/InspectorRightsSection.swift:44`, while
`POST /api/rights/{record_id}/withdraw` at `api/routes/document/rights.py:333` waits for a caller).
`harness/audited-action-layer.md` makes `ActionRegistry.invoke` "the single mutation path" and does not say which door
a client uses.

**Engine tables and rules copied into Swift (row 19).** Constitution, hard constraint 2: "The engine owns the logic."
17 sites, 11 read on both sides. The largest: a static ISO language list in
`Views/LooveCoverage/LooveCoverageLanguageCatalog.swift:50-216` beside `GET /api/recipes/languages`; eleven parsers of
engine run-state strings (for example `Views/Activity/Monitor/ActivityMonitorPhase.swift:30-43`,
`Services/ActivityTypes.swift:203-230`) beside `workflows/run_status.py:21-73`, whose own comment says the enum is in
the schema "so the app can replace its hand-rolled status enums with the generated one"; tool icon tables three times
(`Views/Workflow/Nodes/WorkflowNodeCard.swift:48-73`, `WorkflowNodeRow.swift:96-121`,
`WorkflowNodeView+Styling.swift:10-81`) beside `GET /api/workflows/tools`; the Set Up stage table
(`Views/Activity/Detail/ActivityDetails+RunStages.swift:11-41`, "kept in step with the engine's list by hand") beside
`GET /api/recipes/stages`. Drift that is already a bug or close to one:

- an unknown run state maps to "completed" (`Views/Sidebar/State/ActivityDataProcessing.swift:170`);
- Swift `FileType` has no `docx`, so a served `docx` becomes nil (`Services/ImportService+Conversions.swift:28`);
- three defaults for "Into what": `expanded` in Swift, `as_written` in the engine's question, `regularised` in the
  engine's run fallback;
- the engine has `leave-out` and `sharing` stages the Swift table lacks.

**Routes only a generated surface reaches (row 7).** See section 5.

## 2. Leftovers

**Flags that never vary (row 25).** In the app, 15 accessors in `Models/FeatureManager+Accessors.swift` have no reader
outside `FeatureManager*`: `isAgentsEnabled`, `isKnowledgeGraphEnabled`, `isLibraryIconZoomControlsEnabled`,
`isPdfScrollGridSyncEnabled`, `isProvidersExtendedEnabled`, `isSearchAdvancedViewsEnabled`, `isSpatialModeEnabled`,
`isWorkspaceModeEnabled` and seven `isWorkflowTools…Enabled`. Six more are read only by tests. The seven workflow-tool
flags may be read by name through `isWorkflowToolExplicitlyEnabled`; check before removing them. Each flag is generated
from `features.yaml`, so the cut starts there. In the engine: `FICHERO_STREAM_ELEMENTWISE`
(`workflows/builder.py:427-437`, off since 2026-08-12, set only by tests; the spec's migration step 5 says "per-page
streaming on and its flag deleted") and `FICHERO_EMBEDDINGS_INT8` (`db/embeddings.py:1310-1313`, set nowhere, guarding
four quantise blocks and two stored columns). `FICHERO_CHAT_TOOLS` is always on in the app and keeps the single-shot
RAG path as its off branch (`api/routes/system/chat.py:612-622`, `:970`).

**Shims (row 23).** `code-org.folders.python-no-shim-modules` is tagged [OK] and says "A moved module leaves nothing
behind". Seven modules have exactly that shape today: `workflows/brief_tool.py`, `check_tool.py`, `jail.py`,
`land_tool.py`, `policy_hook.py`, `start_tool.py` (2026-11-01) and `citations/renderer.py`
(`from fichero_server.knowledge.renderer import *`, one route caller). `check_file_placement` judges only files a
batch adds, so the tree's own seven are not seen.

**Migrations that ran long ago (row 24).** The app runs eight at every launch: the `fichero.engine.host` to
`fichero.server.host` key rename (defined in 3 files, read with a fallback in 4; #4227), library paths re-keyed to NFC
(`Models/LibraryManager+Persistence.swift:54-101`; #3076), the multi-user migration (`Models/MultiuserMigration.swift`;
#5914), provider keys copied out of the engine's keychain service (`Services/ProviderKeyStore.swift:144-225`), a purge
of a retired sidebar key at every `SidebarView.init` (`Models/SidebarState.swift:99-119`; #4104), a decode-only legacy
workspace shape (`Views/Shell/WindowLayout/WindowWorkspace.swift:65-116`; #4685), a second first-run key, and three
legacy aliases. `Services/ImageEditingService.swift:21` cites a "0.0.x no-migration rule". In the engine,
`MigrationRunner.migrate_legacy_notes_to_annotations` (`db/migrations/runner.py:1335`, 153 lines) and
`backfill_renditions_from_metadata` (`:351`, 139 lines) are reached only by tests; `runner.py:4` says "Run via: …
scripts/migrate_*.py" and no such script exists. No document says when a migration may be dropped.

**Old views kept after a redesign (rows 1 and 4).** `scripts/check_dead_files.py` waives
`WorkflowExecutionView.swift` (338 lines; the Activity pane replaced it, #2546), `WorkflowChainListView.swift` and its
four parts (190 + 311), `ScrollWheelZoom.swift` (89) and `SimpleWorkflowView.swift` (58). They were deleted on
2026-11-15 (`3676fea0fe`) and restored the same day (`1a275734c1`) because the ruling of 2026-11-14 named six other
types. `EntityDetailView` (8 files) is built nowhere;
`Views/Library/ViewModes/Graph/Ontology/Claim/ClaimSummaryCardView.swift:27` already calls it "unreachable — #4828".
`Models/NavigationHistoryManager.swift` (50 lines) was replaced three days after it landed by `NavigationHistoryModel`
(`Models/AppNavigationHistory.swift:88`, 2026-05-28, #1261) and only its test uses it.

**Adapters with one caller.** `Services/SearchService.swift:177` `searchCompatible` ("Backward Compatibility Methods",
one caller); `llm/__init__.py:4016-4020` `_langchain_timeout_budget` ("Backwards-compat shim", no call);
`workflows/__init__.py:39-102`, a lazy re-export table whose own comment says "Nothing outside this package imports
the re-exported names"; `api/routes/ingest/image_editing.py:486`, about 89 lines after a `return`, "kept below
temporarily for source compatibility".

**Compiled out (row 31).** `fichero/fichero-api-client/Sources/FicheroAPIClient/InMemory/` (6 files, 723 lines) is
inside `#if os(macOS) && FICHERO_INMEMORY`, and `Package.swift:6` sets `inMemoryTransport = false`. Five test files
(1,186 lines) are inside the same condition and never compile. A comment says the code is "kept, not deleted" (#5271).

**Built and never wired in (row 16).** `llm/apple_translation.py` (183) and `llm/apple_guided_schemas.py` (158), both
2026-09-04 and untouched since; `training/bakeoff_lines.py` (243), `training/one_trainer.py` (70),
`training/tune_places.py` (78), `training/resumable.py` (64) and `execution/ghg.py` (28), all under seven weeks old.
Only their own tests import them. In the app, `Views/Sharing/AgentConsent/` waits for an engine layer "that will call
`AgentConsentStore.requestConsent` later". These are unfinished work; whether each is finished or dropped is a product
call.

## 3. Rewrites

**Engine helpers (row 11).** The real families, read on every copy:

| Helper | Copies | Saved |
|---|---|---:|
| `_normalise_format`, `_extension_for_format`, `_save_image` in the image tools (`workflows/tools/enhance_images.py:66`, `fuzzy_clean_images.py:59`, `recombine_segments.py:64`, `rotate_images.py:63`, `segment_images.py:73`, `split_images.py:67`, `prepare_images.py:64`, `contrast_images.py:49`, `remove_background_images.py:67`) | 9, 7 and 7 | about 150 |
| The vision tool body: read 12 inputs, call `process_vision(...)` with the same 20 arguments (`workflows/tools/quality.py:123-163`, `safety.py`, `scene.py`, `style.py`, `diagram.py`, `objects.py` and five more) | 11 (6 read) | about 250 |
| Four claim-queue routes of about 55 lines (`api/routes/claim/curation.py:1166`, `:1223`, `:1280`, `:1333`) | 4 | about 150 |
| Undo inverses with only the action name changed (`api/routes/document/annotations.py:786`, `document/notes.py:571`, `search/core.py:2278`, `system/agent_memory.py:254`, `system/chat.py:1744`, `workflow/workflows.py:1760` and others) | 17 | about 130 |
| `_resolve_action_ctx` (`api/routes/citation/citations.py:40` and 8 other route modules; 56 call sites) | 9 | about 105 |
| AppleScript record and date parsers (`integrations/bookends.py:337`, `devonthink.py:316`, `tinderbox.py:510`) | 3 | about 90 |
| The embedding row (`db/embeddings.py:813-842`, `:1528-1557`, `:1630-1664`; `db/__init__.py:6476-6505`) | 4 | about 85 |
| The save tail of a media tool (`workflows/tools/audio_base.py:325-379`, `video_base.py:324-381`) | 2 | about 60 |
| `_descendant_doc_ids` (`workflows/tools/kg_persist_finalize.py:57`, `merge_dedup_only.py:67`, `cleanup.py:759`, `api/routes/claim/claims.py:1135`, `export_service.py:1945`) | 5 | about 55 |
| `_new_id` (`uuid4().hex`; `models/__init__.py:159` and 21 other files) | 22 | about 48 |
| Run-step response models that mirror the dataclasses (`api/routes/workflow_execution/threads.py:191-242`, `workflows/run_steps.py:90-144`) | 2 | about 45 |
| Repeats inside one file (`workflows/tools/summarize.py` three times, `db/__init__.py:1940` with `:2162`, `api/routes/ai/model_comparison.py:461` with `:493`, `api/routes/ai/providers.py:135` with `:171`) | 4 files | about 130 |
| Eleven small helpers with 2 to 5 copies each: `_sha256`, `_sha`, `_safe_isoformat`, `_dehyphenate`, `_fold`, `_now`, `_project_must_agree`, `request_cancel`, `_why_step_aside`, `_resolve_required`, `_merge_unique_by_id`; and `_detect_configured_worker_count` with `_signed_in_owner` in two auth route modules | 13 names | about 140 |

Two more, not sized: file-name cleaners with five different rules (`export_service.py:2247`, `sync_folder.py:786`,
`workflows/tools/export_documents.py:241`, `write_file.py:69`, `llm/language_coverage.py:521`); and page text read
around its one door (`api/routes/document/segment_readings.py:1900` `document_text` has 17 callers, against 157 direct
`.page_content` reads in 45 files). Identical SQL text in two files: 1 of 412 strings.

**App helpers and sibling views (row 18).** Exact duplicates between sibling views, about 700 lines: Inspector detail
views (`emptyState` 4 times, `errorBox` 3, `runMutation` 2), the KG Map and Timeline views (87 lines), the Claims and
Entities tables (60), Schedule and Trigger run history (about 75), three Summarize node configs (about 60), the
`EntityService` call-and-switch boilerplate (about 90) and the `ResearchService` loaders (about 100). Engine timestamp
parsing ("try fractional seconds, then plain") is written 13 times beside `LenientISO8601DateTranscoder` and
`parseEngineDate` (`Services/APIClient.swift:11-31`); `Views/Inspector/Source/Info/DocumentInspectorInfoTab+Workflow.swift:145`
records the bug each copy can get wrong on its own. One helper written several times: `engineWords(_:)` 8 times,
the loopback-host check 3 times (`AuthTokenMiddleware.swift:166-200`, `RemoteCertificatePinning.swift:485-520`,
`Services/EngineConfig.swift:366-397`), `normalized(_:)` 4, `clamp(_:)` 4, `formatInterval` 3, `costText` 6 with
different shapes.

**The same logic in Swift and Python.** Section 1.3.

## 4. Dead code

### 4.1 Swift files (rows 1 and 4)

All 58 files were read. The Xcode project uses file-system-synchronized groups, so every tracked `.swift` file is in a
target; none sits outside one. `scripts/check_dead_files.py` knows 8 of the 58.

No reference in app or tests (32 files, 4,878 lines; paths under `fichero/fichero/`):

| Lines | File | Note |
|---:|---|---|
| 347 | `Views/Library/Actions/ActionPickerView.swift` | built only by its own `#Preview` |
| 338 | `Views/Workflow/Execution/WorkflowExecutionView.swift` | own `#Preview` only; waived |
| 297 | `Services/EntityService+KnowledgeGraph.swift` | endpoint wrappers, no caller |
| 282 | `Services/EntityService+Claims.swift` | endpoint wrappers, no caller |
| 266 | `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Audit.swift` | extension of a view built nowhere |
| 259 | `Views/Inspector/Source/Info/DocumentInspectorInfoTab+Bibliography.swift` | `CitationsInspectorPane` replaced it |
| 251 | `Services/PerformanceService.swift` | one instance made at `Views/Shell/ContentView/ContentView.swift:702`; nothing reads it |
| 251 | `Views/Library/Actions/ActionLibraryView.swift` | own `#Preview` only |
| 225 | `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Metadata.swift` | |
| 222 | `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Claims.swift` | |
| 186 | `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Notes.swift` | |
| 141 | `Views/Inspector/Source/Info/DocumentInspectorInfoTab+BibliographyRow.swift` | |
| 138 | `Views/Sharing/AgentConsent/AgentConsentSheet.swift` | unfinished work, not a leftover: a product call |
| 133 | `Views/Library/Actions/ActionDetailView.swift` | |
| 130 | `Views/Inspector/Source/Info/DocumentInspectorInfoTab+Citations.swift` | |
| 127 | `Views/Workflow/Library/WorkflowChainListViewParts/ChainListContent.swift` | waived with its parent |
| 119 | `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Sections.swift` | |
| 116 | `Views/Workflow/Library/WorkflowChainListViewParts/NewChainSheet.swift` | waived with its parent |
| 115 | `Views/Inspector/Source/Info/DocumentInspectorInfoTab+ReferenceEditSheet.swift` | |
| 108 | `Views/Workflow/Nodes/WorkflowNodeCard.swift` | its one use is inside a dead property |
| 103 | `Views/Library/ViewModes/Graph/Ontology/Entity/EntityKindChartView.swift` | |
| 100 | `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+FilterChips.swift` | |
| 99 | `Services/IntegrationsService+AppSpecific.swift` | |
| 89 | `Views/Preview/ImageViewer/ScrollWheelZoom.swift` | waived |
| 77 | `Views/Workflow/Canvas/WorkflowEdgeView+Edges.swift` | |
| 69 | `Services/ActionLibraryService+ActionCreation.swift` | |
| 65 | `Views/Reader/Page/ReadingPaneView+Zoom.swift` | |
| 64 | `Views/Library/Actions/ActionRowView.swift` | |
| 58 | `Views/Workflow/Editor/SimpleWorkflowView.swift` | own `#Preview` only; waived |
| 39 | `Views/Workflow/Library/WorkflowChainListViewParts/ChainListRow.swift` | waived with its parent |
| 35 | `Views/Shell/ContentView/ContentView+KnowledgeSurface.swift` | |
| 29 | `Views/Workflow/Library/WorkflowChainListViewParts/ChainDetailSheet.swift` | waived with its parent |

Reached only by tests (26 files, 3,509 lines):

| Lines | File | Tests that name it |
|---:|---|---|
| 347 | `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView.swift` | `ClaimDisplayContractTests`, `ClaimSummaryCardTests`, `OwningLibraryScopeTests` |
| 289 | `Views/Library/ViewModes/Graph/Ontology/Claim/ContradictionTriageSheet.swift` | `KnowledgeGraphInspectorSectionTests`, `OwningLibraryScopeTests` |
| 288 | `Views/Library/ViewModes/Graph/Ontology/Entity/EntitySourceGroupsView.swift` | `EntitySourceGroupsLinkTests`, `OwningLibraryScopeTests` |
| 272 | `Services/IntegrationsService.swift` | `ServiceHostReconfigurationTests` |
| 225 | `Views/Library/ViewModes/Graph/Ontology/Claim/ClaimReviewQueueSheet.swift` | `ClaimStoreRoutingTests` |
| 206 | `Models/MCPServer.swift` | `MCPServerTests` |
| 190 | `Views/Workflow/Library/WorkflowChainListView.swift` | `WorkflowArchitectureBoundaryTests`; waived |
| 175 | `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Biography.swift` | `ClaimSummaryCardTests` |
| 171 | `Views/Inspector/Knowledge/EntityKindBlock.swift` | `KnowledgeGraphInspectorSectionTests` |
| 164 | `Views/Library/ViewModes/Graph/Ontology/Claim/HeuristicReviewSheet.swift` | `ClaimStoreRoutingTests`, `KnowledgeGraphInspectorSectionTests` |
| 151 | `Models/SegmentEditCommand.swift` | `SegmentEditCommandTests` |
| 134 | `Models/SegmentSelection.swift` | `SegmentEditCommandTests`, `SegmentSelectionTests` |
| 131 | `Services/IntegrationsServiceTypes.swift` | `IntegrationsServiceTypesTests` |
| 119 | `Views/Preview/PDFViewer/PDFThumbnailView.swift` | `PDFHandlingTests` |
| 89 | `Views/Preview/PDFViewer/PageImageGrid.swift` | `PageImageGridTests`; named in the ruling of 2026-11-14 |
| 77 | `Models/Representation.swift` | `RepresentationTests` |
| 76 | `Models/DragDropModel.swift` | `DragDropTests`; named in the ruling of 2026-11-14 |
| 63 | `Models/ActivityOneBar.swift` | `ActivityOneBarTests` |
| 61 | `Views/Activity/RunControls.swift` | `RunControlOutcomeTests`, `RunControlsReducerTests` |
| 57 | `Models/WorkflowSuggestionPolicy.swift` | `WorkflowSuggestionPolicyTests` |
| 56 | `Models/ReaderMark.swift` | `ReaderMarkTests` |
| 50 | `Models/NavigationHistoryManager.swift` | `NavigationHistoryManagerTests` |
| 41 | `Models/RunFailurePrompt.swift` | `RunFailureAlertTests` |
| 38 | `Models/CompareInLineEdit.swift` | `CompareInLineEditTests` |
| 23 | `Models/StatsResponse.swift` | `ResponseDTODecodingTests` |
| 16 | `Views/Inspector/Artifacts/CatalogueArtifactPreviews.swift` | `CatalogueArtifactPreviewsTests` |

### 4.2 Swift declarations (rows 2 and 6)

301 declarations outside the dead files have no reference in app or tests (3,177 lines: 164 functions, 78 properties,
23 structs, 17 constants, 12 type aliases, 7 enums). By folder: `Services` 132 (1,699 lines), `Models` 72 (428),
`Views/Shell` 32 (302), `Views/Inspector` 13 (151), `Views/Chat` 2 (139), `Views/Library` 17 (134), the rest 33 (324).
The largest: `ChatViewToolbar` (`Views/Chat/ChatViewToolbar.swift:10`, 96 lines), `ImageMarqueeOverlay`
(`Views/Preview/ImageEditor/ImageMarqueeOverlay.swift:9`, 86), `compareTool` and `compareVision`
(`Services/ModelComparisonService.swift:171`, `:131`), `workflowBarRunOverrides`
(`Views/Shell/ContentView/ContentView+WorkflowActions.swift:59`). The full list is appendix C.

280 more are named only by tests (3,307 lines; appendix D). `Services` 79 (982 lines) and `Models` 106 (893) hold most.
The largest: `EntityDigestView` (`Views/Inspector/Knowledge/EntityDigestView.swift:7`, 220 lines, 5 test files) and
`PairingCardView` (`Views/Settings/Sharing/Pairing/PairingCardView.swift:65`, 178). Some are pure decision functions
written so a test can reach them; each is read before it goes.

Not counted: 133 flagged candidates (2,366 lines: possible framework callbacks, names in a scripting definition or an
app string) and preview scaffolding (6 files, 779 lines, compiled into Release too).

### 4.3 Python modules and symbols (rows 3, 5, 15, 16)

An import graph over all 4,082 Python files (relative imports resolved; a dotted name or `pkg/mod.py` path in any
string counts as an import; roots are the three entry points, every non-test importer outside the packages, and every
module named in a Swift, shell, TOML, YAML or JSON file) reaches 816 of 840 modules. The 24 it does not reach:

| Module (under `fichero-server/src/fichero_server/`) | Lines | Class | Evidence |
|---|---:|---|---|
| `workflows/executor.py` | 806 | dead; test-only | section 1.1 |
| `core/logging.py` | 510 | dead; no reference | section 1.1 |
| `workflows/state.py` | 497 | dead; no reference | carries its own `test_state_management()` under `if __name__ == "__main__"` (`:489`) |
| `knowledge/graph_reasoning.py` | 455 | dead; test-only | section 1.1 |
| `knowledge/probabilistic_scorer.py` | 160 | dead; test-only | `kg/kg-confidence-and-provenance.md:200` says it "is called by nothing ... retired or replaced by the fitted matcher" |
| `verification_targets.py` | 128 | dead; test-only | written for a shell gate no script names; its table still names `fichero_server/db.py`, which no longer exists |
| `fichero_cli/commands/__init__.py` | 0 | dead | an empty package with no other file |
| `media/image_prep_samples.py` | 55 | candidate | a hand-run tool nothing calls; `code-org.dead.no-unused-python` already names it |
| 7 unwired modules | 824 | unfinished | section 2 |
| 5 shims under `workflows/` | 50 | shim | section 2 |
| `security/authz_kinds.py`, `media/image_op_matrix.py`, `workflows/preset_manifest.py`, `resources/default_workflows/__init__.py` | 329 | live | guard data, a hand-run `--regen` tool and a package marker |

Tests that go with the dead modules: `tests/unit/workflows/test_workflow_executor.py` (1,181),
`tests/unit/kg/test_graph_reasoning.py` (460), `tests/unit/kg/test_probabilistic_scorer.py` (202),
`tests/unit/core/test_verification_targets.py` (64), one test each in `test_chaining.py` and
`test_workflow_code_bugs.py`, and one import in `test_kg_untested_symbols.py:37`.

Symbols: of 15,353 definitions, 1,837 are registered by decorator (routes 1,020, actions 463, commands 122, tools 102,
validators 88) and are left out. 97 have no reference anywhere (936 lines; appendix A) and 191 are named only in tests
(3,991 lines; appendix B). Where they cluster: `fichero_cli/client.py` (23 wrapper methods no command calls),
`db/__init__.py` (12), `models/__init__.py` (12), `llm/__init__.py` (8, 268 lines), `media/ocr_geometry.py` (8, 224),
`workflows/workflow_store.py` (7, 166), `db/migrations/runner.py` (4, 304). The tests-only bucket holds old helpers a
newer path replaced (`_extract_claims_for_entity`, `chat_batch`, `vision_batch`, three cloud OCR parsers), one-off
migrations, and test hooks kept on purpose (`clear_transformers_pipelines`, `invalidate_graph_cache`); the last kind
stays. The count is a floor: there is no transitive pass, and nested functions are not scanned.

`vulture` at 80 in source: 3 unreachable sites (`api/routes/ingest/image_editing.py:486`, about 89 lines;
`llm/__init__.py:4331`; `llm/orchestration_policy.py:334`) and 16 unused parameters, of which 5 can be dropped
(`api/main.py:468` `apple_provider_id`, `execution/jobs.py:2814` `found_at`, `importers/derivatives.py:1273`
`cancel_pending`, `transfer/copy.py:79` `key_prefix`, `workflows/tools/text_reflow.py:84` `preserve_indentation`).
Unused imports in source: 0. In tests: 249 hits, counted only.

The static blind spots, so a later reader knows what the graph cannot see: `runpy.run_module` on a whitelisted name
(`__main__.py:361`); `import_module` over `_KIND_MODULES` (`execution/jobs.py:447`); lazy re-export tables in
`workflows/__init__.py`, `loaders/__init__.py` and `integrations/__init__.py`; modules loaded from a function's own
`__module__` (`db/embed_process.py:385`, `workflows/tools/apple_vision_worker.py:66`); `module:function` from a
command-line argument (`training/one_trainer.py:56`); files shipped by path (`training/hf_jobs.py:22-23`,
`remote_read/ssh_prompts.py:25`, `remote_read/package.py:38`). Deleting an engine module also means regenerating
`FicheroEngineEmbedInputs.xcfilelist` with `scripts/regen_engine_embed_filelist.py`.

### 4.4 Tests of deleted behaviour

- Python: 0 tests import a module or symbol that no longer exists. 9 unconditional `skip` or `xfail` sites in 8 files
  each mark an open bug; one is an empty skipped class (`tests/unit/llm/test_research_ssrf_security.py:489`,
  `TestSSRFDNSRebinding`). 38 files whose docstring says something was removed are guards that it stays gone.
- Swift: no wholly skipped file. One empty test file (`fichero/Tests/Unit/general/Models/InspectorPathTests.swift`,
  one blank line since `6418017514`, 2026-09-27). 4 tests begin with an unconditional `XCTSkip`
  (`ContentViewRestoredSelectionTests.swift:62`, `DocumentStoreAndSidebarTypesTests.swift:112`,
  `FeatureManagerTests.swift:33`, `WorkflowInspectorPaletteGateTests.swift:65`). 3 source-scan tests name a file that
  does not exist, on purpose. 84 negative source assertions in 43 files name an identifier that appears nowhere in app
  source any more; they guard against code coming back and were not read one by one.

### 4.5 Assets and strings

7 of 22 asset sets are named in no Swift file: `Providers/Azure`, `Bedrock`, `Cohere`, `Fireworks`, `HuggingFace`,
`Perplexity`, `TogetherAI`. The engine names all seven (`llm/providers.py`, `logo_asset=`), but the app picks logos
from a fixed table of the other 12 (`Views/Shell/Toolbar/ModelChipToolbarItem.swift:340-352`) and never renders the
served field. That is row 19's pattern again: the fix that removes the table also uses the seven. The app has no
`Localizable.xcstrings`, `.strings` file or `.lproj` folder, so there is no unused string to report.
`project.pbxproj` carries 3 stale file references (`InstallToolsWindow.swift`, `FicheroUICapture.swift`,
`AppleScriptRunCommands.swift`) that no build phase uses.

## 5. Generated code and contract drift

The Swift client is generated at build time from the OpenAPI document, so no generated Swift is checked in and none
can outlive its route. The CLI and MCP surfaces are generated into `fichero-cli/src/fichero_cli/openapi_surface_generated.py`
and `fichero-mcp/src/fichero_mcp/openapi_tools_generated.py`: by text match 1,015 of 1,021 operations are in each (the misses are three
streams, a binary upload, a health check and two diagnostics); `check_endpoint_coverage_matrix.py`, which reads the
generator's own table, counts 3 absent from the CLI as a freshness signal. No generated command or tool names a route that is gone.

Drift is the other way: routes that exist and that no hand-written code calls.

- 306 operations are never named by the app (the generated method name and the path both absent from app code). The
  existing guard counts 312 and lists each with a reason in `scripts/check_endpoint_coverage_matrix_known_gaps.json`;
  111 of its 315 reasons read "no Swift call for the … family".
- 260 of them are named by no hand-written CLI, MCP, web or script code either. The generated command and tool are
  their only callers. 188 are plain routes (4,188 handler lines), 66 wrap an action (948), 6 did not resolve to one
  handler.
- 13 route modules have no hand-written caller for any route (4,234 lines): `api/routes/workflow/orchestration.py`
  (10 routes, 524 lines, 2026-04-11), `search/explain.py` (4, 540, 2026-04-11), `document/georeference.py` (4, 462),
  `library/links.py` (6, 454, 2026-06-24), `document/folders.py` (5, 439), `system/migrations.py` (6, 435,
  2026-04-11), `system/agent_memory.py` (5, 388, 2026-06-12), `system/projects.py` (4, 298, 2026-05-11),
  `document/campaigns.py` (3, 234), `workflow_execution/cache.py` (4, 147), `kg/comments.py` (1, 140),
  `workers.py` (3, 113), `mcp/tools.py` (1, 60).
- For 20 route families, one generated method name each was looked up with `git log -S` under `fichero/fichero`: the
  app never called 19 of them in its whole history; the twentieth (`GET /api/find-documents/runs/{job_id}`) appears in
  two commits of 2026-10-11 and is gone today. The tasks, migrations and orchestration route modules date from
  2026-04-11.
- 689 of 1,021 operations are named by no spec (`check_endpoint_coverage_matrix.py`).
- One operation is marked deprecated: `POST /api/kg/sparql` (`api/routes/kg/sparql.py:231-246`), still called by
  `fichero-cli/src/fichero_cli/__main__.py:4516`.

The engine modules behind the 188 plain routes were not sized: a route's handler lines are counted, and what each
handler alone keeps alive is not. The operations by route module are appendix E.

A route kept "only for an old client" would be a route the app stopped calling. `git log -S` found one of that kind among the 20 checked
(find-documents run status). The rest were never called: they are engine-first work whose
app side was not built, which `code-org.dead.no-unused-python` does not count as dead because a generated command
reaches them. Whether that reading is the wanted one is question 1.

## Found on the way (bugs, not removals)

These change behaviour, so they are issues of their own and never part of a removal batch.

- `fichero/fichero/FicheroApp.swift:445` tests `#if !APP_STORE`; the flag the project defines is `FICHERO_APP_STORE`
  (`project.pbxproj:2482`, used at 20 other sites). "Check for Updates…" stays in the App Store build's menu.
- A saved schedule does not fire after a relaunch until a request reaches `/api/schedules` (section 1.1).
- An unknown run state reads as "completed" in one of the eleven Swift parsers; a served `docx` file type becomes nil;
  "Into what" has three defaults (section 1.3).
- The SSRF guard differs by door (section 1.1).
- Three schema migrations run twice at every open (section 1.1).

## Questions for the owner

Only where no spec names the path that stays.

1. **Does a generated CLI command or MCP tool count as a route's caller?** If yes, the 260 operations with no
   hand-written caller are the agent surface and stay, and the 66 action-wrapper routes are that surface's typed doors.
   If no, each needs an app caller, a hand-written command, a spec line or a removal date. Either way: for an action
   the app can reach both by typed route and by name, which door does the app use?
2. May the eight waived dead view files go (`WorkflowExecutionView`, `WorkflowChainListView` and its four parts,
   `ScrollWheelZoom`, `SimpleWorkflowView`; 986 lines), with `NavigationHistoryManager`, `DragDropModel` and
   `PageImageGrid`?
3. Is the legacy canvas "revert path" still wanted? No control reaches it today.
4. Schedules and file triggers: keep as a feature (start at engine start, send through the job queue), or retire with
   the Automation menu?
5. Should the "OpenAPI models only" guard of the June reform plan be built, with today's mirror types as its baseline?
6. Does "one route, one tool" hold for CLI commands as it does for MCP tools?
7. The seven unwired engine modules and the agent-consent sheet: finish or drop, one answer each.
8. Should macOS and iOS coordinators share one body by rule?
9. Does the entity-curation audit undo retire into the action registry's undo, as `mutations.py` is ruled to?
10. Which launch-time migrations and legacy keys can go, and when may an engine migration be dropped (a version stamp,
    or idempotent forever)?
11. `FICHERO_STREAM_ELEMENTWISE`: flip on and delete, or delete with its branch? `FICHERO_EMBEDDINGS_INT8`: drop with
    its two columns?
12. Does the engine's dev-worker door (`/api/workers`) go now that the builder is its own package?
13. Are the route copy's two extra SSRF refusals wanted on every door?
14. Does `ClaimFocusState` fold into `KGFocusState`?
15. Does the compiled-out in-memory transport (#5271) stay?

## Issues to file

The manager files them. One issue per row; "rows" are the ranked table's.

| # | Title | Rows | Needs an answer first |
|---:|---|---|---|
| 1 | Dead Swift files and declarations out: 32 files and 301 declarations nothing references | 1, 2 | Q2 for 7 files |
| 2 | Dead engine modules out: seven modules, four test files | 3 | no |
| 3 | Dead engine symbols out: 97 with no reference, 3 unreachable sites, 5 unused parameters | 15, 32 | no |
| 4 | Code only tests reach, app: 26 files and 280 declarations, each read, deleted with its test or recorded as a seam | 4, 6 | no |
| 5 | Code only tests reach, engine: 191 symbols, each read, deleted with its test or recorded as a seam | 5 | no |
| 6 | The dead-code guards see declarations and tests-only code, not only files (`code-org.dead.*` lines of this review) | — | no |
| 7 | Routes no hand-written code calls: 260 operations, 13 whole modules | 7, 22 | Q1 |
| 8 | Legacy canvas renderers and their two flags | 8 | Q3 |
| 9 | Dead scheduler and file-watcher start-up code; a saved schedule fires after a relaunch (bug) | 9 | Q4 for the family |
| 10 | A chain is a workflow: fold `execution/chaining.py` (#4949 exists; raise it) | 10 | no |
| 11 | Engine helpers written several times: 26 families | 11 | no |
| 12 | App duplicates: sibling views, timestamp parsing, repeated helpers | 18 | no |
| 13 | Mirror types beside generated types: the dead and doubled converters now, a guard with a baseline | 12 | Q5 for the guard |
| 14 | Hand-written CLI client methods with no caller (29) | 13 | Q6 for the other 81 |
| 15 | `/api/tasks` status and list routes retire into `/api/activity/jobs` | 14 | no |
| 16 | Engine tables copied into Swift: 17 sites, the four drifts first | 19 | no |
| 17 | The second Hugging Face catalogue goes; `ModelPicker` goes | 20, 26 | no |
| 18 | Shims out, both trees; `code-org.folders.python-no-shim-modules` judged on the whole tree | 23 | no |
| 19 | Flags with no reader or no second value | 25 | Q11 for the two engine flags |
| 20 | Three undo logs to one | 21 | Q9 |
| 21 | One SSRF guard | 28 | Q13 |
| 22 | Migrations: what runs at launch and at open, and when it may stop | 24 | Q10 |
| 23 | The engine's dev-worker door and the seven test files that test builder code under engine names | 27 | Q12 |
| 24 | macOS and iOS coordinator twins share one body | 17 | Q8 |
| 25 | Unwired modules: finish or drop | 16 | Q7 |
| 26 | Bugs found on the way: the `APP_STORE` flag name, the unknown run state, `docx`, "Into what" defaults, migrations run twice | — | no |
| 27 | The monthly rerun: land the scan scripts and the numbers table (#7174) | — | no |

## Build order

Each batch removes about 300 to 800 source lines and changes no behaviour. A batch that would change what a person
sees is not in this list; it is a fix with its own issue. Every batch is proved by the same four things plus its own
tests: the contract is byte-identical (`scripts/check_openapi_route_set_current.py`,
`fichero-server/tests/contracts/`), the app builds, the package's unit tests pass before and after, and the dead-code
guard's baseline falls and never rises (`scripts/check_dead_files.py`). An engine module deletion also regenerates the
engine file list (`scripts/regen_engine_embed_filelist.py`).

### Stage 0: the guards, so the count cannot rise while it is lowered

- **0.1 Tests-only and declaration counts.** `check_dead_files.py` counts a reference from `fichero/Tests` separately
  (already owed by `code-org.dead.test-only-code`), and the 50 dead files it does not know enter its baseline. Proof:
  `fichero-server/tests/unit/scripts/test_check_dead_files.py`.
- **0.2 `check_vulture_ratchet`** (already owed by `code-org.dead.no-unused-python`) at confidence 80, baseline 19,
  plus the reference-count scan of this review as a nightly report with the baselines of "The numbers".
- **0.3 The monthly scan as one command** (last section).

### Stage 1: no caller anywhere (issues 1, 2, 3)

| Batch | What goes | Source lines | Test lines | Tests that prove nothing a person sees changed |
|---|---|---:|---:|---|
| 1.1 | `core/logging.py`, `verification_targets.py`, the empty `fichero_cli/commands/`, the 3 unreachable sites | about 730 | 64 | `fichero-server/tests/unit/core/`, `tests/perf/test_engine_cold_start_perf.py`, `tests/unit/api/test_routes_image_editing.py` |
| 1.2 | `workflows/state.py`, the dead scheduler and file-watcher start-up code, the five `Database._migrate_*` delegates | about 580 | 0 | `tests/unit/workflows/`, `tests/unit/api/test_routes_schedules.py`, `tests/unit/db/` |
| 1.3 | `workflows/executor.py` with `test_workflow_executor.py` and two single tests (one commit: the test file imports the module) | 806 | about 1,200 | `tests/unit/jobs/` (119 files), `tests/unit/api/test_routes_chains.py` |
| 1.4 | `knowledge/graph_reasoning.py`, `knowledge/probabilistic_scorer.py` with their two test files | 615 | 662 | `tests/unit/kg/` graph route tests |
| 1.5 | Engine symbols with no reference: `workflows/`, `knowledge/`, `formats/`, `fichero_cli/` (45 symbols) | about 530 | 0 | each package's unit tests; `fichero-cli/tests/` |
| 1.6 | Engine symbols with no reference: `api/`, `llm/`, `models/`, `db/` and the rest (52 symbols); 5 unused parameters | about 410 | 0 | `tests/unit/api/`, `tests/unit/llm/`, `tests/unit/models/`, `tests/unit/db/` |
| 1.7 | Action library views: `ActionPickerView`, `ActionLibraryView`, `ActionDetailView`, `ActionRowView`, `ActionLibraryService+ActionCreation` | 864 | 0 | `ActionStoreTests`, `ActionLibraryServiceTests`, `ActionInvokeServiceTests` |
| 1.8 | Bibliography and citation panels: the four `DocumentInspectorInfoTab+…` files | 645 | 0 | `KnowledgeGraphInspectorSectionTests`; the Inspector layout tests |
| 1.9 | `EntityService+KnowledgeGraph.swift`, `EntityService+Claims.swift` | 579 | 0 | `ClaimStoreRoutingTests`, `KnowledgeGraphInspectorSectionTests` |
| 1.10 | `PerformanceService` (and its two mount lines), `IntegrationsService+AppSpecific`, `ReadingPaneView+Zoom`, `ContentView+KnowledgeSurface`, `WorkflowNodeCard` with the dead property that builds it, `WorkflowEdgeView+Edges` | about 660 | 0 | `ReaderPageActivationTests`, `WorkflowArchitectureBoundaryTests` |
| 1.11 | `EntityDetailView+Audit`, `+Metadata`, `+FilterChips` | 591 | 0 | `ClaimSummaryCardTests`, `ClaimDisplayContractTests` |
| 1.12 | `EntityDetailView+Claims`, `+Notes`, `+Sections`, `EntityKindChartView` | 630 | 0 | the same two |
| 1.13 to 1.15 | Dead declarations in `Services/` (132, 1,699 lines), three batches by service | about 570 each | 0 | the service's own tests: `ActivityServiceTests`, `BatchStoreTests`, `ImportServiceTests`, `APIClientTests` |
| 1.16 | Dead declarations in `Models/`, `App/` and the client package (80), with the 15 flag accessors nobody reads cut from `features.yaml` | about 450 | 0 | `FeatureManagerTests`, `FeatureTierFailClosedTests`, `FeatureManagerToolAllowlistTests` |
| 1.17 | Dead declarations in `Views/` (89) | about 1,010, in two commits | 0 | the feature folder's tests; `AdaptiveShellPolicyTests` |
| 1.18 | The empty test file, the empty skipped test class, the 3 stale project references (through `scripts/remove-swift-file.rb`, never a hand edit) | under 50 | 11 | the test plans still list every test (`check_test_plans_runnable`) |

After Q2: the eight waived files (986 lines) as one more batch, with `WorkflowArchitectureBoundaryTests` trimmed by
one line. `AgentConsentSheet.swift` (138 lines) is in no batch: it waits on Q7.

### Stage 2: only tests reach it (issues 4, 5)

Each symbol is read first. A test seam kept on purpose gets a one-line waiver that names its reason
(`code-org.dead.waiver`); everything else goes with its test in the same commit.

| Batch | What goes | Source lines | Tests that go | Tests that prove nothing changed |
|---|---|---:|---|---|
| 2.1 | `EntityDetailView`, `+Biography`, `EntitySourceGroupsView` | 810 | `EntitySourceGroupsLinkTests`; the lines of `ClaimSummaryCardTests`, `ClaimDisplayContractTests` and `OwningLibraryScopeTests` that name them | `KnowledgeGraphInspectorSectionTests` |
| 2.2 | `ContradictionTriageSheet`, `ClaimReviewQueueSheet`, `HeuristicReviewSheet`, `EntityKindBlock` | 849 | the lines of `ClaimStoreRoutingTests` and `KnowledgeGraphInspectorSectionTests` that name them | `KGFocusStateTests`, `ClaimSourceLandingTests` |
| 2.3 | `IntegrationsService`, `IntegrationsServiceTypes`, `MCPServer` | 609 | `IntegrationsServiceTypesTests`, `MCPServerTests`; one case of `ServiceHostReconfigurationTests` | `ServiceHostReconfigurationTests` (the other services) |
| 2.4 | The small test-only models: `SegmentEditCommand`, `SegmentSelection`, `Representation`, `DragDropModel`, `ReaderMark`, `NavigationHistoryManager`, `WorkflowSuggestionPolicy`, `RunFailurePrompt`, `CompareInLineEdit`, `StatsResponse`, `ActivityOneBar`, `RunControls`; `PDFThumbnailView`, `PageImageGrid`, `CatalogueArtifactPreviews` | about 1,050, in two commits | the 15 test files named for them | `SegmentsFilterTests`, `ActivityStateWordsTests`, `PDFHandlingTests` (its other cases) |
| 2.5 to 2.10 | The 280 test-only declarations by folder: `Services` (982 lines, two batches), `Models` with `App` and the client (938, two), `Views` (1,387, two) | about 550 each | the cases that name them | the folder's remaining tests |
| 2.11 to 2.17 | The 191 engine symbols by package: `workflows` (1,063 lines, two batches), `db` (535), `llm` (402), `media` and `models` (548), `knowledge`, `remote_read`, `actions`, `api`, `loaders` (775), the rest (668) | about 570 each | the cases that name them; 216 test files name at least one | the package's remaining tests |

### Stage 3: two paths for one job

One step per issue, in this order: the ones a spec already decides first, then the ones that wait for an answer. Each
is cut into batches of 300 to 800 lines by the worker who takes it; the proof named here is the one that must not
change.

| Step | What | Waits for | Proof nothing a person sees changed |
|---|---|---|---|
| 3.1 | Engine helper families, one family per commit (issue 11) | — | the package's unit tests; `tests/contracts/openapi.json` unchanged; the undo coverage guard for the inverses |
| 3.2 | App sibling-view duplicates, timestamp parsing onto `parseEngineDate`, repeated helpers (issue 12) | — | `APIClientTests`, `ActivityServiceTests`, `ChainServiceMigrationTests`, `AutomationVerbsMenuTests` |
| 3.3 | Dead and doubled converters (issue 13) | — | `DocumentModelTests`, `ImportServiceTests`, `BatchStoreTests` |
| 3.4 | Shims: repoint the 30 `ActionsService` callers, the 3 `AutomationAPIService` callers, the `citations/renderer` caller and the seven engine test files, then delete (issue 18) | — | `ActionStoreTests`, `AutomationVerbsMenuTests`; `tests/unit/workflows/test_check_tool.py` under its new import |
| 3.5 | `ModelPicker` and the second catalogue (issue 17) | — | `NodeModelListParityTests`, `AISettingsPlacementTests` |
| 3.6 | The 29 uncalled CLI client methods (issue 14) | — | `fichero-cli/tests/`, `fichero-mcp/tests/test_mcp_generated.py` |
| 3.7 | `/api/tasks` status and list routes (issue 15): a contract change, so it lands with the generated surfaces regenerated | — | `tests/unit/jobs/test_tasks_on_the_lane.py`, `tests/unit/models/test_background_tasks.py` |
| 3.8 | Engine tables in Swift, one table per commit; the four drifts are fixes filed apart (issue 16) | — | `ActivityStateWordsTests`, `RunTraceStepStatusTests`, `RecipeSetupStoreTests`, `LooveCoverageCatalogTests`, `EmbeddingModelChoiceTests` |
| 3.9 | Chains into workflows (issue 10) | — | `tests/unit/api/test_routes_chains.py`; the spec's pin: each entry point "produces the same job tree for the same workflow" |
| 3.10 | Legacy canvas renderers (issue 8) | Q3 | `Canvas2DProjectionTests`, `Canvas3DCameraProjectionTests`, `CanvasBoardTests`, `CanvasCardFacesTests`, `CanvasArrangementTests` |
| 3.11 | Routes with no hand-written caller, one route module per commit (issue 7) | Q1 | the contract diff lists exactly the removed operations; generated surfaces regenerated |
| 3.12 | Undo logs (issue 20), the SSRF guard (21), migrations (22), the dev-worker door (23), platform twins (24), unwired modules (25), engine flags (19) | Q9, Q13, Q10, Q12, Q8, Q7, Q11 | `tests/unit/kg/test_mutations.py`; `tests/unit/security/test_url_security.py`; `tests/unit/db/`; `DocumentKGPaneRouteTests`, `WebContentProcessRecoveryTests` |

## How to rerun this review each month

The review is listed in the experiments ledger (#7174) as recurring. One run takes about 90 minutes of a worker on a
loaded machine; most of it is reading samples.

1. **Read at one commit** and write it at the top of the new report (`reviews/<date>-duplicate-and-dead-code.md`).
2. **Run the existing guards and copy their counts:** `python3 scripts/check_dead_files.py --list`,
   `python3 scripts/check_endpoint_coverage_matrix.py`, `python3 scripts/check_duplicate_paths.py`.
3. **Python, `vulture`:** `python3 -m vulture fichero-server/src fichero-server/tests --min-confidence 80`, and the
   same for `fichero-cli` and `fichero-mcp`. Do not use the confidence-60 list: 0 of 25 sampled were dead.
4. **Python, reference count:** parse every tracked `.py` with `ast`; collect every `Name`, `Attribute`, alias and
   non-docstring string from non-test files, plus the text of Swift, shell, TOML, YAML and JSON files; a definition
   whose name is in none of them is "no reference", and one that is only in test files is "tests only". Leave out
   decorator-registered definitions and dunders. Build the import graph the same way for modules.
5. **Swift, reference count:** tokenise every tracked `.swift` file (strip comments and string literals, keep
   interpolation code), record each declaration with its extent, count references outside the declaration's own body,
   and repeat until no new dead declaration appears. Count references from `fichero/Tests` apart. When `periphery` is
   on the nightly runner (`code-org.dead.no-unused-files-swift`), use its count instead and keep this scan as the
   cross-check.
6. **Contract:** for each operation in `docs/contributor_manual/api-reference/openapi.json`, look for the generated
   Swift method name (the operation id in lower camel case) and the path in app code, and for the path or operation id
   in hand-written CLI, MCP, web and script code.
7. **Duplicates:** hash each function body with comments and whitespace removed (exact), and again with identifiers
   and literals blanked (shape); report clusters of 8 or more lines across files. Read the first 30 of each and write
   down how many were real.
8. **jcodemunch:** `find_dead_code` (file level, engine only; Swift output is unusable), `get_dead_code_v2` with
   `file_pattern` set to the engine source, `find_similar_symbols` (useful only after `embed_repo` has run).
9. **Sample before believing:** at least 20 rows of every list, read by hand; write "N of M were real" beside each
   tool, as in the first table here.
10. **Fill "The numbers" table with last month's column beside this month's.** A count that rose names the batch that
    raised it (`git log --since` on the files).

Steps 4 to 7 were one-off scripts in the worker's scratch folder this time and are not in the repository. Issue 27
lands them as one command, `scripts/review_dead_code.py --numbers`, so steps 4 to 7 become one line and the nightly can
print the table. Until then the method above is enough to rebuild them: the Python scan is about 300 lines, the Swift
scan about 400, the contract scan about 90.

## Appendices

### A. Python symbols with no reference anywhere (97, 936 lines)

Paths are under `fichero-server/src/fichero_server/` unless they start with `fichero_cli/`. Each entry is `name:line (lines)`.

- `workflows/tools/llm_base.py`: `extract_base_config`:328 (22), `LLMResult`:1158 (11), `create_error_result`:1171 (26), `validate_inputs`:1199 (27)
- `workflows/tools/extract_all.py`: `_extract_entities_only`:522 (29), `_retry_thin_extraction_with_large`:1582 (53)
- `knowledge/pykeen_inference.py`: `PyKEENInference.predict_links`:325 (68)
- `fichero_cli/client.py`: `FicheroClient.ingest_status`:1235 (5), `FicheroClient.train_kraken`:1241 (3), `FicheroClient.train_vision_lora`:1245 (3), `FicheroClient.train_kraken_here`:1249 (3), `FicheroClient.training_status`:1253 (3), `FicheroClient.cancel_training`:1257 (3), `FicheroClient.pause_background_work`:1266 (3), `FicheroClient.check_run`:1282 (3), `FicheroClient.check_status`:1286 (3), `FicheroClient.cancel_check`:1290 (3), `FicheroClient.check_verdicts`:1294 (3), `FicheroClient.reasons_status`:1302 (3), `FicheroClient.reasons_ab_status`:1314 (3), `FicheroClient.read_at_scale`:1318 (3), `FicheroClient.reading_status`:1322 (3), `FicheroClient.resend_failed_shards`:1326 (3), `FicheroClient.cancel_reading`:1330 (3), `FicheroClient.get_entity_claims`:2240 (5), `FicheroClient.get_entity_drill_down`:2246 (4)
- `models/__init__.py`: `Document.to_langchain`:771 (14), `LibraryAccessDeniedResponse`:2239 (9), `EntityContextResponse`:2349 (12), `MCPServerListResponse`:2734 (5), `ScheduleListResponse`:2789 (5), `TriggerListResponse`:2803 (5)
- `formats/validation.py`: `_schema_tree`:224 (29), `_schema_parser`:255 (14)
- `llm/local_inference.py`: `LocalInferenceRequest`:716 (16), `LocalInferenceResult`:734 (16)
- `llm/language_coverage.py`: `LanguageFitRequest`:133 (5), `_heuristic_record`:404 (26)
- `db/__init__.py`: `Database.parquet_row_count`:6022 (11), `Database._migrate_workflow_table`:8880 (4), `Database._migrate_saved_search_table`:8885 (4), `Database._migrate_provider_refs_table`:8890 (4), `Database._migrate_activity_tables`:8895 (4), `Database._migrate_checkpoint_tables`:8900 (4)
- `knowledge/spacy_svo.py`: `propose_formulaic`:510 (30)
- `api/routes/workflow_execution/core.py`: `_build_workflow_with_checkpointer`:107 (24)
- `mcp/manager.py`: `MCPManager._connect_server`:231 (22)
- `workflows/tools/_entity_writer.py`: `_core_name_tokens`:311 (22)
- `fichero_cli/__main__.py`: `_entities_from_inspector`:2834 (19)
- `db/storage.py`: `ensure_displays`:1313 (19)
- `workflows/tools/research.py`: `_check_content_size`:85 (19)
- `workflows/remote_jobs.py`: `RemoteConnectionConfig`:21 (5), `SlurmSubmitter`:378 (14)
- `knowledge/wikidata_enrich.py`: `fetch_statements_jsonld`:247 (18)
- `models/hermeneutics.py`: `HermesSuggestionRequest`:161 (7), `HermesSuggestion`:170 (10)
- `api/routes/document/segment_conversion.py`: `NothingToUndo`:1151 (16)
- `workflows/file_watcher.py`: `init_file_watcher`:827 (10), `shutdown_file_watcher`:839 (6)
- `workflows/scheduler.py`: `init_scheduler`:771 (10), `shutdown_scheduler`:783 (6)
- `api/routes/interpretation/canvas.py`: `_invert_restore_canvas_item`:704 (15)
- `api/routes/claim/links.py`: `ClaimLinkResponse`:62 (12)
- `api/routes/entity/entities.py`: `_invert_restore_entity`:333 (11)
- `workflows/checkpointer.py`: `get_checkpointer`:629 (10)
- `api/routes/ai/local_inference.py`: `LocalInferenceModelDownloadJobResponse`:103 (9)
- `execution/jobs.py`: `failed_since`:6345 (9)
- `models/research.py`: `StepConfig`:117 (9)
- `workflows/activity.py`: `close_activity_tracker`:889 (9)
- `llm/orchestration_policy.py`: `AgentWriteRecord.mark_executed`:183 (5), `AgentWriteRecord.mark_error`:189 (4)
- `db/activity_records.py`: `progress_timelines`:350 (7)
- `db/migrations/runner.py`: `MigrationType`:97 (7)
- `api/routes/ai/multilingual.py`: `LanguageFilterResponse`:139 (6)
- `api/routes/ingest/iiif.py`: `ImageServiceProfile`:46 (6)
- `llm/egress.py`: `require_project_yes`:69 (6)
- `loaders/rtf_text.py`: `_decode_rtf_hex_byte`:44 (6)
- `api/routes/document/documents.py`: `restore_document_subtree_impl`:2243 (5)
- `api/routes/kg/predictions.py`: `_prediction_artifacts_dir`:60 (5)
- `llm/__init__.py`: `_langchain_timeout_budget`:4016 (5)
- `workflows/tools/vision_base.py`: `_vision_ocr_cgimage`:1711 (2), `apple_vision_ocr_pages_async`:2394 (3)
- `api/routes/system/migrations.py`: `MigrationStatusQuery`:74 (4)
- `api/routes/workflow_execution/schemas.py`: `CancelWorkflowRequest`:164 (4)
- `db/app.py`: `AppDatabase.device_route`:2148 (4)
- `llm/refusal.py`: `CloudRefusalError`:44 (4)
- `models/signs.py`: `is_private_use`:43 (4)
- `tool_context.py`: `reading_before_reviews`:111 (3)
- `transfer/plan.py`: `_allows_none`:63 (3)
- `workflows/activity_store.py`: `ActivityStore.delete_by_id`:417 (3)
- `api/routes/auth/pairing.py`: `_prune_pairing_renew_attempts`:473 (2)
- `api/routes/document/artifacts.py`: `ArtifactTranslateUndoParams`:1217 (2)
- `api/routes/system/chat.py`: `_conversation_readable`:1029 (2)
- `api/routes/system/storage.py`: `SnapshotCreateResponse`:536 (2)
- `llm/language_policy.py`: `LanguagePolicy.is_unset`:111 (2)
- `llm/local_model_facts.py`: `clear_local_inference_capabilities_cache`:115 (2)
- `workflows/library_sync.py`: `ManifestDiff.transfer_bytes`:207 (2)

### B. Python symbols named only in tests, by file (191, 3,991 lines; the 20 files with the most lines)

| File | Symbols | Lines |
|---|---:|---:|
| `db/migrations/runner.py` | 3 | 297 |
| `llm/__init__.py` | 7 | 263 |
| `media/ocr_geometry.py` | 8 | 224 |
| `workflows/tools/extract_all.py` | 2 | 171 |
| `workflows/workflow_store.py` | 7 | 166 |
| `workflows/tools/catalogue.py` | 2 | 148 |
| `remote_read/slurm_target.py` | 2 | 145 |
| `errors.py` | 3 | 125 |
| `actions/audit_chain.py` | 2 | 122 |
| `db/__init__.py` | 6 | 120 |
| `workflows/transcription_accuracy.py` | 3 | 118 |
| `workflows/remote_jobs.py` | 4 | 105 |
| `loaders/pdf_loader.py` | 1 | 79 |
| `fichero_cli/client.py` | 4 | 73 |
| `knowledge/readable.py` | 4 | 69 |
| `models/readings.py` | 3 | 62 |
| `models/source_declarations.py` | 5 | 60 |
| `models/knowledge.py` | 3 | 59 |
| `knowledge/graph.py` | 2 | 57 |
| `workflows/tools/extractors.py` | 1 | 56 |

### C. Swift declarations with no reference in app or tests, outside the dead files (301, 3,177 lines)

Paths are under `fichero/fichero/`. Each entry is `name:line (lines)`; **bold** entries were read by hand, the rest are the script's word.

- `Services/EntityService+Bibliography.swift`: **`bibliographyMetadata`:14 (20)**, **`patchBibliographyMetadata`:41 (32)**, **`runBibliographyExtractor`:69 (21)**, `importBibliography`:123 (11), **`resolveBibliography`:135 (22)**, `renderDocumentCitation`:158 (9), `documentBibtexCitation`:168 (3), `getReference`:191 (3), `patchReference`:195 (10), `deleteReference`:206 (6), `listSources`:213 (3), **`upsertSource`:217 (21)**, `getSource`:239 (3), `updateSource`:243 (17), `deleteSource`:261 (6)
- `Services/ProviderAPIService.swift`: `getCatalogEntry`:67 (16), `getProvider`:128 (16), **`updateProvider`:145 (31)**, **`checkAPIKeyStatus`:283 (22)**, **`listProviderRefs`:459 (11)**, `addProviderRef`:471 (19), **`updateProviderRef`:491 (27)**, `deleteProviderRef`:519 (17), **`extractAPIKeyStatus`:539 (25)**
- `Views/Chat/ChatViewToolbar.swift`: **`ChatViewToolbar`:10 (96)**, **`ChatConversationMenu`:111 (43)**
- `Services/ActivityService.swift`: `getRecentActivities`:28 (17), `getThreadActivities`:86 (4), `getActivityStats`:91 (17), `getWorkflowActivities`:109 (18), `getBatchActivities`:128 (18), **`deleteWorkflowRuns`:181 (22)**, `getCheckpointHistory`:264 (18), **`cleanupOldActivities`:303 (17)**
- `Services/BatchService.swift`: `getBatch`:93 (17), `getBatchProgress`:128 (16), `retryBatch`:216 (17), `listBatchesAsInfo`:237 (5), `getBatchAsInfo`:243 (5), `pauseBatchAsInfo`:249 (5), `cancelBatchAsInfo`:255 (5), **`convertToBatchInfo`:261 (45)**
- `Services/SearchService.swift`: `reindexAll`:118 (14), `embedDocument`:133 (19), `keywordCloud`:156 (20), `extractReindexStatus`:305 (16), `extractEmbedStatus`:322 (19), `ReindexStatus`:351 (5), `EmbedStatus`:357 (10)
- `Services/ModelComparisonService.swift`: `modelsByTier`:30 (1), **`compareVision`:131 (37)**, **`compareTool`:171 (50)**, `loadModelsByTier`:352 (9)
- `Services/EntityService+EntityCuration.swift`: `refreshAuthoritySnapshots`:71 (11), **`mergeEntities`:93 (27)**, **`splitEntity`:121 (25)**, `embedClaims`:187 (16), `embedEntities`:204 (16)
- `Services/KGCurationService.swift`: `listEntityRules`:69 (11), `createEntityRule`:81 (18), `deleteEntityRule`:100 (17), `listClaimRules`:207 (11), `createClaimRule`:219 (18), `deleteClaimRule`:238 (17)
- `Views/Preview/ImageEditor/ImageMarqueeOverlay.swift`: **`ImageMarqueeOverlay`:9 (86)**
- `Services/ActionLibraryService+List.swift`: `loadCategories`:32 (15), `loadBuiltinActions`:67 (16), `loadCustomActions`:84 (16), `loadRecentActions`:101 (17), **`loadPopularActions`:147 (22)**
- `Views/Shell/ContentView/ContentView+WorkflowActions.swift`: `workflowBarImplicitOverride`:16 (16), **`workflowBarRunOverrides`:59 (45)**
- `Models/WorkflowStore+Execution.swift`: **`executeWorkflow`:8 (23)**, `resumeExecution`:43 (13), `listExecutionThreads`:57 (10), `deleteExecutionThread`:68 (11)
- `Models/FeatureManager+Accessors.swift`: **`isDevFeatureTier`:94 (2)**, `isAgentsEnabled`:112 (1), **`isSearchAdvancedViewsEnabled`:123 (3)**, `isLibraryIconZoomControlsEnabled`:132 (3), `isWorkflowToolsAudioEnabled`:163 (3), `isWorkflowToolsTransformEnabled`:169 (3), **`isWorkflowToolsConvertEnabled`:172 (3)**, `isWorkflowToolsLogicEnabled`:175 (3), `isWorkflowToolsOutputsEnabled`:178 (3), `isWorkflowToolsFilesEnabled`:181 (3), `isWorkflowToolsSearchEnabled`:184 (3), `isProvidersExtendedEnabled`:187 (3), `isProvidersEnabled`:190 (4), `isPdfScrollGridSyncEnabled`:216 (5), `isClaimHighlightSyncEnabled`:220 (4), `isWorkspaceModeEnabled`:223 (1), `isSpatialModeEnabled`:224 (1), `isKnowledgeGraphEnabled`:233 (4)
- `Services/DocumentService.swift`: **`getAncestors`:347 (22)**, `restoreDocument`:411 (19), `asyncMap`:811 (8)
- `Services/ConversationService.swift`: `reorderConversations`:186 (14), `getConversationsForSidebar`:216 (14), **`parseConversationAPI`:283 (20)**
- `Views/Inspector/Source/InspectorSegmentGroups.swift`: `InspectorDetailsLine`:26 (20), **`InspectorTypeRow`:47 (22)**
- `Views/Library/ViewModes/LibraryView+ColumnConfig.swift`: `ColumnDefinition`:6 (20), `visibleColumns`:32 (16), `resetColumns`:51 (6)
- `Views/Library/LibraryView+MiniToolbar.swift`: `miniToolbarPlacement`:29 (6), **`contentKindBinding`:273 (35)**
- `Views/Components/MiniToolbar.swift`: **`miniToolbar`:331 (20)**, **`MiniToolbarGate`:341 (21)**
- `Services/Activity/ActivityService+Jobs.swift`: `clearFailedJobs`:182 (15), `unarchiveJobs`:239 (13), `undeleteJobs`:253 (13)
- `Views/Shell/ContentView/Actions/ContentView+ActionsClaim.swift`: **`syncClaimSelection`:10 (32)**, `clearClaimSelection`:43 (5)
- `Models/SearchStore.swift`: `isReindexing`:49 (1), `keywordCloud`:50 (1), **`reindexLibrary`:159 (31)**, `loadKeywordCloud`:191 (4)
- `Views/Shell/ContentView/ContentView+Persistence.swift`: `saveDisplayMode`:211 (10), `forgetDisplayMode`:224 (11), `savePersistedState`:248 (15)
- `Services/ModelService.swift`: `listHuggingFaceTasks`:24 (12), `getHuggingFaceModel`:71 (17), `convertToHFTaskCategory`:90 (6)
- `Services/SpatialLibraryProjector.swift`: **`makeInput`:220 (33)**
- `Models/ReferenceStore.swift`: `deleteReference`:85 (10), `runExtractor`:94 (8), `patchReference`:103 (7), `resolveReference`:111 (8)
- `Services/RemoteClientPairingFlow.swift`: `confirmLibraryAccess`:214 (18), `libraryPathsMatch`:236 (13)
- `Views/Onboarding/RecipeSetupPlanFields.swift`: **`RecipeProposalFields`:138 (30)**
- `Services/WorkflowService.swift`: `getTool`:84 (13), `createNode`:124 (17)
- `Views/Shell/ContentView/ContentView+StateSelection.swift`: `isWorkflowMode`:92 (5), `showNavigationToolbar`:99 (10), `showViewModePicker`:117 (10), `showLayoutPicker`:128 (5)
- `Services/WorkflowExecutionService.swift`: `setLibraryPath`:40 (4), **`executeWorkflow`:207 (25)**
- `Views/Workflow/Editor/WorkflowEditor+NodeViews.swift`: **`workflowNodesIconView`:6 (28)**
- `Models/ClaimFocusState.swift`: `featureEnabled`:9 (7), **`syncClaimFocus`:63 (21)**
- `Models/SidebarItemBuilder+Sections.swift`: `buildChainItems`:170 (12), `buildScheduleItems`:189 (4), `buildTriggerItems`:194 (4), `buildBatchItems`:199 (4), `buildActivityItems`:204 (4)
- `Views/Shell/ContentView/ContentView+StateDisplay.swift`: **`toolbarIcon`:115 (27)**
- `Services/ChainService.swift`: **`waitForExecution`:247 (27)**
- `Views/Library/ViewModes/Graph/Ontology/Entity/WikidataEnrichmentSheet.swift`: **`EnrichFromWikidataButton`:12 (26)**
- `Services/DocumentService+DocumentConversion.swift`: `fileTypeMap`:127 (9), `convertFromGeneratedFileType`:134 (3), `convertBbox`:151 (14)
- `Views/Inspector/InspectorPresenter.swift`: **`DetachInspectorButton`:100 (24)**
- `Services/ErrorService.swift`: **`attemptRecovery`:208 (23)**
- `Services/ResearchService+Projects.swift`: **`updateProject`:56 (23)**
- `Views/Inspector/Source/Sections/InspectorTextSection.swift`: **`InspectorLanguageSection`:5 (23)**
- `Views/Inspector/Artifacts/ArtifactRichTextCodec.swift`: **`htmlForWebView`:79 (22)**
- `Views/Shell/ContentView/ContentView+StateLayout.swift`: `isClaimLibrarySelection`:120 (3), `adaptiveWidescreenPanePlan`:242 (19)
- `Views/Shell/ContentView/ContentViewModifiers.swift`: **`SheetModifiers`:75 (21)**
- `Services/FolderAccessManager.swift`: `promptOnceForSource`:74 (7), `clearAllAccess`:568 (9), `clearAllAccess`:615 (4)
- `Views/Inspector/Source/DocumentInspectorContentV2.swift`: `panelCount`:253 (5), `clearPageContent`:319 (14)
- `Services/ActionLibraryService+CRUD.swift`: `getAction`:9 (18)
- `Services/AnnotationService.swift`: **`AnnotationListResponse`:296 (8)**, `AnnotationServiceError`:353 (10)
- `Models/ActionStore.swift`: `recentActions`:22 (1), `loadCategories`:52 (4), `loadRecentActions`:57 (4), `loadBuiltinActions`:62 (3), `loadCustomActions`:66 (3), **`loadPopularActions`:70 (3)**
- `Services/AutomationService.swift`: `getTrigger`:226 (17)
- `Models/ActivityRun.swift`: `RunDeleteOutcome`:55 (17)
- `Views/Activity/Monitor/ActivityMonitorPhase.swift`: `endedLine`:9 (16)
- `Services/ArtifactService.swift`: `getArtifactTypes`:138 (11), `clearAllCache`:257 (5)
- `Services/WorkflowExecutionObserver.swift`: `isAnyWorkflowRunning`:48 (4), `runningWorkflowIds`:53 (4), `getNodeStates`:212 (4), `getProgress`:232 (4)
- `Models/Artifact.swift`: `ArtifactType`:119 (15)
- `Models/FeatureManager+Tiers.swift`: `isWorkflowToolExplicitlyEnabled`:90 (7), `normalizeWorkflowToolName`:113 (8)
- `Models/ActivityStore+Archive.swift`: `archiveJobs`:15 (14)
- `Views/Reader/ReaderToolbar.swift`: `infoButton`:313 (14)
- `Services/WorkflowService+Conversions.swift`: `convertToNodeResponse`:93 (14)
- `Models/EntityStore.swift`: `AuthorityCandidate`:25 (13), `isLoadingAuthoritySettings`:119 (1)
- `App/AppState/AppState.swift`: `showFolderWatchers`:158 (7), `showAppObservers`:165 (7)
- `Services/WorkflowExecutionTypes.swift`: `currentFileName`:43 (5), `runningNodes`:49 (4), `completedNodesCount`:54 (4)
- `Models/WorkflowStore+Loading.swift`: `checkConnection`:6 (12)
- `Views/Reader/ReaderHighlightLayers.swift`: `Treatment`:43 (12)
- `client:ConnectionError.swift`: `FailureClass`:58 (12)
- `Views/Shell/ContentView/Actions/ContentView+ActionsNavigation.swift`: `scrollToPage`:39 (10), `scrollToPage`:357 (2)
- `Models/DocumentStore.swift`: `documentStoreLogger`:8 (1), `cancellables`:39 (2), `checkConnection`:289 (9)
- `Models/NoteStore.swift`: `createForEntity`:165 (6), `createFree`:172 (6)
- `Services/MCPService.swift`: `reloadToolsInWorkflowRegistry`:143 (11)
- `Views/Shell/ContentView/Layout/ContentView+WorkflowScope.swift`: `workflowBarExpandFolders`:150 (11)
- `Services/WorkflowService+DefinitionConversion.swift`: `convertObjectContainerToAnyCodableDict`:299 (6), `convertObjectContainerToAnyCodable`:306 (5)
- `Models/DocumentStore+CRUD.swift`: `loadWorkspaces`:30 (10)
- `Models/GeneratedTypeExtensions.swift`: `asDictionary`:125 (10)
- `Services/NoteService.swift`: `NoteListResponse`:13 (4), `createFree`:178 (6)
- `Views/Shell/ContentView/Actions/ContentView+ActionsImport.swift`: `refreshSavedSearches`:25 (9)
- `Views/Shell/ContentView/Actions/ContentView+ActionsUI.swift`: `toggleSidebar`:9 (9)
- `Views/Shell/ContentView/Layout/ContentView+SidebarLayout.swift`: `clampedWidescreenContentPaneWidth`:11 (3), `effectiveCenterIdealWidth`:15 (6)
- `Views/Settings/Sharing/UsersContent+Helpers.swift`: `targetAccessText`:66 (5), `authzStatusText`:72 (4)
- `Models/WorkflowExecutionStore.swift`: `parseISODate`:550 (8)
- `Services/ImportService+Ingest.swift`: `clearProgress`:329 (8)
- `Views/Library/LibraryView+Insets.swift`: `pathBarAnchorId`:166 (8)
- `Views/Library/ViewModes/Dataset/Calendar/DatasetCalendarView.swift`: `dayTitle`:291 (8)
- `Views/Workflow/Canvas/CanvasHelpers.swift`: `CanvasFramePreferenceKey`:37 (8)
- `Views/Activity/Monitor/ActivityMonitorModel.swift`: `errorsText`:314 (1), `liveKey`:338 (2), `phaseKey`:339 (1), `waitingKey`:341 (2), `waitingStartedKey`:343 (1), `progressKey`:347 (1)
- `Views/Library/LibraryView.swift`: `showName`:235 (1), `showOutput`:237 (1), `showFileType`:238 (1), `showPath`:239 (1), `showCreatedDate`:240 (1), `showModifiedDate`:241 (1), `showSize`:242 (1), `showArtifacts`:243 (1)
- `Services/ActionsService.swift`: `getAction`:39 (7)
- `Services/EngineSession.swift`: `resolveToken`:66 (7)
- `Views/Components/BackendConnection/BackendConnectionView+Status.swift`: `isPortConflict`:55 (7)
- `Views/Preview/ImageEditor/ImageEditorView+Toolbar.swift`: `editedBinding`:412 (6)
- `Views/Preview/PDFViewer/PDFPageWithToolbar.swift`: `scaleBinding`:214 (6)
- `Models/ChainStore.swift`: **`waitForExecution`:60 (6)**
- `Models/Event.swift`: `EventSource`:100 (6)
- `App/AppState/AppState+Providers.swift`: `showAddProviderFromMenu`:33 (5)
- `Models/WorkflowStore+Defaults.swift`: `installDefaultWorkflowTemplates`:8 (5)
- `Services/SavedSearchService.swift`: `getSavedSearchesForSidebar`:189 (5)
- `Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection+Grouping.swift`: `EntityAccumulator`:257 (5)
- `Views/Inspector/Source/Info/DocumentInspectorInfoTab+Language.swift`: `isUserSet`:34 (5)
- `Views/Workflow/Editor/WorkflowEditor+Actions.swift`: `resetZoom`:44 (5)
- `Models/Note.swift`: `TargetType`:99 (5)
- `Views/ModelsWindow/ModelsWindowModel.swift`: `PlaceStatus`:221 (5)
- `Models/ActivityStore.swift`: `putAwayKept`:205 (2), `staleAfterFailedReads`:214 (3)
- `Services/ModelComparisonTypes.swift`: `ComparisonModelsResponse`:218 (1), `HistoryResponse`:221 (1), `ModelCostEstimate`:223 (1), `ToolPortInfo`:227 (1), `NodeModelResult`:229 (1)
- `Services/EntityService.swift`: `entityServiceLogger`:42 (4)
- `Views/Preview/ImageEditor/ImageEditorModel.swift`: `toggleEdited`:235 (4)
- `Views/Shell/ContentView/Layout/ContentView+WorkflowBar.swift`: `barLogger`:4 (4)
- `Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+SupportTypes.swift`: `ReductionResult`:61 (4)
- `Views/Shell/Toolbar/StagedWorkflowStep.swift`: `isTool`:91 (4)
- `Services/ProviderServiceTypes.swift`: `EmptyBody`:6 (1), `StatusResponse`:301 (3)
- `Views/Shell/Toolbar/ToolbarSymbols.swift`: `breadcrumbSeparator`:36 (3), `findField`:84 (1)
- `Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection+SupportingTypes.swift`: `groupVisibleCap`:12 (1), `isKindStored`:24 (3)
- `Models/Platform/PlatformAliases.swift`: `PlatformFont`:28 (1), `PlatformViewRepresentable`:30 (1), `PlatformFont`:89 (1), `PlatformViewRepresentable`:91 (1)
- `Views/Shell/ContentView/ContentView.swift`: `pageListWidth`:627 (1), `mapLatitude`:682 (1), `mapLongitude`:683 (1), `mapZoom`:684 (1)
- `App/ViewSettings.swift`: `semanticBodySize`:80 (3)
- `Models/KnowledgeSettingsStore.swift`: `knowledgeSettingsStoreLogger`:6 (3)
- `Services/WorkflowRunStep.swift`: `wasTerminatedByRun`:54 (3)
- `Views/Inspector/Document/DocumentInspector.swift`: `copyToClipboard`:255 (3)
- `Services/ResearchService.swift`: `projectStatus`:88 (3)
- `client:FicheroClient.swift`: `GeneratedWorkflow`:529 (1), `GeneratedWorkflowResponse`:530 (1), `GeneratedDocument`:531 (1)
- `Services/ActionLibraryService.swift`: `recentActions`:28 (1), `popularActions`:29 (1)
- `Models/FlaggedLines.swift`: `belowTheThreshold`:61 (1)
- `Models/ItemTypeRegistry.swift`: `createAgent`:58 (1)
- `Services/AccountsOnSequence.swift`: `createDisabledReason`:8 (1)
- `Services/PairingFailureActions.swift`: `tailscaleStoreURL`:13 (1)
- `Views/Library/LibraryViewComponents.swift`: `onTagTap`:154 (1)
- `Views/Settings/MCP/AddMCPServerSheet.swift`: `transportTypes`:27 (1)
- `Views/Shell/Toolbar/ModelChipToolbarItem.swift`: `shortModel`:309 (1)
- `Views/Workflow/Execution/WorkflowOutputLog.swift`: `workflowOutputLogger`:4 (1)
- `Views/Shell/ContentView/Layout/PaneSpec.swift`: `switchContentKind`:145 (1)

### D. Swift declarations named only in tests, by file (280, 3,307 lines; the 20 files with the most lines)

| File | Declarations | Lines |
|---|---:|---:|
| `Views/Inspector/Knowledge/EntityDigestView.swift` | 1 | 220 |
| `Views/Settings/Sharing/Pairing/PairingCardView.swift` | 2 | 182 |
| `Services/ModelComparisonTypes.swift` | 9 | 140 |
| `Services/ProviderServiceTypes.swift` | 7 | 126 |
| `Services/DocumentService.swift` | 5 | 113 |
| `Views/Shell/Toolbar/WorkflowBarModelTier.swift` | 2 | 112 |
| `Views/Sidebar/State/ActivityDataProcessing.swift` | 4 | 80 |
| `Models/EntityStore+Authority.swift` | 4 | 75 |
| `Views/Onboarding/RecipeSetupPlanFields.swift` | 1 | 67 |
| `Views/Components/MiniToolbar.swift` | 2 | 64 |
| `Models/Event.swift` | 6 | 62 |
| `Models/WorkflowResponseTypes.swift` | 3 | 61 |
| `Views/Sharing/AgentConsent/AgentConsentStore.swift` | 1 | 60 |
| `Models/Note.swift` | 7 | 58 |
| `Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+SupportTypes.swift` | 2 | 58 |
| `Models/ActivityStore+RunList.swift` | 3 | 58 |
| `Services/Activity/ActivityService+Conversions.swift` | 2 | 56 |
| `Models/Trace.swift` | 7 | 51 |
| `Services/ActionInvokeService.swift` | 1 | 49 |
| `Services/EntityService+ScopeTemplate.swift` | 3 | 48 |

### E. Operations with no hand-written caller, by route module (260 operations)

"No app caller" = the generated Swift method name and the path appear nowhere in app code. "No hand-written caller" = also not named by hand-written CLI, MCP, web or script code; the generated CLI command and MCP tool still exist. Paths are under `fichero-server/src/fichero_server/`.

| Route module | Operations | No app caller | No hand-written caller | Handler lines of those |
|---|---:|---:|---:|---:|
| `api/routes/document/segments.py` | 34 | 20 | 15 | 244 |
| `api/routes/document/documents.py` | 49 | 15 | 15 | 247 |
| `api/routes/interpretation/hermeneutics.py` | 20 | 14 | 14 | 157 |
| `api/routes/workflow/tasks.py` | 13 | 13 | 11 | 339 |
| `api/routes/workflow/orchestration.py` | 10 | 10 | 10 | 207 |
| `api/routes/auth/accounts.py` | 24 | 9 | 9 | 150 |
| `api/routes/find_documents.py` | 11 | 9 | 9 | 122 |
| `api/routes/system/settings.py` | 13 | 8 | 8 | 102 |
| `api/routes/document/hands.py` | 8 | 6 | 6 | 37 |
| `api/routes/library/links.py` | 6 | 6 | 6 | 105 |
| `api/routes/document/transfer.py` | 9 | 8 | 6 | 124 |
| `api/routes/ingest/export.py` | 13 | 6 | 6 | 175 |
| `api/routes/system/migrations.py` | 6 | 6 | 6 | 191 |
| `api/routes/system/agent_memory.py` | 5 | 5 | 5 | 72 |
| `api/routes/system/recipes.py` | 41 | 7 | 5 | 73 |
| `api/routes/entity/entities.py` | 21 | 5 | 5 | 139 |
| `api/routes/document/folders.py` | 5 | 5 | 5 | 206 |
| `api/routes/ingest/iiif.py` | 7 | 5 | 5 | 150 |
| `api/routes/system/activity.py` | 37 | 6 | 4 | 108 |
| `api/routes/training.py` | 18 | 12 | 4 | 59 |
| `api/routes/document/georeference.py` | 4 | 4 | 4 | 83 |
| `api/routes/system/projects.py` | 4 | 4 | 4 | 110 |
| `api/routes/document/artifacts.py` | 12 | 4 | 4 | 255 |
| `api/routes/ingest/image_editing.py` | 17 | 4 | 4 | 61 |
| `api/routes/workflow_execution/cache.py` | 4 | 4 | 4 | 93 |
| `api/routes/search/explain.py` | 4 | 4 | 4 | 120 |
| `api/routes/workers.py` | 3 | 3 | 3 | 12 |
| `api/routes/document/rights.py` | 4 | 3 | 3 | 22 |
| `api/routes/document/campaigns.py` | 3 | 3 | 3 | 12 |
| `api/routes/workflow_execution/threads.py` | 12 | 3 | 3 | 89 |
| `api/routes/workflow/chains.py` | 11 | 3 | 3 | 54 |
| `api/routes/mcp/integrations.py` | 15 | 3 | 3 | 49 |
| `api/routes/ai/local_inference.py` | 12 | 3 | 3 | 14 |
| `api/routes/auth/authz.py` | 7 | 2 | 2 | 59 |
| `api/routes/document/content_representations.py` | 6 | 2 | 2 | 26 |
| `api/routes/evaluation.py` | 3 | 2 | 2 | 20 |
| `api/routes/sync_folders.py` | 8 | 2 | 2 | 20 |
| `api/routes/document/typed_links.py` | 4 | 2 | 2 | 19 |
| `api/routes/document/signs.py` | 4 | 2 | 2 | 14 |
| `api/routes/document/editorial.py` | 3 | 2 | 2 | 15 |
| `api/routes/document/letterforms.py` | 4 | 2 | 2 | 27 |
| `api/routes/document/notes.py` | 6 | 2 | 2 | 79 |
| `api/routes/citation/bibliography.py` | 7 | 2 | 2 | 33 |
| `api/routes/citation/citations.py` | 6 | 2 | 2 | 45 |
| `api/routes/library/registry.py` | 9 | 5 | 2 | 39 |
| `api/routes/ai/hpc.py` | 13 | 6 | 2 | 26 |
| `api/routes/ai/model_comparison.py` | 15 | 3 | 2 | 50 |
| `api/routes/system/storage.py` | 12 | 4 | 2 | 59 |
| `api/routes/interpretation/canvas.py` | 8 | 2 | 2 | 51 |
| `api/routes/research/tools.py` | 4 | 2 | 2 | 195 |
| `api/routes/system/actions_registry.py` | 6 | 2 | 2 | 22 |
| `api/routes/ai/local_models.py` | 7 | 3 | 2 | 13 |
| `api/routes/document/compare_readings.py` | 3 | 1 | 1 | 33 |
| `api/routes/document/source_settings.py` | 3 | 1 | 1 | 14 |
| `api/routes/document/reading_orders.py` | 6 | 1 | 1 | 7 |
| `api/routes/check.py` | 5 | 2 | 1 | 9 |
| `api/routes/claim/claims.py` | 8 | 1 | 1 | 25 |
| `api/routes/kg/comments.py` | 1 | 1 | 1 | 13 |
| `api/routes/ingest/core.py` | 6 | 1 | 1 | 25 |
| `api/routes/mcp/tools.py` | 1 | 1 | 1 | 19 |
| `api/routes/ai/providers.py` | 16 | 1 | 1 | 12 |
| `api/routes/search/core.py` | 17 | 1 | 1 | 59 |
| `api/routes/claim/curation.py` | 11 | 2 | 1 | 12 |
| `api/routes/workflow_execution/core.py` | 6 | 1 | 1 | 41 |
| `api/routes/system/fonts.py` | 2 | 1 | 1 | 10 |
| `api/routes/kg/render.py` | 3 | 1 | 1 | 26 |
| `api/routes/kg/predictions.py` | 3 | 1 | 1 | 11 |
| `api/routes/kg/review.py` | 7 | 1 | 1 | 10 |
| `api/routes/kg/claim_search.py` | 3 | 1 | 1 | 17 |
