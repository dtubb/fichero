# Engine startup and shutdown — Design Spec (#3947)

> Milestone: engine-startup-lifecycle
> Manual: docs/contributor_manual/guide/16-the-embedded-engine.md

> Design-led (Testing Constitution). **Status: APPROVED - 2026-12-06, reviewed by Fable, approved by the manager on the owner's delegation**
> Tags: **[OK]** built and tested · **[PARTIAL]** built in part, the rest named · **[GAP]** wanted, not built ·
> **[BROKEN]** the code contradicts the intent (two paths do one job, or a check is missing).
>
> Owned elsewhere, cited and not restated here:
> - `transport/transport-http-uds.md`: which transport a client dials; the starting state that is not an outage
>   (`transport.starting-is-not-unreachable`, #4560); a foreign engine stops the respawn
>   (`transport.foreign-engine-stops-respawn`, #4561); the sweep that reports a sandbox denial (#4570); a network
>   listener only while Sharing is on (`transport.lan-listener-only-when-checked`, #4037).
> - `ai/ai-settings.md` (section K): provider keys, their storage and their push to the engine on connect (#4819).
> - `source/engine-silent-failures.md`: what the engine log says when something fails (#6311).
> - `ui/activity-pane.md` and `compute/runner-reliability.md`: what a restart or a quit does to running work.
> - `harness/performance-sweep.md`: the method for every perf test; this spec only names the launch budgets.

## Intent (the design)

The Mac app owns one engine. It starts it once at launch, through one controller
(`Services/EngineLifecycleController.swift`) and one start route (`python -m fichero_server`, which runs `main()` in
`fichero-server/src/fichero_server/__main__.py`); it restarts it through that same controller; and the engine ends
when the app quits (never kept warm between launches: question 35). A window watches the engine's state and never
starts, stops or reconnects it. There is one engine per socket: an engine left by an earlier run is ended at launch,
and an engine that belongs to someone else is the person's choice, never taken or killed silently.

Launch takes seconds and is measured: every launch step has a budget, a launch writes one summary line, and a step
over budget on a release build is a failing test. Nothing calls the engine before it is ready, and a launch asks
only for what the first window shows.

The rule for all work in this milestone: one path for each job. A step that needs a start, a restart, a readiness
check or a library close uses the one that exists; no step adds a second one beside it.

## Prior art / best practices

- **A supervised child process**, as launchd and systemd keep one: one owner starts it, restarts it with a bounded
  backoff, and the child exits when its parent is gone (`FICHERO_PARENT_PID`). We adopt this and do not use a
  launch agent, because the engine must never outlive the app (question 35, #5272).
- **Readiness is not liveness** (the Kubernetes probe split): `GET /api/health` answering is "alive"; ready means an
  authenticated `GET /api/registry` also answers. The app has one probe type for both (`EngineReadinessProbe`).
- **Budgets held by a ratchet**, as Xcode's launch metrics and web performance budgets do: a number per step, checked
  on a release build, never on a debug build.
- **Folded in from earlier work** (all now deleted or closed; this spec is the one place): the app-owns-the-engine
  design review (#3947: its design landed; what is left is `engine.one-restart-path`), the legacy milestone "Engine -
  Connection & Startup Bulletproofing" (#110), the startup series (#3111, #3945, #4057), the engine start speed-up
  plan, the engine sandbox entitlements plan and the signing ladder (agent-work notes), and the provisioning modes
  review. The launch findings of 2026-11 (#6371, #6372, #6375, #7078, #7105) are the source of the launch behaviours.
- **Not carried forward:** showing the engine's `starting` list as progress in the connection view (the budgets
  make a multi-second wait the failure, not something to decorate); a three-way ownership type (the two cases cover
  every button that exists); a 1,000-page health perf test (the existing test fails when health waits on a library).

## What the person sees

- **Where it opens:** nothing to open. The main window appears, and its content pane shows the connection view until
  the engine is ready, then the project. Settings › Engine has Restart and the log. A conflict (another engine holds
  the socket or the port) is an alert on the window with its choices.
- **Empty:** a first launch with no project opens My Project; the connection view is never shown once the engine is
  ready.
- **Loading:** "Starting…" in the connection view while the engine starts; a project that is still loading says so
  in its pane and never stays there for good.
- **Error:** an engine that cannot start names why in words and offers Retry and Quit, only after the automatic
  restarts are spent; a conflict names who holds the socket and waits for the choice.
- **Acceptance:** on a release build with three projects, the window's first frame is within 1.5 s of process start
  and all three projects are ready within 9 s; the launch summary line names every step with its time and budget.

## Behaviors

### One engine, owned by the app

- `engine.owned-by-app-not-window` — **[OK]** (#3945, #3362, #4057) `EngineLifecycleController` is app-scoped and started from `applicationDidFinishLaunching`; a window observes `EngineSession` and its scene cannot start or reconnect the engine, so a second window or tab causes no reconnect and no new token. Ownership (`EngineOwnership`: owned-embedded or adopted-external) is one pure function, and an owned engine is stopped on quit. Tests: `fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift`, `fichero/Tests/Unit/general/Views/Components/EngineOwnershipAgreementTests.swift`.
- `engine.one-restart-path` — **[OK]** (#7244) a restart is asked for in one place. Today the controller has `start()`, `retry()` and the supervised restart, and six other places call `backendService.stop()` then `start()` themselves and repeat the reconnect sequence: `EngineSettingsView.restartEngine()`, `ShareSettingsView+StateManagement.swift`, `ShareSettingsView+Blocker.swift`, `ShareLibrarySheet+Sharing.swift`, `SharingAddressFollower.swift` and `EngineHostSwitch.swift`. Two carry the double-start workaround (#5909), four do not. Wanted: one `restart(reason:)` on the controller, called by all six, the copies deleted. Built: `EngineLifecycleController.restart(reason:whileStopped:)` is the one restart and no file outside the controller and `EmbeddedBackendService` calls `backendService.stop()` or `start()`; the six places call it through the `engineRestart` environment value (`EngineStatusToolbarItem.swift`), which `FicheroApp.swift` injects into both the main window and the Settings scene; the host switch writes the host inside `whileStopped`. Tests: `fichero/Tests/Unit/general/Services/EngineRestartPolicyTests.swift`, `fichero/Tests/Unit/general/Sharing/EngineHostSwitchTests.swift`.
- `engine.one-start-route` — **[OK]** (#7247) every engine starts through `python -m fichero_server`, so `main()` runs: the keep-alive setting, the log rotation and prune, the one-engine-per-socket check. Today `scripts/start_dev_local_engine.sh`, `scripts/dev_engine.sh` and `scripts/test_dev_engine.sh` start `python -m uvicorn fichero_server.api.uds_transport:app`, which skips all three. Wanted: the scripts call the module; a dev-only need is an argument or environment variable of `main()`; the uvicorn command lines are deleted. Built: `scripts/start_dev_local_engine.sh`, `scripts/dev_engine.sh`, `scripts/test_dev_engine.sh` and `scripts/smoke-release-embedded-backend.sh` start `python -m fichero_server`; no script under `scripts/` names `uvicorn fichero_server`, and the pid file's number is signalled only while that process's command line contains `-m fichero_server`. Tests: `fichero-builder/tests/test_start_dev_local_engine.py`, `fichero/Tests/Unit/general/Services/DevLocalEngineLauncherTests.swift` (the Dev Local app starts its engine through that script).
- `engine.dev-local-starts-its-engine` — **[PARTIAL]** (#7104, #6532) running the Dev Local scheme starts its own engine: when nothing answers on the socket within about 1 s, the app runs `scripts/start_dev_local_engine.sh` from the checkout it was built from, with `FICHERO_PARENT_PID` set so the engine exits with the app, and waits up to 90 s for readiness; a socket that answers starts nothing. Tests: `fichero/Tests/Unit/general/Services/DevLocalEngineLauncherTests.swift`, `fichero-builder/tests/test_start_dev_local_engine.py`. Built for #6532, so a restart leaves a record and a build does not cause one: the Run pre-action (`scripts/dev_engine.sh start`) keeps an engine that answers on the socket and whose working directory is this checkout, whatever Python runs it, and restarts one started in another folder (`test_the_run_pre_action_keeps_this_checkouts_engine_when_its_python_is_outside_the_checkout`, `test_the_run_pre_action_restarts_an_engine_started_in_another_folder`, `scripts/test_dev_engine.sh`); every start and stop appends one line to the engine's log with the checkout, the caller's pid and program name (never its arguments), the app's pid and what became of the previous engine (`test_every_start_and_stop_writes_who_asked_and_what_became_of_the_previous_engine`); a start that finds no working Python appends its line to that log and keeps what was there (`test_no_python_keeps_the_log_it_adds_its_line_to`); an engine that ends writes one "Engine exiting" line to its log naming the signal that stopped it, the parent pid that vanished, or the error it crashed with (`fichero-server/tests/unit/api/test_engine_says_why_it_exits_6532.py`). Not done: a restarted dev engine keeps the launch secret a running app holds, so the app reconnects instead of failing (#6532).
- `engine.mcp-never-spawns-a-second-engine` — **[OK]** (#5512) an MCP client attaches to the running engine and never starts one. Tests: `fichero-server/tests/unit/seams/test_mcp_never_spawns_an_engine_5512.py`, `fichero-mcp/tests/test_launcher_attaches.py`.
- `engine.auto-respawn-bounded-backoff` — **[OK]** (#4064) an owned engine that drops is restarted up to 5 times with backoff, and the restart says why; the Retry and Quit alert shows only when the attempts are spent. Tests: `fichero/Tests/Unit/general/App/BackendDropAutoRestartTests.swift`, `fichero/Tests/Unit/general/Services/EngineRestartPolicyTests.swift`.
- `engine.stale-engines-ended-at-launch` — **[OK]** (#3947) at launch the engines a previous run of this build left behind are ended before the new one starts (`StaleEngineSweep.pidsToEnd`), and the engine refuses to start on a socket another engine answers on. Tests: `fichero/Tests/Unit/general/Services/StaleEngineSweepTests.swift`, `fichero-server/tests/unit/api/test_one_engine_per_socket.py`.
- `engine.orphan-sweep-precedes-spawn-decision` — **[OK]** (#4896) the sweep finishes before the port and socket are judged, so a dying orphan is never offered as a conflict. Test: `fichero/Tests/Unit/general/Services/PortConflictDecisionTests.swift`.
- `engine.port-conflict-is-a-user-decision` — **[OK]** (#3111) a process holding TCP :8765 is shown in the window with its choices; nothing is killed or adopted without the choice. Test: `fichero/Tests/Unit/general/Services/PortConflictDecisionTests.swift`.
- `engine.live-socket-is-a-user-decision` — **[OK]** (#6244) another engine answering on the socket is a choice too; launch waits for it and the heartbeat does not probe the engine that caused it. Test: `fichero/Tests/Unit/general/Services/EngineSocketConflictTests.swift`.
- `engine.port-8765-use-it-checks-the-contract` — **[OK]** (#6262) the two conflict paths disagree: Use it on a socket holder reads the holder's health contract first, and Use it on a :8765 holder adopts it unread (`resolvePortConflict`, the `.adopt` case and the App Store branch in `EmbeddedBackendService+Ports.swift`). Wanted: both go through the one contract check; a contract that differs or cannot be read is shown, never adopted. Built: Use it on a :8765 holder reads the holder's health contract first, the App Store branch included; a contract that differs or cannot be read is shown, never adopted. Tests: `fichero/Tests/Unit/general/Services/PortConflictDecisionTests.swift`, `fichero/Tests/Unit/general/Services/EngineSocketConflictTests.swift`.

### Ready, and still answering

- `engine.readiness-probe-proves-routes` — **[OK]** (#4874) health answers `unhealthy` and names the route group when one failed to import, so green health means the routes exist. Test: `fichero-server/tests/unit/api/test_health_proves_routes_4874.py`.
- `engine.unreplayable-wal-is-set-aside` — **[OK]** (#8041) a DuckDB file whose WAL cannot be replayed (the exact DuckDB internal error, once per file per process) has the WAL renamed to `<name>.wal.unreplayable-<UTC stamp>`, never deleted, and opens again; the log and `/api/health` (`wal_set_aside`) say where it went and that its un-checkpointed writes are dropped. Every migration runner ends in a CHECKPOINT, so a kill after migrating leaves no ALTER in the WAL. Tests: `fichero-server/tests/unit/db/test_wal_poison_recovery.py`; the release gate `fichero-server/scripts/upgrade_launch_gate.py` (run by `release-all.sh` before Publish and by the daily checks) starts the engine on an older settings-and-clients database file and holds both ends: a poisoned `clients` WAL must start, with `wal_set_aside` on health and the renamed WAL beside the file, and a corrupt main file must fail the gate naming the log's last error; a SIGKILL during open must leave a database that reopens with its rows. Gate tests: `fichero-server/tests/unit/scripts/test_upgrade_launch_gate_8041.py`, `test_upgrade_launch_gate_8049.py`.
- `engine.pdfium-calls-are-serialised` — **[OK]** (#8042) every PDFium call (open, page load, text, size, render, close) runs under one process-wide lock in `core/pdfium_lock.py`, reached through `PdfPages`; no other module imports `pypdfium2` or calls `FPDF_*`. Tests: `fichero-server/tests/unit/media/test_pdfium_is_serialised.py` (`test_the_stress_is_red_without_the_lock` shows the threaded render crashes without it).
- `engine.failed-app-database-ends-the-engine` — **[OK]** (#8045) a shared database (the engine's settings and clients store) that will not open is not swallowed by the provider seed: `/api/health` answers `unhealthy` with `app_database` set to `failed: <exception class>` (the path and message stay in the log) and the engine exits with a non-zero status after logging (what the person sees then is #8043's crash-loop guard). A good database is unchanged. Test: `fichero-server/tests/unit/api/test_failed_app_database_is_said_8045.py`.
- `engine.unique-indexes-rebuilt-after-wal-replay` — **[OK]** (#8046) after a WAL replay the library's unique indexes are rebuilt with the other secondary indexes, so an update or delete through one raises no DuckDB FATAL and a duplicate is refused; an index that cannot be recreated because duplicates got in is logged and left off, and the open goes on. Tests: `fichero-server/tests/unit/db/test_unique_index_after_a_crash_8046.py`.
- `engine.readable-py-import-is-a-startup-single-point-of-failure` — **[OK]** (#4875) a broken optional module does not stop the engine from starting. Test: `fichero-server/tests/unit/api/test_engine_starts_without_readable_4875.py`.
- `engine.launch.health-answers-before-the-rest` — **[OK]** (#6371) health answers before the engine's shared database is open; every other request waits for it behind one gate. Test: `fichero-server/tests/unit/api/test_provider_seed_after_yield.py`.
- `engine.app-database-made-once-at-start` — **[OK]** (#6006) the shared database is opened once per engine, whichever thread asks first. Test: `fichero-server/tests/unit/db/test_get_app_db_once_across_threads.py`.
- `engine.reconnect-heartbeat` — **[OK]** (#967, #3106) every 5 s one shared probe (`EngineReadinessProbe`: health, then an authenticated registry read) decides the connection state. Test: `fichero/Tests/Unit/general/App/HeartbeatRetriesClosedConnectionTests.swift`.
- `engine.health.probe-survives-a-closed-keep-alive` — **[OK]** (#6372) the engine keeps idle connections 20 s, and a probe that fails on a closed or reset connection retries once on a fresh one before the state changes. Tests: `fichero-server/tests/unit/api/test_engine_keep_alive_outlasts_the_probe.py`, `fichero/Tests/Unit/general/App/HeartbeatRetriesClosedConnectionTests.swift`.
- `engine.health.answers-fast-under-load` — **[OK]** (#6372, #5257) health without a library header never waits on a database, a lock or the thread pool, and never opens the library it names; a probe leg over 100 ms is logged with its time. Tests: `fichero-server/tests/unit/api/test_health_while_a_library_opens_5257.py`, `fichero-server/tests/unit/api/test_missing_library_not_created.py`.

### Projects stay served

- `engine.owner-opened-library-is-served` — **[OK]** (#5464) an open project is never refused by the engine it was opened on. Test: `fichero-server/tests/unit/api/test_owner_opened_library_is_served.py`.
- `engine.reconnect-re-registers-open-projects` — **[OK]** (#5468) after a reconnect the open projects are registered again before the change stream resumes. Test: `fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift`.
- `engine.release-keeps-the-project-registered` — **[OK]** (#5563) releasing a project's database (`POST /api/registry/release`, the audited `library.release`) keeps it registered. Test: `fichero-server/tests/unit/api/test_release_project.py`.
- `engine.library-load-state-is-one-machine` — **[OK]** (#3989) a project's load state is held twice: three sets on `LibraryManager` (`loadedLibraryIds`, `loadingLibraryIds`, `libraryIdsAwaitingGrant`) and a view-level `LibraryLoadPhase` worked out again in `LibraryView+FilterAndBatch.swift`. Wanted: one state per project on `LibraryManager` (not loaded, awaiting grant, loading, loaded, failed with its reason), moved only by open, load and close; the view reads it and the three sets are deleted. Built: `LibraryManager.libraryLoadStates` holds one `LibraryLoadState` per project and the three sets are deleted. `LibraryLoadPhase.resolve` takes `loadState(for:)` and a failed state shows its reason in the pane (`loadStateMapsToPhase` in `fichero/Tests/Unit/general/Views/Components/ConnectionPresentationTests.swift`). Tests: `fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift`.
- `engine.library-scope-stopped-on-every-removal` — **[OK]** (#3989; first filed as #4220) a project leaves the open list by more than one path, and `dropLocalLibraryForRemoteHost` (`LibraryManager+Helpers.swift`) removes it without stopping its security scope, which is why `deinit` still has to. Wanted: every removal goes through the one close path that stops the scope. Built: `removeOpenLibraries(_:)` is the one way a project leaves `openLibraries` and stops its security scope; every removal path uses it. Tests: `fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift`.
- `engine.live-updates-pause-ux` — **[PARTIAL]** (#3403) in normal use the "Live updates paused" notice never shows: the change stream reconnects by itself while the engine is ready, and the notice appears only when the engine is not. Built: the stream retries with doubling backoff (1 s, capped at 30 s); a dropped connect after a successful one shows the notice from the second consecutive failure, and the next successful connect clears it (`fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift`). Not built: the builder's ladder does not run that Swift test; the landing runs it.
- `engine.error-detail-reaches-the-caller` — **[OK]** (#3931, #7265) a refusal's reason reaches the person. Built: the taxonomy (`AccessError.classify`, `DenialBody.decode`) and the one `ErrorDetail` body; routes declare their refusals one by one where a client reads the body; a check fails when an operation the app's Swift sources call raises a 4xx sentence the contract does not declare, and 386 operation-status pairs are held in a list that may only shrink (`fichero-server/tests/unit/api/test_structured_refusals_declared_5094.py`, `refusals_undeclared_7265.json`). No Swift site drops the body through `case .undocumented(let statusCode, _)`: each reads the engine's `detail` through `EngineErrorDetail.message(from:)`, by a `refused(statusCode, payload)` on its error type or where it sets its message, and a site read by status (sign-in, the session and health probes) keeps the status beside the words; the count is held at 0 (`fichero-server/tests/unit/api/test_body_dropping_sites_3931.py`). Tests: `fichero/Tests/Unit/general/Models/EngineErrorDetailTests.swift`, `fichero/Tests/Unit/general/Services/BatchServiceErrorTests.swift`, `fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift`, `fichero/Tests/Unit/general/Sharing/AppSignInTests.swift`, `fichero/Tests/Unit/general/Models/SessionStorePhaseTests.swift`.

### Launch in seconds, measured

- `engine.launch.no-engine-call-before-ready` — **[OK]** (#6375) nothing dials the engine before the readiness probe answers. Built: a project opened early is queued and its folder grant runs once the engine is ready; the launch alert and the AI defaults wait on the same state (`fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift`). One gate in the shared client: `EngineReadyMiddleware` holds every request except the health check, pairing and sign-in until `EngineReadyGate` opens, which the readiness probe does when `/api/health` answers from the expected engine; a request waits at most 45 s and then fails as `EngineNotReadyError`, and callers are unchanged (`fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineReadyGateTests.swift`). Also built: the acceptance with a stub engine that listens 3 s late and sees no request before its first health answer (`fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineListensLateTests.swift`).
- `engine.launch.window-asks-again-when-engine-ready` — **[OK]** (#7078) a window that began loading before the engine was ready asks again once it is, and never releases a grant gate that is set. Test: `fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift`.
- `engine.launch.saved-libraries-probed-off-main` — **[OK]** (#7105) saved project paths are checked off the main thread, all at once, for at most 1 s; a path on a volume that has not answered stays saved and opens when it answers. Test: `fichero/Tests/Unit/general/Models/SavedLibraryProbeTests.swift`.
- `engine.launch.tool-stack-not-before-ready` — **[OK]** (#7105, #4690) the engine imports at most 823 modules to answer health; the tools package, the saved MCP servers' tools and the warm-up all load after the readiness signal. Tests: `fichero-server/tests/unit/api/test_lazy_engine_imports.py`, `fichero-server/tests/unit/mcp/test_mcp_tools_load_at_start.py`.
- `engine.launch-path-never-blocks-main` — **[PARTIAL]** (#3979, #3980, #3928) built: the port poll, the sweep and the TLS preparation run off the main thread (`fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift`). Not done: the two main-thread hangs (601 ms, 991 ms) and the 729 ms static-init cost of the 2026-07 trace have not been traced again on a release build; each is fixed or closed with the new trace.
- `engine.launch.budgets-per-step` — **[PARTIAL]** (#7262, #4538, #4441) a launch writes one summary line (`LaunchProfile`, "launch summary": each step's ms against its budget, slowest first), and a step over budget on a release build fails the launch perf test, which runs in the release gate and never in the builder's ladder. Starting budgets (release build, warm disk, three projects), each then held by the ratchet: first frame 1,500 ms from process start; engine spawned 500 ms later; first health 2,000 ms after spawn; ready 1,000 ms later; front project 1,500 ms; all projects 3,000 ms. Built: `LaunchSummary` formats the line and `LaunchProfile` logs it once at `all libraries ready` (`fichero/Tests/Unit/general/App/LaunchSummaryTests.swift`); `scripts/perf_launch_check.py` is red when the log's `launch summary:` line marks a step OVER (`fichero-builder/tests/test_launch_budgets.py`). Not built: the nightly step that launches a release build and hands its log to the script, and the line read on a release build.
- `engine.launch.app-budgets-from-launch-profile` — **[PARTIAL]** (#4441) built: `scripts/perf_launch_check.py` reads one launch log and holds the first window to 3,000 ms, `connect() entry` to 1,000 ms after `applicationWillFinishLaunching`, the ContentView first frame to 1,500 ms from process start, and the front project (1,500 ms) and every project (3,000 ms) after `markReady`; a launch that did not log a milestone is red (`fichero-builder/tests/test_launch_budgets.py`). Not done: the nightly step that launches a build on a check runner and hands its log to the script.
- `engine.launch.engine-health-budget` — **[PARTIAL]** (#7262) built: a perf test starts `main()` twice and holds first health to 8 s and the CPU spent to 1.6 times the import cost (`fichero-server/tests/perf/test_engine_launch_budget_perf.py`). Not done: a green wall-clock figure read on a quiet check runner, and the 2 s first-health budget on a release build.
- `engine.adopting-a-live-engine-is-instant` — **[PARTIAL]** (#5257) built: adopting a running dev engine has no fixed wait, and health answers while a library opens (`fichero-server/tests/unit/api/test_health_while_a_library_opens_5257.py`). Not done: the launch measured again with a dev engine already up (6.1 s before the fix).
- `engine.launch.library-lists-load-on-demand` — **[PARTIAL]** (#5228) a launch asks only for what the first window shows: a project's workflows, comparisons and other lists load when a pane that shows them first appears (today `loadWorkflows` runs at every library load), and a selection replaced during launch is cancelled, not awaited. Measured before: about 350 requests in one launch. Built: a library load no longer asks for workflows (`NoEngineCallBeforeReadyTests.testALibraryLoadAsksForNoWorkflows`; a surface that reads the list sends one when it appears, see `testTheRunWorkflowMenuAsksForWorkflowsOnceAfterALaunchThatDidNot`); the comparison history loads once, on the first comparison surface, and is retried after a failed load (`fichero/Tests/Unit/general/Models/ModelComparisonStoreTests.swift::ModelComparisonHistoryLoadTests`). The document Run Workflow menu, the workflow bar, the artifacts inspector, the schedule and trigger editors (their Workflow picker) and the sidebar (for the row Run Workflow menu and workflow-mirror routing, which read the global list) load the workflows when they appear, through `WorkflowStore.loadWorkflowsIfNeeded` (`NoEngineCallBeforeReadyTests.testTheRunWorkflowMenuAsksForWorkflowsOnceAfterALaunchThatDidNot`). Not done: the current project's comparison rows still load at launch, not when their pane first appears, so a stub engine does see a comparisons request in a launch; a selection replaced during launch is still awaited, not cancelled; the request count of a launch has not been measured again.
- `engine.launch.sidebar-built-once-and-no-focus-churn` — **[GAP]** (#7249) during launch the sidebar group of a project is built at most twice, and no focused value is written more than once a frame. Found, not changed: the workflows observer in `SidebarObservers.swift` rebuilds a group that does not read the workflow store; removing it needs a behaviour test of the build count, which needs a stub library. Built: the Found sentence above is out of date, the workflows observer is gone, because `buildLibraryGroup` reads no workflow store; `armSidebarGroupObservers` arms only the documents, saved-search and conversation chains, and `SidebarBuiltOnceTests.aWorkflowChangeRebuildsNothing` runs it against an in-memory library. Not done: the per-library build count over a launch and the FocusedValue write, which need a launch run.
- `engine.launch-layout-settles` — **[PARTIAL]** (#5628) (owner question pending) a launch never ends in AppKit's "more Update Constraints passes than views" crash. The cause is not found: the one report has no Fichero frame and no repro. Built: a UI test that holds a cold launch in the foreground for 15 s after the library is ready (`fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift::testColdLaunchSettlesFor15Seconds`); it was not run here and does not reproduce the report. Not built: the fix, which needs a repro.

### The build, the bundle and the log

- `engine.dmg-mas-byte-identical-guard` — **[PARTIAL]** (#3982) built: the DMG and the App Store build embed the same staged engine, held by a guard (`fichero-server/tests/unit/scripts/test_embed_phase_one_engine_for_dmg_and_mas_3982.py`); with HOME set to the app's container, the allowed-roots check serves a project in the container's Application Support and one in the person's real Documents, and refuses another app's container (`fichero-server/tests/unit/api/test_owner_opened_library_is_served.py::test_a_project_under_the_container_home_is_served`). Not run: the App Store build itself; the test sets HOME in the engine process.
- `engine.embed-filelist-stays-current` — **[OK]** (#4909, #3993) the embed file list matches the staged engine, and no configuration but App Store is signed with the App Store entitlements. Tests: `fichero-server/tests/unit/scripts/test_check_engine_embed_filelist.py::test_tracked_and_new_untracked_sources_are_listed`, `fichero-server/tests/unit/scripts/test_check_mac_app_store_target.py::test_engine_embed_input_file_list_tracks_source_and_preflight_files` (the list), and `fichero-server/tests/unit/scripts/test_check_mac_app_store_target.py::test_another_configuration_signed_with_the_app_store_entitlements_is_caught` (only App Store is signed with the entitlements).
- `engine.embedded-uitest-carve-out-unified` — **[OK]** (#3968) one predicate, `suppressesBootSideEffectsForUITesting()`, decides what a UI-test launch skips, and a guard fails on a second copy. Test: `fichero-server/tests/unit/scripts/test_check_uitest_boot_gating.py`.
- `engine.llm-no-local-inference-mlx-cycle` — **[OK]** (#4080) the MLX model store never imports local inference. Test: `fichero-server/tests/unit/seams/test_llm_local_inference_no_mlx_cycle_to_spec.py`.
- `engine.bundle-trim-litellm` — **[OK]** (#3929) `litellm` is gone; `botocore` (17 MB) is still in `fichero-server/uv.lock`. Wanted: what pulls it is named, it is dropped when no shipped path calls it, and a test fails if either package returns to the lock. Built: `botocore` is pulled by `boto3` and `s3transfer`, which only `langchain-aws` pulls, and the Bedrock provider builds its model through `init_chat_model("bedrock:...")`, so a shipped path calls it; tests fail if `litellm` returns to the lock or anything but that chain pulls `botocore` (`fichero-server/tests/unit/scripts/test_check_engine_embed_filelist.py`). `botocore` stays: `ai-settings.md` lists `bedrock` among the shipped providers, so a shipped path calls it; the test fails if anything but `boto3` and `s3transfer` pulls it.
- `engine.idle-footprint-ceiling` — **[PARTIAL]** (#4999) an engine with nothing running for five minutes holds under a stated ceiling: torch, spaCy and onnxruntime loaded by a job are released when it ends (measured: 2.3 GB idle). Built: the idle release (`release_idle_embedders`) also drops spaCy's NER and SVO pipelines when none is in use and none was used for the idle spell, and the releaser thread runs while one is held (`fichero-server/tests/unit/knowledge/test_spacy_pipelines_released_idle_4999.py`); the search embedder's process and the Transformers NER pipeline were already released. Not built: the ceiling is a number measured on the iMac from a release build (the idle engine after the release, rounded up to the next 100 MB, plus 20%), written into `fichero-server/tests/perf/test_engine_cold_start_perf.py` as a case that fails above it; torch and onnxruntime stay imported in the process, so their share is in that measurement.
- `engine.log-rotates-by-size` — **[OK]** (#3947) `engine.log` rotates at 10 MB keeping five, by the engine itself, given its path in `FICHERO_ENGINE_LOG_PATH`; a rotated file is never replaced. Test: `fichero-server/tests/unit/core/test_engine_log.py`.
- `engine.logs-pruned-at-launch` — **[OK]** (#3947) at start, rotations past five and logs older than 14 days are deleted, only inside a real `Logs/Fichero` folder. Test: `fichero-server/tests/unit/core/test_engine_log.py`.
- `engine.repeated-log-line-collapses` — **[OK]** (#3947) a repeating log line is written once with a count. Tests: `fichero-server/tests/unit/core/test_log_throttle.py`, `fichero-server/tests/unit/core/test_failure_ledger.py`.

## Build order

Stage 1 comes first because every later step would otherwise be done once per path.

### Stage 1 — One path for each job

#### Step 1.1 — one restart path through the controller (#7244)
- Behaviours: `engine.one-restart-path`
- Tests: fichero/Tests/Unit/general/Services/EngineRestartPolicyTests.swift (new cases in that file: no file outside the controller and the service calls `backendService.stop()` or `.start()`; `restart(reason:)` runs stop, start, health and client re-pointing once), fichero/Tests/Unit/general/Sharing/EngineHostSwitchTests.swift
- Size: M

#### Step 1.2 — one engine start route: the dev scripts run the module (#7247)
- Behaviours: `engine.one-start-route`, `engine.dev-local-starts-its-engine`
- Tests: fichero-builder/tests/test_start_dev_local_engine.py (new cases in that file: no script starts uvicorn on the engine's app), fichero/Tests/Unit/general/Services/DevLocalEngineLauncherTests.swift
- Size: M

#### Step 1.3 — a project's load state in one place, one way out of the open list (#3989)
- Behaviours: `engine.library-load-state-is-one-machine`, `engine.library-scope-stopped-on-every-removal`
- Tests: fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift (new cases in that file: one load state per project, the three sets gone), fichero/Tests/Unit/general/Models/LibrarySecurityScopeBalanceTests.swift
- Size: M

#### Step 1.4 — Use it on a :8765 holder goes through the socket's contract check (#6262)
- Behaviours: `engine.port-8765-use-it-checks-the-contract`
- Tests: fichero/Tests/Unit/general/Services/PortConflictDecisionTests.swift
- Size: S

### Stage 2 — Launch in seconds, measured

#### Step 2.1 — the launch summary line and its budgets (#7262)
- Behaviours: `engine.launch.budgets-per-step`, `engine.launch.app-budgets-from-launch-profile`, `engine.launch.engine-health-budget`, `engine.adopting-a-live-engine-is-instant`
- Tests: fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift, fichero-builder/tests/test_launch_budgets.py, fichero-server/tests/perf/test_engine_launch_budget_perf.py
- Depends on: 1.2
- Size: M

#### Step 2.2 — the remaining launch callers wait for ready (#6375)
- Behaviours: `engine.launch.no-engine-call-before-ready`
- Tests: fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift
- Size: S

#### Step 2.3 — a launch asks only for what the first window shows (#5228)
- Behaviours: `engine.launch.library-lists-load-on-demand`
- Tests: fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift (new cases in that file: a stub engine sees no workflows or comparisons request in a launch with no such pane; opening the pane sends one)
- Depends on: 1.3, 2.2
- Size: M

#### Step 2.4 — the sidebar group is built once per change (#7249)
- Behaviours: `engine.launch.sidebar-built-once-and-no-focus-churn`
- Tests: fichero/Tests/Unit/general/Models/SidebarItemIndexTests.swift (new cases in that file: at most two builds per project in a launch), fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift
- Size: S

#### Step 2.5 — the launch hangs traced again on a release build (#3979)
- Behaviours: `engine.launch-path-never-blocks-main`
- Tests: fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift, fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift
- Depends on: 2.1
- Size: S

### Stage 3 — Hold the line

#### Step 3.1 — a refusal's reason reaches the person through one helper (#3931)
- Behaviours: `engine.error-detail-reaches-the-caller`
- Tests: fichero/Tests/Unit/general/Services/AccessErrorTests.swift, fichero-server/tests/unit/api/test_body_dropping_sites_3931.py (the count of sites, held at 0), fichero-server/tests/unit/api/test_structured_refusals_declared_5094.py
- Depends on: 1.1
- Size: M

#### Step 3.2 — live updates reconnect without a notice (#3403)
- Behaviours: `engine.live-updates-pause-ux`
- Tests: fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift
- Depends on: 1.1
- Size: S

#### Step 3.3 — an idle engine releases what a job loaded (#4999)
- Behaviours: `engine.idle-footprint-ceiling`
- Tests: fichero-server/tests/perf/test_engine_cold_start_perf.py (new case in that file: resident memory five minutes after a job ends)
- Depends on: 2.1
- Size: M

#### Step 3.4 — botocore named, dropped if unused, and pinned out (#3929)
- Behaviours: `engine.bundle-trim-litellm`
- Tests: fichero-server/tests/unit/scripts/test_check_engine_embed_filelist.py (new case in that file: neither package is in the lock)
- Depends on: 1.2
- Size: S

#### Step 3.5 — the App Store build opens a project under its container home (#3982)
- Behaviours: `engine.dmg-mas-byte-identical-guard`
- Tests: fichero-server/tests/unit/scripts/test_embed_phase_one_engine_for_dmg_and_mas_3982.py, fichero-server/tests/unit/api/test_owner_opened_library_is_served.py (new case in that file: a project under the container home is allowed)
- Depends on: 1.2
- Size: S

#### Step 3.6 — the launch layout crash: a repro, then the fix (#5628)
- Behaviours: `engine.launch-layout-settles`
- Tests: fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift (a cold launch settles for 15 s)
- Depends on: 2.1
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | ownership, restart policy, conflict decisions, the sweep, the launch gates | `fichero/Tests/Unit/general/Services/PortConflictDecisionTests.swift`, `StaleEngineSweepTests.swift`, `EngineRestartPolicyTests.swift`, `StartupWorkGateTests.swift` |
| Availability (Swift) | y | a window cannot start the engine; one restart path | `fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift`, `EngineRestartPolicyTests.swift` (Step 1.1) |
| Backend (pytest) | y | health and readiness, one engine per socket, the log, lazy imports | `fichero-server/tests/unit/api/test_health_proves_routes_4874.py`, `test_one_engine_per_socket.py`, `fichero-server/tests/unit/core/test_engine_log.py` |
| MCP | y | attaches, never spawns | `fichero-mcp/tests/test_launcher_attaches.py` |
| CLI | n | the CLI dials an engine; it starts none | n/a |
| Click-around (XCUITest, Mac) | y | a cold launch reaches the project inside its budgets | `fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift` |
| iPhone (iOS) | n | iPhone runs no engine (`transport/transport-http-uds.md`, Stage 3) | n/a |
| iPad | n | as iPhone | n/a |
| Load (#4634) | y | first health, CPU at ready, idle footprint | `fichero-server/tests/perf/test_engine_launch_budget_perf.py`, `test_engine_cold_start_perf.py` |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual | n | nothing to tell beyond "the app opens"; a conflict alert explains itself |
| Contributor | developer docs | y | `docs/contributor_manual/guide/16-the-embedded-engine.md` + this spec |
| AI / agent | MCP tool description | n | n/a |
| Scripter | CLI `--help` | n | n/a |
| Reference | capability/endpoint reference | y | generated (`GET /api/health`) |

## Open questions for the creative director

- **#5628, the launch layout crash (P0, one report, no repro).** Wait for a second crash report or a repro on the
  current macOS, or ship a guard around move-transitioned AppKit controls now? Recommended: wait; keep the issue open
  at P0 with `needs-your-test`, and Step 3.6 starts when a report names the control. A guard written without the
  control is a guess.

Answered from the master plan and the rulings, no longer open: the engine is never kept warm between launches
(question 35, #5272 closed); `litellm` and `botocore` leave the bundle if unused (question 36, Step 3.4); UDS at rest
and the network listener belong to the transport spec (#4037); undeclared refusals are declared route by route where
a client reads the body, with the Swift sites under a shrinking count (#7265, Step 3.1); the launch budgets are
starting values held by a ratchet, not a further ruling.
