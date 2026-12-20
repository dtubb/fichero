# Engine startup and shutdown — Design Spec (#3947, #8258)

> Milestone: engine-startup-lifecycle
> Manual: docs/contributor_manual/guide/16-the-embedded-engine.md

> Design-led (Testing Constitution). **Status: APPROVED - 2026-12-06, reviewed by Fable, approved by the manager on the owner's delegation; revised 2026-12-19 for #8258 (the instant window), on the owner's request**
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
> - The perf method (`harness/performance-sweep.md`, superseded: its `perf-sweep.*` ids now live in
>   `harness/building-fichero-locally.md`): how a launch is captured (`perf-sweep.source.app-log-phases`: the
>   `LaunchProfile` lines read live with `log stream`), the W6 launch workload (`perf-sweep.workload.set`: cold, to
>   `launch-to-engine-ready`, on W1's library) and how a budget becomes a ratcheted figure (`perf-sweep.ratchet.budgets`,
>   `scripts/perf_baseline.json`). This spec names the launch budgets and the milestones they are read from; that spec
>   owns how they are run and held.

## Intent (the design)

The Mac app owns one engine. It starts it once at launch, through one controller
(`Services/EngineLifecycleController.swift`) and one start route (`python -m fichero_server`, which runs `main()` in
`fichero-server/src/fichero_server/__main__.py`); it restarts it through that same controller; and the engine ends
when the app quits (never kept warm between launches: question 35). A window watches the engine's state and never
starts, stops or reconnects it. There is one engine per socket: an engine left by an earlier run is ended at launch,
and an engine that belongs to someone else is the person's choice, never taken or killed silently.

**Show, then refresh (#8258).** The window opens at once with the last-known projects, sidebar and open document,
drawn from a local snapshot the app wrote the last time it had live data; the engine starts in parallel. Each panel
shows its cached content, marked as cached, and swaps to live data panel by panel as the engine answers. There is
never a blank window or a blocking "connecting" screen, and an action that needs the engine waits in a queue or shows
a small inline state on its control, never a modal. Activity Monitor and Mail work this way: they draw what they
had, then refresh it. No model loads at startup; the time to live data is the engine's own start and the front
project's open, and both are cut to what the first window needs.

Launch is measured: every launch step has a budget (the window within 300 ms of process start; live front-project
data within 1.5 s warm and 4 s cold), a launch writes one summary line, and a step over budget on a release build is
a failing test. Nothing calls the engine before it is ready, and a launch asks only for what the first window shows.

The rule for all work in this milestone: one path for each job. A step that needs a start, a restart, a readiness
check or a library close uses the one that exists; no step adds a second one beside it.

## Prior art / best practices

- **A supervised child process**, as launchd and systemd keep one: one owner starts it, restarts it with a bounded
  backoff, and the child exits when its parent is gone (`FICHERO_PARENT_PID`). We adopt this and do not use a
  launch agent, because the engine must never outlive the app (question 35, #5272).
- **Readiness is not liveness** (the Kubernetes probe split): `GET /api/health` answering is "alive"; ready means an
  authenticated call also answers. The app has one probe type for both (`EngineReadinessProbe`). Today that call is
  `GET /api/registry`, which opens `global.fichero`; `engine.launch.ready-without-global-library` makes it a call
  that opens no database (#8258).
- **Show, then refresh** (Activity Monitor, Mail, and the stale-while-revalidate cache rule of HTTP): draw the last
  known state at once, mark it as such, and replace it when fresh data arrives. Adopted for the window (#8258); the
  snapshot is the app's own file, never a copy of a project's database.
- **Budgets held by a ratchet**, as Xcode's launch metrics and web performance budgets do: a number per step, checked
  on a release build, never on a debug build.
- **Folded in from earlier work** (all now deleted or closed; this spec is the one place): the app-owns-the-engine
  design review (#3947: its design landed; what is left is `engine.one-restart-path`), the legacy milestone "Engine -
  Connection & Startup Bulletproofing" (#110), the startup series (#3111, #3945, #4057), the engine start speed-up
  plan, the engine sandbox entitlements plan and the signing ladder (agent-work notes), and the provisioning modes
  review. The launch findings of 2026-11 (#6371, #6372, #6375, #7078, #7105) are the source of the launch behaviours.
  The startup findings of #8258 (two static reviews of the launch path, 2026-12-19, with their file:line evidence
  cited in each behaviour below as "Found") are the source of the instant-window section.
- **Not carried forward:** showing the engine's `starting` list as progress in the connection view (the budgets
  make a multi-second wait the failure, not something to decorate); a three-way ownership type (the two cases cover
  every button that exists); a 1,000-page health perf test (the existing test fails when health waits on a library).

## What the person sees

- **Where it opens:** nothing to open. The main window appears at once with the projects, sidebar and open document
  of the last session, drawn from the launch snapshot; the engine's state is the toolbar item, never a screen over
  the content. Settings › Engine has Restart and the log. A conflict (another engine holds the socket or the port) is
  an alert on the window with its choices.
- **Empty:** a first launch (no snapshot) opens My Project's empty shell at once; its sidebar fills when the engine
  answers. There is no connection view.
- **Loading:** each panel drawn from the snapshot carries a small "cached" mark (the sidebar, the document list, the
  open document's header) and swaps to live data on its own as the engine answers; a panel with nothing cached shows
  its own inline placeholder. An action that needs the engine shows a small spinner on its control and runs when the
  engine is ready. A project that is still loading says so in its pane and never stays there for good.
- **Error:** the cached window stays usable in every failure. An engine past its budget says "Still starting" in the
  toolbar; one that cannot start names why in words in an inline bar with Retry and Quit, only after the automatic
  restarts are spent; a project on a drive that is not connected stays in the sidebar, dimmed, and opens when the
  drive appears; a conflict names who holds the socket and waits for the choice.
- **Acceptance:** on a release build with three projects, the window's first frame, with the snapshot drawn, is within
  300 ms of process start; the front project's live data replaces the cached panels within 1.5 s warm and 4 s cold;
  all three projects are ready within 9 s; no frame of the launch shows a blank content pane or a connecting screen;
  the launch summary line names every step with its time and budget.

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
- `engine.unreplayable-wal-is-set-aside` — **[OK]** (#8041) a DuckDB file whose WAL cannot be replayed (the exact DuckDB internal error, once per file per process) has the WAL renamed to `<name>.wal.unreplayable-<UTC stamp>`, never deleted, and opens again; the log and `/api/health` (`wal_set_aside`) say where it went and that its un-checkpointed writes are dropped. Every migration runner ends in a CHECKPOINT, so a kill after migrating leaves no ALTER in the WAL. Tests: `fichero-server/tests/unit/db/test_wal_poison_recovery.py`.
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
- `engine.error-detail-reaches-the-caller` — **[OK]** (#3931, #7265) a refusal's reason reaches the person. Built: the taxonomy (`AccessError.classify`, `DenialBody.decode`) and the one `ErrorDetail` body; routes declare their refusals one by one where a client reads the body; a check fails when an operation the app's Swift sources call raises a 4xx sentence the contract does not declare, and 386 operation-status pairs are held in a list that may only shrink (`fichero-server/tests/unit/api/test_structured_refusals_declared_5094.py`, `refusals_undeclared_7265.json`). No Swift site drops the body through `case .undocumented(let statusCode, _)`: each reads the engine's `detail` through `EngineErrorDetail.message(from:)`, by a `refused(statusCode, payload)` on its error type or where it sets its message, and a site read by status (sign-in, the session and health probes) keeps the status beside the words; the count is held at 0 (`fichero-server/tests/unit/api/test_body_dropping_sites_3931.py`). Tests: `fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineErrorDetailTests.swift`, `fichero/Tests/Unit/general/Services/BatchServiceErrorTests.swift`, `fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift`, `fichero/Tests/Unit/general/Sharing/AppSignInTests.swift`, `fichero/Tests/Unit/general/Models/SessionStorePhaseTests.swift`.

### Launch in seconds, measured

- `engine.launch.no-engine-call-before-ready` — **[OK]** (#6375) nothing dials the engine before the readiness probe answers. Built: a project opened early is queued and its folder grant runs once the engine is ready; the launch alert and the AI defaults wait on the same state (`fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift`). One gate in the shared client: `EngineReadyMiddleware` holds every request except the health check, pairing and sign-in until `EngineReadyGate` opens, which the readiness probe does when `/api/health` answers from the expected engine; a request waits at most 45 s and then fails as `EngineNotReadyError`, and callers are unchanged (`fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineReadyGateTests.swift`). Also built: the acceptance with a stub engine that listens 3 s late and sees no request before its first health answer (`fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineListensLateTests.swift`).
- `engine.launch.window-asks-again-when-engine-ready` — **[OK]** (#7078) a window that began loading before the engine was ready asks again once it is, and never releases a grant gate that is set. Test: `fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift`.
- `engine.launch.saved-libraries-probed-off-main` — **[OK]** (#7105) saved project paths are checked off the main thread, all at once, for at most 1 s; a path on a volume that has not answered stays saved and opens when it answers. Test: `fichero/Tests/Unit/general/Models/SavedLibraryProbeTests.swift`.
- `engine.launch.tool-stack-not-before-ready` — **[OK]** (#7105, #4690) the engine imports at most 823 modules to answer health; the tools package, the saved MCP servers' tools and the warm-up all load after the readiness signal. Tests: `fichero-server/tests/unit/api/test_lazy_engine_imports.py`, `fichero-server/tests/unit/mcp/test_mcp_tools_load_at_start.py`.
- `engine.launch-path-never-blocks-main` — **[PARTIAL]** (#3979, #3980, #3928) built: the port poll, the sweep and the TLS preparation run off the main thread (`fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift`). Not done: the two main-thread hangs (601 ms, 991 ms) and the 729 ms static-init cost of the 2026-07 trace have not been traced again on a release build; each is fixed or closed with the new trace.
- `engine.launch.budgets-per-step` — **[PARTIAL]** (#7262, #4538, #4441) a launch writes one summary line (`LaunchProfile`, "launch summary": each step's ms against its budget, slowest first), and a step over budget on a release build fails the launch perf test, which runs in the release gate and never in the builder's ladder. Starting budgets (release build, warm disk, three projects), each then held by the ratchet: first frame 1,500 ms from process start; engine spawned 500 ms later; first health 2,000 ms after spawn; ready 1,000 ms later; front project 1,500 ms; all projects 3,000 ms. Built: `LaunchSummary` formats the line and `LaunchProfile` logs it once at `all libraries ready` (`fichero/Tests/Unit/general/App/LaunchSummaryTests.swift`); `scripts/perf_launch_check.py` is red when the log's `launch summary:` line marks a step OVER (`fichero-builder/tests/test_launch_budgets.py`). Not built: the nightly step that launches a release build and hands its log to the script, and the line read on a release build. Was the starting set: #8258 tightens the first frame to 300 ms and adds the live front-project budgets (1.5 s warm, 4 s cold) in `engine.launch.instant-budgets`, which the same summary line and script hold.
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

### The instant window, then live data (#8258)

Found by #8258's two reviews (estimates, not a measured launch; each fix is measured by `engine.launch.instant-budgets`):
no model loads at startup; the time to live data goes to the engine's imports before its socket binds, a second
engine process for TLS on a cache miss, a health answer that opens the shared database and imports scipy, a readiness
call that opens `global.fichero`, a project open that redoes its migrations, and a serial chain after ready.

#### The window from a snapshot

- `engine.launch.window-from-snapshot` — **[GAP]** (#8258) Why: the window is the app's, not the engine's; it can draw what it showed last time before any process starts. The first frame draws the last session from a launch snapshot and waits on nothing else. What is snapshotted, per open project: its name, colour and place in the project list; the sidebar's roots and the children of each expanded folder (id, title, kind, child count); the selected folder's first screen of document rows (id, title, kind, page count, modified date); the open document's tabs, its id, title and last page number; and the selection. Never page text, OCR, entities, conversations, thumbnails of page content, tokens or keys. Where: one file per project under the app's own `Application Support/Fichero/LaunchSnapshots/` (the container's in the App Store build), mode 0600, excluded from backups, never inside the `.fichero` package and never sent to the engine. Fresh: written after a live load of the sidebar or the visible folder (at most once every 5 s) and at quit, atomically (write then rename); it records the app version, the engine's schema version and the time it was taken; one from another app version, or that will not decode, is deleted and the window opens as a first launch, never half-drawn; closing or removing a project deletes its snapshot. Acceptance: with a snapshot on disk and the engine binary missing, the window draws the project list, the sidebar and the open document's header within 300 ms of process start, each marked cached; a snapshot file holds none of the excluded fields (a test decodes it and checks the keys).
- `engine.launch.saved-projects-never-block-first-frame` — **[GAP]** (#8258, #7105) Why: a disconnected drive or a slow cloud volume must not cost the window a second. The first frame takes the saved project list from the snapshot and never waits on the saved-volume probe or a security-scoped bookmark; the probe and the bookmark resolution run after the first frame, off the main thread, and dim a project whose drive does not answer. Found: `FicheroApp.swift:260` runs `restoreSavedLibraries()` in `FicheroApp.init` on the main actor, and `SavedLibraryProbe.swift:37` waits up to 1 s on the caller (`engine.launch.saved-libraries-probed-off-main` moved the checks off the main thread, not the wait); `restoreSavedLibraries()` runs a second time after ready (`LibraryManager+Helpers.swift:127`). Acceptance: with a saved project on a volume that never answers, the first frame is within 300 ms and that project shows dimmed; restore runs once per launch.
- `engine.launch.no-connecting-screen` — **[GAP]** (#8258) Why: a screen that says "connecting" is a blank window with words on it. No pane is ever replaced by a connection or starting view: the engine's state lives in the toolbar item, and each panel shows its cached content with a small "cached" mark, or its own inline placeholder when nothing is cached, and swaps to live data on its own as its first engine answer arrives, one panel at a time. A cached row the live answer no longer has is removed in that swap, never left. Acceptance: a UI test that starts the app against an engine stub which answers 3 s late sees the sidebar and document list drawn (marked cached) before the stub's first answer, no frame with an empty content pane, and each mark gone after its panel's live answer.
- `engine.launch.actions-queue-not-modal` — **[PARTIAL]** (#8258, #6375) Why: a click during launch is the person's intent; it must not be lost or met with a dialog. An action that needs the engine while it starts waits and shows a small spinner on its control; it runs when the engine is ready, and fails inline on that control (with Retry) when the wait ends. Built: `EngineReadyMiddleware` holds every request except health, pairing and sign-in until `EngineReadyGate` opens, for at most 45 s, then fails as `EngineNotReadyError` (`fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineReadyGateTests.swift`). Not built: the spinner on the control, and the inline failure in place of each caller's own alert; no action started during launch shows a modal.

#### The engine's start budget

- `engine.launch.socket-bound-before-routes` — **[GAP]** (#8258, #7105) Why: the client waits on the socket, not on route modules it will not call for seconds. The engine binds its socket and answers `/api/health` ("starting", with the route groups still loading named) before it imports the route groups; the groups the first window calls (registry, library open, documents, auth) mount first and the rest after, and a route group the build's tier hides is never imported. A request to a group still loading waits for it, never 404s. Found: `__main__.py` imports `fichero-server/src/fichero_server/api/main.py` and its about 95 route modules before `uvicorn.Server` takes the socket (`__main__.py:637`), including the release-hidden groups that `register_tiered_routes()` then drops (estimated 1 to 5 s). Acceptance: the engine imports no `fichero_server.api.routes` module before its socket accepts; a release-tier engine never imports a hidden group; `engine.readiness-probe-proves-routes` still holds once every group has loaded.
- `engine.launch.no-tls-prep-in-local-mode` — **[GAP]** (#8258) Why: the local transport is a Unix socket; certificates are for Sharing. With Sharing off, a launch starts one engine process and prepares no TLS material, so a TLS cache miss never delays the window or the engine; TLS is prepared when Sharing is turned on, off the launch path. Found: a cache miss runs a second engine process, `Fichero Server --prepare-local-access` (`EmbeddedBackendService+TLS.swift:146`), before the real engine, and turns the ahead-of-window start off (2.7 to 4.7 s on a first run or after each update). Acceptance: with the TLS cache deleted and Sharing off, a launch spawns exactly one engine process and the launch summary has no TLS step.
- `engine.launch.health-opens-nothing` — **[GAP]** (#8258, #6371) Why: health is the first answer the app waits on; it must cost microseconds. `/api/health` never opens a database (the shared database, `global.fichero` or a project), never imports scipy, numpy or a model runtime, and never runs a subprocess on the event loop; facts that need one of those are computed in the background and reported as "starting" until they are known. The shared database opens without rebuilding its indexes, which are rebuilt only after a WAL replay or a schema change (`engine.unique-indexes-rebuilt-after-wal-replay` keeps that case). Found: every health answer passes `_with_server_proof`, which calls `_sharing_health()` and so `get_app_db()` (`fichero-server/src/fichero_server/api/main.py:2654`), waiting on the open that `engine.launch.health-answers-before-the-rest` meant to keep out of it; the Kraken version check imports `scipy.ndimage` (`fichero-server/src/fichero_server/llm/kraken_runtime.py:819`, reached from `fichero-server/src/fichero_server/api/main.py:2369`); the sharing report runs tailscale (`fichero-server/src/fichero_server/security/sharing_report.py:49-51`); the shared database rebuilds its secondary indexes on every open (`fichero-server/src/fichero_server/db/app.py:201`). Acceptance: the first `/api/health` answer of a fresh engine leaves `scipy` out of `sys.modules`, has opened no DuckDB file and started no subprocess.
- `engine.launch.ready-without-global-library` — **[GAP]** (#8258) Why: readiness proves the engine answers and the token works; it needs no project. Ready is health plus one authenticated call that opens no database; `global.fichero` opens in the background, after the front project's open has started, and a request that needs it waits for it. Found: `EngineReadinessProbe` reads `GET /api/registry` (`EngineReadinessProbe.swift:211`), which waits on the shared database and opens `global.fichero` with its migrations and CHECKPOINT (0.5 to 2 s). Acceptance: a stub that delays the opening of `global.fichero` by 5 s does not delay the readiness probe; the probe's authenticated leg is the one existing probe type (`EngineReadinessProbe`), not a second one.
- `engine.launch.app-store-starts-ahead` — **[GAP]** (#8258, #3749) Why: the App Store build's person waits for the same engine; it should start as early. The App Store build starts its engine ahead of the first window as the DMG build does, without the orphan sweep it may not run; its socket check runs off the main actor. Found: `launchesAheadOfTheWindow` is `false` under `FICHERO_APP_STORE` (`EmbeddedBackendService+Ports.swift:237`), so the engine spawns behind the first window's layout (estimated 2 to 2.6 s). Acceptance: an App Store build's launch summary shows the engine spawned before the first frame, as the DMG build's does; `check_mas_flag_containment` still holds.

#### Opening the front project

- `engine.launch.library-open-skips-done-work` — **[GAP]** (#8258) Why: a project opened yesterday needs no migration today. A project records the schema and maintenance version it was last brought to; an open that finds it current runs no migration, no repair or relativize scan and no open-time CHECKPOINT; each migration runs once per open (none twice); the synced-folder rescan, which hashes files, runs after the open has returned, in the background. An old project still migrates in full, and `engine.unreplayable-wal-is-set-aside`'s rule (a migration run ends in a CHECKPOINT) still holds for the opens that migrate. Found: `migrate_workflow_table`, `migrate_saved_search_table` and `migrate_provider_refs_table` run in `fichero-server/src/fichero_server/db/__init__.py:1188` and again in `fichero-server/src/fichero_server/db/manager.py:289-291`; the open-time CHECKPOINT (`fichero-server/src/fichero_server/db/__init__.py:1233`); `sync_folder.rescan` inside the open (`fichero-server/src/fichero_server/db/manager.py:452`) (0.5 to 6 s, with the size of the project). Acceptance: the second open of an unchanged project runs zero migrations and zero CHECKPOINTs (counted by the test) and returns before the rescan starts; a project at the previous schema version is migrated once.
- `engine.launch.progressive-load-order` — **[PARTIAL]** (#8258, #5228) Why: the person looks at the front project's sidebar first. After ready, work runs in the order the eye reaches it: the front project's roots, then its visible folder's rows, then the side panels (conversations, comparisons, trained models, knowledge counts, saved searches, trash), then the other projects; sign-in, token renewal and the session and identity loads run beside the front project's open, not before it; the sidebar draws as soon as its roots answer, without waiting on the side panels; the readiness poll stays at 50 to 100 ms until ready. Built: the front project loads first and the others after it, concurrently, and the side panels' fetches run concurrently after the visible folder (`LibraryManager+Helpers.swift`, per #8258's reviews); `engine.launch.library-lists-load-on-demand` keeps the workflows out of a launch (`fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift`). Not built: sign-in, renewal, session and identity run in series before the front project's open (`EngineLifecycleController.swift`, `AppState+Readiness.swift`); the front project is marked loaded only after all side-panel fetches; the poll backs off to 250 ms after 1 s (`EmbeddedBackendService+Readiness.swift`).

#### When something goes wrong

- `engine.launch.cached-ui-survives-engine-trouble` — **[GAP]** (#8258, #4064) Why: a slow or crashed engine must not take the person's window away. In every failure the cached window stays drawn and browsable (the sidebar can be expanded as far as the snapshot reaches, the open document's header stays): an engine past its budget shows "Still starting" in the toolbar and nothing else changes; an engine that crashes is restarted by `engine.auto-respawn-bounded-backoff` while the cached panels stay, and only when the restarts are spent an inline bar (not a sheet or a modal) names why with Retry and Quit; a project on a drive that is not connected stays in the list, dimmed, with "Drive not connected", and loads when the drive appears; a panel whose live load fails keeps its cached content with the mark and says so inline. Acceptance: a UI test with an engine stub that exits after its first answer sees the cached sidebar stay drawn through five restarts and then the inline bar, with no modal; a snapshot project on a missing volume is listed dimmed.

#### Measured

- `engine.launch.instant-budgets` — **[GAP]** (#8258, #7262) Why: "instant" is a number or it drifts. `LaunchProfile` emits one signpost per milestone: `window first frame`, `snapshot drawn`, `engine spawned`, `engine socket bound`, `engine healthy`, `engine ready`, `front project roots live`, `front project live` and one `panel live (<name>)` per panel; the launch summary line holds them against these budgets (release build, three projects): first frame with the snapshot drawn under 300 ms from process start; front project live under 1,500 ms warm and under 4,000 ms cold (the first launch after a reboot); all projects under 9,000 ms. `scripts/perf_launch_check.py` is red on a step over budget, as `engine.launch.budgets-per-step` describes, and the perf method (`perf-sweep.ratchet.budgets`) holds the figures as they fall. Acceptance: a launch log missing any of these milestones is red; a log over a budget is red with the step named.
- `engine.launch.startup-timing-test` — **[GAP]** (#8258) Why: the builder cannot launch the Mac app, but it can start the engine; most of #8258's seconds are on the engine side. A pytest the builder's ladder runs starts `python -m fichero_server` on a temporary socket with a small fixture project and checks, in one engine start: no route module is imported before the socket accepts; the first health answer has opened no database and imported no scipy; readiness needs no `global.fichero`; the second open of the project runs no migration and no CHECKPOINT; and wall-clock socket-bound and front-project-open times under ceilings generous enough for a shared runner (the release figures are held by `engine.launch.instant-budgets`, not here). Acceptance: each check fails today on the base for its Found above, and is green once its behaviour is built; a check that cannot run fails, never skips.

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

### Stage 4 — The instant window (#8258)

Measurement first, so every later step shows its seconds; then the engine's start, then the window.

#### Step 4.1 — the instant budgets and the engine startup-timing test (#8258)
- Behaviours: `engine.launch.instant-budgets`, `engine.launch.startup-timing-test`
- Tests: fichero-builder/tests/test_launch_budgets.py (new cases in that file: the new milestones and budgets), test_engine_startup_timing_8258.py (new, under fichero-server/tests/perf)
- Size: M

#### Step 4.2 — health opens nothing, readiness opens no project (#8258)
- Behaviours: `engine.launch.health-opens-nothing`, `engine.launch.ready-without-global-library`
- Tests: test_health_opens_nothing_8258.py (new, under fichero-server/tests/unit/api), fichero/Tests/Unit/general/App/HeartbeatRetriesClosedConnectionTests.swift
- Depends on: 4.1
- Size: M

#### Step 4.3 — the socket binds before the route groups import (#8258)
- Behaviours: `engine.launch.socket-bound-before-routes`
- Tests: fichero-server/tests/unit/api/test_lazy_engine_imports.py (new cases in that file: no route module before the socket accepts; no hidden-tier group in a release tier), fichero-server/tests/unit/api/test_health_proves_routes_4874.py
- Depends on: 4.1
- Size: M

#### Step 4.4 — one engine process, started ahead of the window in both builds (#8258)
- Behaviours: `engine.launch.no-tls-prep-in-local-mode`, `engine.launch.app-store-starts-ahead`
- Tests: fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift (new cases in that file: no TLS step with Sharing off; the App Store build launches ahead of the window)
- Depends on: 4.1
- Size: M

#### Step 4.5 — a current project opens without redoing its migrations (#8258)
- Behaviours: `engine.launch.library-open-skips-done-work`
- Tests: test_library_open_skips_done_work_8258.py (new, under fichero-server/tests/unit/db), fichero-server/tests/unit/db/test_wal_poison_recovery.py
- Depends on: 4.1
- Size: M

#### Step 4.6 — the window from a snapshot, never waiting on a drive (#8258)
- Behaviours: `engine.launch.window-from-snapshot`, `engine.launch.saved-projects-never-block-first-frame`
- Tests: LaunchSnapshotTests.swift (new, under fichero/Tests/Unit/general/Models), fichero/Tests/Unit/general/Models/SavedLibraryProbeTests.swift
- Depends on: 4.1
- Size: M

#### Step 4.7 — panels show cached, then live; no connecting screen (#8258)
- Behaviours: `engine.launch.no-connecting-screen`, `engine.launch.progressive-load-order`
- Tests: fichero/Tests/UI/general/Launch/ColdLaunchReachesLibraryUITests.swift (new cases in that file: a late stub sees cached panels first), fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift
- Depends on: 4.6
- Size: M

#### Step 4.8 — actions queue inline, and the cached window survives engine trouble (#8258)
- Behaviours: `engine.launch.actions-queue-not-modal`, `engine.launch.cached-ui-survives-engine-trouble`
- Tests: fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineReadyGateTests.swift, fichero/Tests/Unit/general/App/BackendDropAutoRestartTests.swift, fichero/Tests/UI/general/Launch/LaunchStabilityUITests.swift (new cases in that file: a crashing stub keeps the cached sidebar)
- Depends on: 4.7
- Size: M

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
| Load (#4634) | y | first health, CPU at ready, idle footprint; the engine startup-timing test (#8258, Step 4.1) | `fichero-server/tests/perf/test_engine_launch_budget_perf.py`, `test_engine_cold_start_perf.py`, `test_engine_startup_timing_8258.py` (Step 4.1) |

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
- **#8258, a shared project in the launch snapshot.** A project served by another person's Mac shows titles that are
  theirs. Snapshot it like a local project (the titles already reach this Mac's screen and memory), or leave it out
  so nothing of theirs rests on this disk? Recommended: leave it out; it draws from live data only, with its own
  inline placeholder. `engine.launch.window-from-snapshot` covers local projects until this is answered.

Answered from the master plan and the rulings, no longer open: the engine is never kept warm between launches
(question 35, #5272 closed); `litellm` and `botocore` leave the bundle if unused (question 36, Step 3.4); UDS at rest
and the network listener belong to the transport spec (#4037); undeclared refusals are declared route by route where
a client reads the body, with the Swift sites under a shrinking count (#7265, Step 3.1); the launch budgets are
starting values held by a ratchet, not a further ruling.
