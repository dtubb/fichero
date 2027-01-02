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
- **Error:** the cached window stays usable, read-only, in every failure. An engine past its budget says "Still starting" in the
  toolbar; one that cannot start names why in words in an inline bar with Retry and Quit, only after the automatic
  restarts are spent; a project on a drive that is not connected stays in the sidebar, dimmed, and opens when the
  drive appears; a conflict names who holds the socket and waits for the choice.
- **Acceptance:** on a release build with three projects, the window's first frame, with the snapshot drawn, is within
  300 ms of process start; the front project's live data replaces the cached panels within 1.5 s warm and 4 s cold;
  all three projects are ready within 9 s; no frame of the launch shows a blank content pane or a connecting screen;
  the launch summary line names every step with its time and budget.

## Behaviors

### One engine, owned by the app

- `engine.owned-by-app-not-window` — **[OK]** (#3945, #3362, #4057) `EngineLifecycleController` is app-scoped and started from `applicationWillFinishLaunching` (`FicheroApp.swift:33`); a window observes `EngineSession` and its scene cannot start or reconnect the engine, so a second window or tab causes no reconnect and no new token. Ownership (`EngineOwnership`: owned-embedded or adopted-external) is one pure function, and an owned engine is stopped on quit. Tests: `fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift`, `fichero/Tests/Unit/general/Views/Components/EngineOwnershipAgreementTests.swift`.
- `engine.one-restart-path` — **[OK]** (#7244) a restart is asked for in one place. Today the controller has `start()`, `retry()` and the supervised restart, and six other places call `backendService.stop()` then `start()` themselves and repeat the reconnect sequence: `EngineSettingsView.restartEngine()`, `ShareSettingsView+StateManagement.swift`, `ShareSettingsView+Blocker.swift`, `ShareLibrarySheet+Sharing.swift`, `SharingAddressFollower.swift` and `EngineHostSwitch.swift`. Two carry the double-start workaround (#5909), four do not. Wanted: one `restart(reason:)` on the controller, called by all six, the copies deleted. Built: `EngineLifecycleController.restart(reason:whileStopped:)` is the one restart and no file outside the controller and `EmbeddedBackendService` calls `backendService.stop()` or `start()`; the six places call it through the `engineRestart` environment value (`EngineStatusToolbarItem.swift`), which `FicheroApp.swift` injects into both the main window and the Settings scene; the host switch writes the host inside `whileStopped`. `restart` ends with the post-health handoff the first connect runs (`handOffToReadyEngine()`: provider keys, MCP secrets, folder grants, library refresh), so a restarted engine is not left keyless or grantless (#8261). Tests: `fichero/fichero-core/Tests/FicheroCoreTests/EngineRestartPolicyTests.swift` (its cases naming app-only types run hosted in `fichero/Tests/Unit/general/Services/EngineRestartControllerTests.swift`), `fichero/Tests/Unit/general/Sharing/EngineHostSwitchTests.swift`.
- `engine.one-start-route` — **[OK]** (#7247) every engine starts through `python -m fichero_server`, so `main()` runs: the keep-alive setting, the log rotation and prune, the one-engine-per-socket check. Today `scripts/start_dev_local_engine.sh`, `scripts/dev_engine.sh` and `scripts/test_dev_engine.sh` start `python -m uvicorn fichero_server.api.uds_transport:app`, which skips all three. Wanted: the scripts call the module; a dev-only need is an argument or environment variable of `main()`; the uvicorn command lines are deleted. Built: `scripts/start_dev_local_engine.sh`, `scripts/dev_engine.sh`, `scripts/test_dev_engine.sh` and `scripts/smoke-release-embedded-backend.sh` start `python -m fichero_server`; no script under `scripts/` names `uvicorn fichero_server`, and the pid file's number is signalled only while that process's command line contains `-m fichero_server`. Tests: `fichero-builder/tests/test_start_dev_local_engine.py`, `fichero/Tests/Unit/general/Services/DevLocalEngineLauncherTests.swift` (the Dev Local app starts its engine through that script).
- `engine.dev-local-starts-its-engine` — **[PARTIAL]** (#7104, #6532) running the Dev Local scheme starts its own engine: when nothing answers on the socket within about 1 s, the app runs `scripts/start_dev_local_engine.sh` from the checkout it was built from, with `FICHERO_PARENT_PID` set so the engine exits with the app, and waits up to 90 s for readiness; a socket that answers starts nothing. Tests: `fichero/Tests/Unit/general/Services/DevLocalEngineLauncherTests.swift`, `fichero-builder/tests/test_start_dev_local_engine.py`. Built for #6532, so a restart leaves a record and a build does not cause one: the Run pre-action (`scripts/dev_engine.sh start`) keeps an engine that answers on the socket and whose working directory is this checkout, whatever Python runs it, and restarts one started in another folder (`test_the_run_pre_action_keeps_this_checkouts_engine_when_its_python_is_outside_the_checkout`, `test_the_run_pre_action_restarts_an_engine_started_in_another_folder`, `scripts/test_dev_engine.sh`); every start and stop appends one line to the engine's log with the checkout, the caller's pid and program name (never its arguments), the app's pid and what became of the previous engine (`test_every_start_and_stop_writes_who_asked_and_what_became_of_the_previous_engine`); a start that finds no working Python appends its line to that log and keeps what was there (`test_no_python_keeps_the_log_it_adds_its_line_to`); an engine that ends writes one "Engine exiting" line to its log naming the signal that stopped it, the parent pid that vanished, or the error it crashed with (`fichero-server/tests/unit/api/test_engine_says_why_it_exits_6532.py`). Not done: a restarted dev engine keeps the launch secret a running app holds, so the app reconnects instead of failing (#6532).
- `engine.mcp-never-spawns-a-second-engine` — **[OK]** (#5512) an MCP client attaches to the running engine and never starts one. Tests: `fichero-server/tests/unit/seams/test_mcp_never_spawns_an_engine_5512.py`, `fichero-mcp/tests/test_launcher_attaches.py`.
- `engine.auto-respawn-bounded-backoff` — **[PARTIAL]** (#4064) an owned engine that drops is restarted up to 5 times with backoff, and the restart says why; the crash-loop guard (more than 3 deaths in 600 s) stops the loop before the fifth try when the engine keeps dying; Retry and Quit show only when the attempts are spent, in the inline bar of `engine.launch.cached-ui-survives-engine-trouble`. Built: the bounded restart and its reason. Built for #8043: the crash-loop guard stops an engine that dies more than 3 times in 600 s (`data.recovery.crash-loop-is-seen` in `architecture/data-layer.md`). Not built: a second restart loop runs in the spawn's `terminationHandler` (`EmbeddedBackendService+Spawn.swift:230`); the spent state is a modal alert (`showBackendDropModal`), which Step 8.1 replaces. Tests: `fichero/Tests/Unit/general/App/BackendDropAutoRestartTests.swift`, `fichero/fichero-core/Tests/FicheroCoreTests/EngineRestartPolicyTests.swift`. Built for #9257: a Retry or Restart Server the person asks for also resets the crash count (`EngineLifecycleController.retry()`; the supervised loop calls `connect(restart: true)` and keeps it).
- `engine.stale-engines-ended-at-launch` — **[OK]** (#3947) at launch the engines a previous run of this build left behind are ended before the new one starts (`StaleEngineSweep.pidsToEnd`), and the engine refuses to start on a socket another engine answers on. Tests: `fichero/fichero-core/Tests/FicheroCoreTests/StaleEngineSweepTests.swift`, `fichero-server/tests/unit/api/test_one_engine_per_socket.py`.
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
- `engine.launch.health-answers-before-the-rest` — **[PARTIAL]** (#6371) health answers before the engine's shared database is open; every other request waits for it behind one gate. Built: the gate (`_wait_for_the_app_database`, `api/main.py:1661`), and the sharing block, which `_sharing_health()` reads from the last background reading without opening the app database or running Tailscale (`api/main.py:2645`; `fichero-server/tests/unit/api/test_health_is_cheap_8258.py`). Not built: a library header naming an existing path that is not a directory still reaches `db_manager.get_database` (`api/main.py:2456`). Retagged from [BROKEN] (2026-12-27 review): the no-header path no longer waits on the database. Closed by `engine.launch.health-opens-nothing` (Step 5.1). Test: `fichero-server/tests/unit/api/test_provider_seed_after_yield.py`. Next test: `test_health_opens_nothing_8258.py`, Step 5.1.
- `engine.app-database-made-once-at-start` — **[OK]** (#6006) the shared database is opened once per engine, whichever thread asks first. Test: `fichero-server/tests/unit/db/test_get_app_db_once_across_threads.py`.
- `engine.reconnect-heartbeat` — **[OK]** (#967, #3106) every 5 s one shared probe (`EngineReadinessProbe`: health, then an authenticated registry read) decides the connection state. Test: `fichero/Tests/Unit/general/App/HeartbeatRetriesClosedConnectionTests.swift`.
- `engine.health.probe-survives-a-closed-keep-alive` — **[OK]** (#6372) the engine keeps idle connections 20 s, and a probe that fails on a closed or reset connection retries once on a fresh one before the state changes. Tests: `fichero-server/tests/unit/api/test_engine_keep_alive_outlasts_the_probe.py`, `fichero/Tests/Unit/general/App/HeartbeatRetriesClosedConnectionTests.swift`.
- `engine.health.answers-fast-under-load` — **[PARTIAL]** (#6372, #5257) health without a library header never waits on a database, a lock or the thread pool, and never opens the library it names; a probe leg over 100 ms is logged with its time. Built: health without a header opens no database, imports no scipy (the Kraken version is read from metadata, `api/main.py:2371`) and runs no tailscale (`test_health_is_cheap_8258.py`). Not built: with a header naming an existing path that is not a directory it calls `db_manager.get_database` (`api/main.py:2456`). Retagged from [BROKEN] (2026-12-27 review). Closed by `engine.launch.health-opens-nothing` (Step 5.1). Next test: `test_health_opens_nothing_8258.py`, Step 5.1. Tests: `fichero-server/tests/unit/api/test_health_while_a_library_opens_5257.py`, `fichero-server/tests/unit/api/test_missing_library_not_created.py`.

### Projects stay served

- `engine.owner-opened-library-is-served` — **[OK]** (#5464) an open project is never refused by the engine it was opened on. Test: `fichero-server/tests/unit/api/test_owner_opened_library_is_served.py`.
- `engine.reconnect-re-registers-open-projects` — **[OK]** (#5468) after a reconnect the open projects are registered again before the change stream resumes. Test: `fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift`.
- `engine.release-keeps-the-project-registered` — **[OK]** (#5563) releasing a project's database (`POST /api/registry/release`, the audited `library.release`) keeps it registered. Test: `fichero-server/tests/unit/api/test_release_project.py`.
- `engine.library-load-state-is-one-machine` — **[OK]** (#3989) a project's load state is held twice: three sets on `LibraryManager` (`loadedLibraryIds`, `loadingLibraryIds`, `libraryIdsAwaitingGrant`) and a view-level `LibraryLoadPhase` worked out again in `LibraryView+FilterAndBatch.swift`. Wanted: one state per project on `LibraryManager` (not loaded, awaiting grant, loading, loaded, failed with its reason), moved only by open, load and close; the view reads it and the three sets are deleted. Built: `LibraryManager.libraryLoadStates` holds one `LibraryLoadState` per project and the three sets are deleted. `LibraryLoadPhase.resolve` takes `loadState(for:)` and a failed state shows its reason in the pane (`loadStateMapsToPhase` in `fichero/Tests/Unit/general/Views/Components/ConnectionPresentationTests.swift`). Tests: `fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift`.
- `engine.library-scope-stopped-on-every-removal` — **[OK]** (#3989; first filed as #4220) a project leaves the open list by more than one path, and `dropLocalLibraryForRemoteHost` (`LibraryManager+Helpers.swift`) removes it without stopping its security scope, which is why `deinit` still has to. Wanted: every removal goes through the one close path that stops the scope. Built: `removeOpenLibraries(_:)` is the one way a project leaves `openLibraries` and stops its security scope; every removal path uses it. Tests: `fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift`.
- `engine.live-updates-pause-ux` — **[PARTIAL]** (#3403) in normal use the "Live updates paused" notice never shows: the change stream reconnects by itself while the engine is ready, and the notice appears only when the engine is not. Built: the stream retries with doubling backoff (1 s, capped at 30 s); a dropped connect after a successful one shows the notice from the second consecutive failure, and the next successful connect clears it (`fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift`). Not built: the builder's ladder does not run that Swift test; the landing runs it.
- `engine.error-detail-reaches-the-caller` — **[PARTIAL]** (#3931, #7265) a refusal's reason reaches the person. Built: the taxonomy (`AccessError.classify`, `DenialBody.decode`) and the one `ErrorDetail` body; routes declare their refusals one by one where a client reads the body; a check fails when an operation the app's Swift sources call raises a 4xx sentence the contract does not declare, and 386 operation-status pairs are held in a list that may only shrink (`fichero-server/tests/unit/api/test_structured_refusals_declared_5094.py`, `refusals_undeclared_7265.json`). No Swift site drops the body through `case .undocumented(let statusCode, _)`: each reads the engine's `detail` through `EngineErrorDetail.message(from:)`, by a `refused(statusCode, payload)` on its error type or where it sets its message, and a site read by status (sign-in, the session and health probes) keeps the status beside the words; the count is held at 0 (`fichero-server/tests/unit/api/test_body_dropping_sites_3931.py`). Tests: `fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineErrorDetailTests.swift`, `fichero/Tests/Unit/general/Services/BatchServiceErrorTests.swift`, `fichero/Tests/Unit/general/Services/AppleScriptBridgeTests.swift`, `fichero/Tests/Unit/general/Sharing/AppSignInTests.swift`, `fichero/Tests/Unit/general/Models/SessionStorePhaseTests.swift`. Downgraded from [OK] (2026-12-27 audit): `test_structured_refusals_declared_5094.py` is red on this base: four operations the app calls raise a 404 sentence the contract does not declare (`get_card_edit_api_recipes_cards_edit_get`, `put_card_edit_api_recipes_cards_edit_put`, `revert_card_edit_api_recipes_cards_edit_delete`, `supply_mcp_server_secrets_api_mcp_servers__server_id__secrets_put`); the shrink-only list is not raised for them, the routes declare the refusal (Step 3.1).

### Launch in seconds, measured

- `engine.launch.no-engine-call-before-ready` — **[PARTIAL]** (#6375) nothing dials the engine before the readiness probe answers. Downgraded from [OK]: the probe opens `EngineReadyGate` when health answers from the expected engine, before its authenticated leg runs (`EngineReadinessProbe.swift:210-212`), so a request can pass the gate while the token is unproven; Step 7.3 opens it after that leg. Built: a project opened early is queued and its folder grant runs once the engine is ready; the launch alert and the AI defaults wait on the same state (`fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift`). One gate in the shared client: `EngineReadyMiddleware` holds every request except the health check, pairing and sign-in until `EngineReadyGate` opens, which the readiness probe does when `/api/health` answers from the expected engine; a request waits at most 45 s and then fails as `EngineNotReadyError`, and callers are unchanged (`fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineReadyGateTests.swift`). Also built: the acceptance with a stub engine that listens 3 s late and sees no request before its first health answer (`fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineListensLateTests.swift`).
- `engine.launch.window-asks-again-when-engine-ready` — **[OK]** (#7078) a window that began loading before the engine was ready asks again once it is, and never releases a grant gate that is set. Test: `fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift`.
- `engine.launch.saved-libraries-probed-off-main` — **[OK]** (#7105) saved project paths are checked off the main thread, all at once, for at most 1 s; a path on a volume that has not answered stays saved and opens when it answers. This covers where the checks run, not the wait: the caller still waits up to 1 s for them, and taking that wait off the first frame is `engine.launch.saved-projects-never-block-first-frame`. Test: `fichero/Tests/Unit/general/Models/SavedLibraryProbeTests.swift`.
- `engine.launch.tool-stack-not-before-ready` — **[PARTIAL]** (#7105, #4690) the engine imports at most 823 modules to answer health; the tools package, the saved MCP servers' tools and the warm-up all load after the readiness signal. Tests: `fichero-server/tests/unit/api/test_lazy_engine_imports.py`, `fichero-server/tests/unit/mcp/test_mcp_tools_load_at_start.py`. Downgraded from [OK] (2026-12-27 audit): `test_lazy_engine_imports.py` is red on this base (6 of its cases and the 823-module budget: the app import pulled 1523 modules, with Quartz, httpx, PIL and defusedxml present before ready), so the behaviour is not held. Test: none new; Step 2.6 first runs the file in the ladder's own environment (if the failures do not reproduce there, this is an environment fix and the tag returns to [OK]), then turns the existing cases green or re-states the budget with the manager's OK. Built (#7225): `format_import.py` no longer imports `formats.w3c_annotation` at module top, so `formats.w3c_annotation` and `formats.iiif_georef` are absent at app import (`test_format_modules_load_on_first_use_not_at_app_import` and a new case in the same file); the route modules load runner, export_service, page_export, provider validation, the node cache, the sources folder and merge proposals on first use (function-local imports, or `lazy_function` where a test patches the name on the route module), and yaml loads on first use in `llm/prompts.py` and `recipes/material_measurements.py`; `test_module_count_budget_at_app_import` (823) and `test_the_route_modules_load_what_they_call_on_first_use_not_at_app_import` are green in `test_lazy_engine_imports.py` on a runner. The tag stays [PARTIAL] until the landing marks it.
- `engine.launch-path-never-blocks-main` — **[PARTIAL]** (#3979, #3980, #3928) built: the port poll, the sweep and the TLS preparation run off the main thread (`fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift`). Not done: the two main-thread hangs (601 ms, 991 ms) and the 729 ms static-init cost of the 2026-07 trace have not been traced again on a release build; each is fixed or closed with the new trace.
- `engine.launch.budgets-per-step` — **[PARTIAL]** (#7262, #4538, #4441) a launch writes one summary line (`LaunchProfile`, "launch summary": each step's ms against its budget, slowest first), and a step over budget on a release build fails the launch perf test, which runs in the release gate and never in the builder's ladder. Starting budgets (release build, warm disk, three projects), each then held by the ratchet: first frame 1,500 ms from process start; engine spawned 500 ms later; first health 2,000 ms after spawn; ready 1,000 ms later; front project 1,500 ms; all projects 3,000 ms. Built: `LaunchSummary` formats the line and `LaunchProfile` logs it once at `all libraries ready` (`fichero/Tests/Unit/general/App/LaunchSummaryTests.swift`); `scripts/perf_launch_check.py` is red when the log's `launch summary:` line marks a step OVER (`fichero-builder/tests/test_launch_budgets.py`). Not built: the nightly step that launches a release build and hands its log to the script, and the line read on a release build. Was the starting set: #8258 tightens the first frame to 300 ms and adds the live front-project budgets (1.5 s warm, 4 s cold) in `engine.launch.instant-budgets`, which the same summary line and script hold.
- `engine.launch.app-budgets-from-launch-profile` — **[PARTIAL]** (#4441) built: `scripts/perf_launch_check.py` reads one launch log and holds the first window to 3,000 ms, `connect() entry` to 1,000 ms after `applicationWillFinishLaunching`, the ContentView first frame to 1,500 ms from process start, and the front project (1,500 ms) and every project (3,000 ms) after `markReady`; a launch that did not log a milestone is red (`fichero-builder/tests/test_launch_budgets.py`). These figures are retired by `engine.launch.instant-budgets` when Step 4.1 lands. Not done: the nightly step that launches a build on a check runner and hands its log to the script.
- `engine.launch.engine-health-budget` — **[PARTIAL]** (#7262) built: a perf test starts `main()` twice and holds first health to 8 s and the CPU spent to 1.6 times the import cost (`fichero-server/tests/perf/test_engine_launch_budget_perf.py`). Not done: a green wall-clock figure read on a quiet check runner, and the 2 s first-health budget on a release build.
- `engine.adopting-a-live-engine-is-instant` — **[PARTIAL]** (#5257) built: adopting a running dev engine has no fixed wait, and health answers while a library opens (`fichero-server/tests/unit/api/test_health_while_a_library_opens_5257.py`). Not done: the launch measured again with a dev engine already up (6.1 s before the fix).
- `engine.launch.library-lists-load-on-demand` — **[PARTIAL]** (#5228) a launch asks only for what the first window shows: a project's workflows, comparisons and other lists load when a pane that shows them first appears (today `loadWorkflows` runs at every library load), and a selection replaced during launch is cancelled, not awaited. Measured before: about 350 requests in one launch. Built: a library load no longer asks for workflows (`NoEngineCallBeforeReadyTests.testALibraryLoadAsksForNoWorkflows`; a surface that reads the list sends one when it appears, see `testTheRunWorkflowMenuAsksForWorkflowsOnceAfterALaunchThatDidNot`); the comparison history loads once, on the first comparison surface, and is retried after a failed load (`fichero/Tests/Unit/general/Models/ModelComparisonStoreTests.swift::ModelComparisonHistoryLoadTests`). The document Run Workflow menu, the workflow bar, the artifacts inspector, the schedule and trigger editors (their Workflow picker) and the sidebar (for the row Run Workflow menu and workflow-mirror routing, which read the global list) load the workflows when they appear, through `WorkflowStore.loadWorkflowsIfNeeded` (`NoEngineCallBeforeReadyTests.testTheRunWorkflowMenuAsksForWorkflowsOnceAfterALaunchThatDidNot`). Not done: the current project's comparison rows still load at launch, not when their pane first appears, so a stub engine does see a comparisons request in a launch; a selection replaced during launch is still awaited, not cancelled; the request count of a launch has not been measured again.
- `engine.launch.sidebar-built-once-and-no-focus-churn` — **[PARTIAL]** (#7249) during launch the sidebar group of a project is built at most twice, and no focused value is written more than once a frame. Found, not changed: the workflows observer in `SidebarObservers.swift` rebuilds a group that does not read the workflow store; removing it needs a behaviour test of the build count, which needs a stub library. Built: the Found sentence above is out of date, the workflows observer is gone, because `buildLibraryGroup` reads no workflow store; `armSidebarGroupObservers` arms only the documents, saved-search and conversation chains, and `SidebarBuiltOnceTests.aWorkflowChangeRebuildsNothing` runs it against an in-memory library. Not done: the per-library build count over a launch and the FocusedValue write, which need a launch run.
- `engine.launch-layout-settles` — **[PARTIAL]** (#5628) (owner question pending) a launch never ends in AppKit's "more Update Constraints passes than views" crash. The cause is not found: the one report has no Fichero frame and no repro. Built: a UI test that holds a cold launch in the foreground for 15 s after the library is ready (`fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift::testColdLaunchSettlesFor15Seconds`); it was not run here and does not reproduce the report. Not built: the fix, which needs a repro.

### The build, the bundle and the log

- `engine.dmg-mas-byte-identical-guard` — **[PARTIAL]** (#3982) built: the DMG and the App Store build embed the same staged engine, held by a guard (`fichero-server/tests/unit/scripts/test_embed_phase_one_engine_for_dmg_and_mas_3982.py`); with HOME set to the app's container, the allowed-roots check serves a project in the container's Application Support and one in the person's real Documents, and refuses another app's container (`fichero-server/tests/unit/api/test_owner_opened_library_is_served.py::test_a_project_under_the_container_home_is_served`). Not run: the App Store build itself; the test sets HOME in the engine process.
- `engine.embed-filelist-stays-current` — **[OK]** (#4909, #3993) the embed file list matches the staged engine, and no configuration but App Store is signed with the App Store entitlements. Tests: `fichero-server/tests/unit/scripts/test_check_engine_embed_filelist.py::test_tracked_and_new_untracked_sources_are_listed`, `fichero-server/tests/unit/scripts/test_check_mac_app_store_target.py::test_engine_embed_input_file_list_tracks_source_and_preflight_files` (the list), and `fichero-server/tests/unit/scripts/test_check_mac_app_store_target.py::test_another_configuration_signed_with_the_app_store_entitlements_is_caught` (only App Store is signed with the entitlements).
- `engine.embedded-uitest-carve-out-unified` — **[OK]** (#3968) one predicate, `suppressesBootSideEffectsForUITesting()`, decides what a UI-test launch skips, and a guard fails on a second copy. Test: `fichero-server/tests/unit/scripts/test_check_uitest_boot_gating.py`.
- `engine.llm-no-local-inference-mlx-cycle` — **[OK]** (#4080) the MLX model store never imports local inference. Test: `fichero-server/tests/unit/seams/test_llm_local_inference_no_mlx_cycle_to_spec.py`.
- `engine.bundle-trim-litellm` — **[OK]** (#3929) `litellm` is gone; `botocore` (17 MB) is still in `fichero-server/uv.lock`. Wanted: what pulls it is named, it is dropped when no shipped path calls it, and a test fails if either package returns to the lock. Built: `botocore` is pulled by `boto3` and `s3transfer`, which only `langchain-aws` pulls, and the Bedrock provider builds its model through `init_chat_model("bedrock:...")`, so a shipped path calls it; tests fail if `litellm` returns to the lock or anything but that chain pulls `botocore` (`fichero-server/tests/unit/scripts/test_check_engine_embed_filelist.py`). `botocore` stays: `ai-settings.md` lists `bedrock` among the shipped providers, so a shipped path calls it; the test fails if anything but `boto3` and `s3transfer` pulls it.
- `engine.idle-footprint-ceiling` — **[PARTIAL]** (#4999) an engine with nothing running for five minutes holds under a stated ceiling: torch, spaCy and onnxruntime loaded by a job are released when it ends (measured: 2.3 GB idle). Built: the idle release (`release_idle_embedders`) also drops spaCy's NER and SVO pipelines when none is in use and none was used for the idle spell, and the releaser thread runs while one is held (`fichero-server/tests/unit/knowledge/test_spacy_pipelines_released_idle_4999.py`); the search embedder's process and the Transformers NER pipeline were already released. Not built: the ceiling is a number measured on the iMac from a release build (the idle engine after the release, rounded up to the next 100 MB, plus 20%), written into `fichero-server/tests/perf/test_engine_cold_start_perf.py` as a case that fails above it; torch and onnxruntime stay imported in the process, so their share is in that measurement.
- `engine.idle-no-repeat-migrations` — **[OK]** (#8468) an idle engine does not reopen the library registry each minute: the snapshot scheduler reads the known libraries through the registry's one open connection (`db_manager`), so its opening work (migrations, maintenance, checkpoint) runs once per process, not once per tick. Test: `fichero-server/tests/unit/db/test_storage_snapshots.py::test_scheduler_ticks_open_the_registry_once_and_list_the_same_libraries`; a registered library whose package is gone is skipped without opening a database: `::test_scheduler_skips_a_missing_library_without_opening_it` (#8413). Built (#8291): the snapshot poll default is 300 s and reads the registry through the one open connection; test `fichero-server/tests/unit/db/test_storage_snapshots.py::test_scheduled_ticks_read_the_registry_through_the_managers_instance`.
- `engine.no-sync-work-on-loop` — **[PARTIAL]** (#8466) a route that does blocking work (database reads, file reads) is a plain `def`, so FastAPI runs it in its threadpool and the event loop keeps answering; an `async def` route holds no blocking call. Built: `GET /api/pages/{page_id}/compare-readers` (`get_compare_readers`) is a plain `def`. Test: `fichero-server/tests/unit/api/test_compare_readers_off_the_loop_8466.py`. Not built: the other `async def` routes are not yet walked for blocking calls.
- `engine.log-rotates-by-size` — **[OK]** (#3947) `engine.log` rotates at 10 MB keeping five, by the engine itself, given its path in `FICHERO_ENGINE_LOG_PATH`; a rotated file is never replaced. Test: `fichero-server/tests/unit/core/test_engine_log.py`.
- `engine.logs-pruned-at-launch` — **[OK]** (#3947) at start, rotations past five and logs older than 14 days are deleted, only inside a real `Logs/Fichero` folder. Test: `fichero-server/tests/unit/core/test_engine_log.py`.
- `engine.repeated-log-line-collapses` — **[OK]** (#3947) a repeating log line is written once with a count. Tests: `fichero-server/tests/unit/core/test_log_throttle.py`, `fichero-server/tests/unit/core/test_failure_ledger.py`.

### The instant window, then live data (#8258)

Found by #8258's two reviews (estimates, not a measured launch; each fix is measured by `engine.launch.instant-budgets`):
no model loads at startup; the time to live data goes to the engine's imports before its socket binds, a second
engine process for TLS on a cache miss, a health answer that opens the shared database and imports scipy, a readiness
call that opens `global.fichero`, a project open that redoes its migrations, and a serial chain after ready. The two
read-only reviews of this section (2026-12-19) tightened the acceptance below; their file:line evidence was checked
against the code before it was written in.

Amends, landing with the step named (the owning spec's text changes in that step's commit, never before):
`transport.starting-is-not-unreachable` (`transport/transport-http-uds.md`) keeps the starting-versus-outage
distinction but moves it to the toolbar item when a snapshot is drawn (Step 7.2); the cached-to-live swap is a
`by-design` identity transition of `observable.wholesale-replacement-only-on-identity-change`
(`harness/observable-data-layer.md`), entered in `scripts/store_wholesale_reload_allowlist.json` (Step 7.2); the
project's version stamp is the one `data.migrations.format-number` (`architecture/data-layer.md`) names, never a second
(Step 5.2).

#### The window from a snapshot

- `engine.launch.window-from-snapshot` — **[GAP]** (#8258) Why: the window is the app's, not the engine's; it can draw what it showed last time before any process starts. The first frame draws the last session from a launch snapshot and waits on nothing else.
  - **What the first frame shows, and so what is snapshotted (an allowlist: the encoder writes these keys and no others).** Per window: the active project's id, the window frame, the sidebar width and which panes are shown. Per project in the list: its stable id (the `KnownLibrary` id the registry holds, never its path, which a move changes), its name, colour, place in the list and whether it is local. Per open local project: the expanded sidebar folders (ids) and, for the roots and each expanded folder, its children (id, title, kind, child count); the selection (ids); the selected folder's sort key, sort direction and filter (the filter's kind and its words); its first screen of document rows (id, title, kind, page count, modified date) and the list's scroll position (the first visible row's id and its offset); the open document's tabs (id, title, kind), its page number, its zoom and its scroll offset on the page; and the reader's placeholder for that page: the page's width and height in points and a 256-pixel-wide greyscale thumbnail of the rendered page, so the largest pane draws the page's shape and layout, not a blank. Never page text, OCR, entities, conversations, a full-size page image, a thumbnail of any page but the open one, tokens, keys or paths on disk.
  - **Shared projects are left out by default.** A project served by another person's Mac is listed by name only (it is in the person's project list) and draws from live data with its own inline placeholder; nothing of its contents is written. Changing that default is an owner question, not a build step.
  - **Where and how big.** One file per project and one for the window under the app's own `Application Support/Fichero/LaunchSnapshots/` (the container's in the App Store build), mode 0600, excluded from backups, never inside the `.fichero` package, never sent to the engine. A project's file is at most 256 KB, the thumbnail included; rows past that bound are left out (first screen first), never a partial row. The whole folder is read and decoded in under 30 ms on the reference Mac (`engine.launch.instant-budgets`).
  - **Fresh.** Written after a live load of the sidebar, the visible folder or the open page (at most once every 5 s per project) and at quit, atomically (write then rename); navigation (expansion, selection, scroll, sort, filter, the open page) is recorded as it happens, independently of whether a network load has finished, so the snapshot never lags what the person did. Each file records its schema version, the app version, the engine host (local, or the adopted engine's contract identity), the signed-in account's id and the time it was taken; a snapshot older than 30 days is still drawn, its cached mark then says "from <date>".
  - **Thrown away, and the window opens as a first launch for that part, never half-drawn:** a file whose schema version is not this app's (any other number, older or newer); a window file from another app version; a file that will not decode, checked per file, so one corrupt project's file is deleted and that project alone draws a placeholder while the rest draw from theirs; every file when the signed-in account or the engine host differs from the one recorded; a project's file when the project is closed, removed from the list, or replaced at the same path by a package with another id; a project's file when its live open is refused for access (revoked grant, revoked sharing), at the refusal; all of them on Start Fresh (Shift at launch).
  - Acceptance: with a snapshot on disk and the engine binary missing, the window draws the project list, the expanded sidebar, the document rows at their scroll position under their sort and filter, and the open document's header with its page placeholder within 300 ms of process start, each marked cached. A test encodes a snapshot of a fixture with every field set and checks the file's keys, at every depth, against the allowlist; one with a shared project finds no row or title of it; one per invalidation rule above shows the file deleted and the first-launch drawing for exactly that part; a fixture that would exceed 256 KB is written at or under the bound.
- `engine.launch.snapshot-store-is-bounded-and-private` — **[GAP]** (#8258) Why: what the first frame is drawn from must hold no more than the first frame shows. The store half of `engine.launch.window-from-snapshot` (Step 6.4): the allowlist of keys, shared projects left out, a file at most 256 KB per project under `Application Support/Fichero/LaunchSnapshots/` at mode 0600 and excluded from backups, and every "thrown away" rule above. Test (to write): `LaunchSnapshotTests.swift` (new).
- `engine.launch.snapshot-is-kept-fresh` — **[GAP]** (#8258) Why: a snapshot that lags what the person did draws the wrong window. The writer half of `engine.launch.window-from-snapshot` (Step 6.5): written after a live load (at most once every 5 s per project), as navigation happens and at quit, atomically; the open page's 256-pixel greyscale thumbnail and no other page's. Test (to write): `LaunchSnapshotWriterTests.swift` (new).
- `engine.launch.saved-projects-never-block-first-frame` — **[GAP]** (#8258, #7105) Why: a disconnected drive or a slow cloud volume must not cost the window a second. The first frame takes the saved project list from the snapshot and builds provisional projects from it without touching a package, a bookmark or a volume; the probe and the bookmark resolution run once, after the first frame, off the main thread, and dim a project whose drive does not answer. The resolved bookmarks reach the engine through the same `FICHERO_LIBRARY_BOOKMARKS` hand-off as today; an engine started ahead of the window before they resolve gets them through the grant call instead, once, not a sweep. Found: `FicheroApp.swift:270` runs `restoreSavedLibraries()` in `FicheroApp.init` on the main actor, and `SavedLibraryProbe.swift:37` waits up to 1 s on the caller (`engine.launch.saved-libraries-probed-off-main` moved the checks off the main thread, not the wait); `restoreSavedLibraries()` runs a second time after ready (`LibraryManager+Helpers.swift:137`). Acceptance: with a saved project on a volume that never answers, the first frame is within 300 ms and that project shows dimmed; restore runs once per launch (counted); a returning person whose snapshot is gone opens the empty shell at once and fills the list from the restore, tested apart from a first launch.

#### Live data, panel by panel

- `engine.launch.no-connecting-screen` — **[GAP]** (#8258) Why: a screen that says "connecting" is a blank window with words on it. No pane is ever replaced by a connection or starting view: the engine's state lives in the toolbar item, and each panel shows its cached content with a small "cached" mark, or its own inline placeholder when nothing is cached. Cached rows are provisional values inside the existing stores (one store per collection, `harness/observable-data-layer.md`), never a second store: the swap reconciles them by id, keeps the selection and the expansion, applies any change event that arrived in between, and removes a cached row the live answer no longer has. Acceptance: a UI test against an engine stub that answers 3 s late records every presentation-state change of the window from launch to the last live answer and asserts the invariant on each one, not by polling: the sidebar and the document list are drawn (marked cached) before the stub's first answer, no recorded state has an empty content pane or a connection view, and each mark is gone after its panel's live answer.
- `engine.launch.progressive-load-order` — **[PARTIAL]** (#8258, #5228) Why: the person looks at the open document and the front project's sidebar first. After ready, work runs in the order the eye reaches it, and visible content always before what is hidden:
  1. the front project's open and roots; sign-in, token renewal and the session and identity loads run beside it, not before it;
  2. the expanded sidebar folders' children and the visible folder's first screen of rows, under the snapshot's sort and filter;
  3. the open document's live page (its rendition, then its text layer), which replaces the snapshot's placeholder;
  4. the side panels that are shown (conversations, comparisons, trained models, knowledge counts, saved searches, trash), one request each;
  5. the panels not shown, only when they first appear (`engine.launch.library-lists-load-on-demand`), and the other projects, front project first, then in list order.
  The sidebar draws as soon as its roots answer, without waiting on the side panels; the front project is marked loaded when steps 1 to 3 have answered; the readiness poll stays at 50 to 100 ms until ready. **A late answer never overwrites newer navigation:** each request carries the navigation generation it was made for (the project, folder, document and page selected when it was sent), and an answer for an older generation is dropped, not drawn. **When each cached mark disappears:** a panel's mark goes when that panel's own live answer is drawn (the sidebar's when the roots and every expanded folder have answered; the document list's when its first screen has answered; the reader's when the live page has drawn); a panel whose live load fails keeps its mark and says so inline (`engine.launch.cached-ui-survives-engine-trouble`); no mark is cleared by a timer. Built: the front project loads first and the others after it, concurrently, and the side panels' fetches run concurrently after the visible folder (`LibraryManager+Helpers.swift`, per #8258's reviews); `engine.launch.library-lists-load-on-demand` keeps the workflows out of a launch (`fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift`). Not built: sign-in, renewal, session and identity run in series before the front project's open (`EngineLifecycleController.swift`, `AppState+Readiness.swift`); the front project is marked loaded only after all side-panel fetches; hidden side panels load at launch; the expanded folders' children and the open document's page are not in the order; no generation guard (`DocumentStore.swift:413-414,440-441` replace the roots, clear the children and select a folder by themselves); the poll backs off to 250 ms after 1 s (`EmbeddedBackendService+Readiness.swift`). Acceptance: a stub with staggered replies (roots 200 ms, children 400 ms, page 600 ms, panels 800 ms) sees the requests in the order above and each mark go with its own answer; a stub that never answers one side panel leaves the rest live and that panel cached; a navigation to another folder while the first folder's answer is delayed draws only the second folder's rows.
- `engine.launch.late-answer-never-overwrites-navigation` — **[GAP]** (#8258) Why: a slow answer must not undo what the person just did. Each request carries the navigation generation it was made for (the project, folder, document and page selected when it was sent), and an answer for an older generation is dropped, not drawn (the guard named in `engine.launch.progressive-load-order`, Step 7.2). Test (to write): `NavigationGenerationTests.swift` (new).
- `engine.launch.actions-queue-not-modal` — **[PARTIAL]** (#8258, #6375) Why: a click during launch is the person's intent; it must not be lost or met with a dialog. While the engine starts, every control whose action calls the engine (the toolbar's actions, a row's context menu, the inspector's edits, import and drop) shows a small spinner on itself and its request waits at the gate; it runs when the engine is ready, and fails inline on that control, with Retry, when the wait ends or the automatic restarts are spent, whichever is first (not after the full 45 s once restarts are spent). A queued action that changes data is sent once: its target is re-checked against the live data first (a document the live answer no longer has fails inline, "no longer here"), and a retry after an ambiguous failure carries the same request id so the engine does not apply it twice. Built: `EngineReadyMiddleware` holds every request except health, pairing and sign-in until `EngineReadyGate` opens, for at most 45 s, then fails as `EngineNotReadyError` (`fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineReadyGateTests.swift`). Not built: the spinner on the control, the inline failure in place of each caller's own alert, the early failure when restarts are spent, the target re-check. Acceptance: a UI test clicks an action during a 3 s late start and sees its spinner then its result, with no modal; with a stub that crashes past its restarts, the queued action fails inline before 45 s.

- `engine.launch.queued-actions-fail-when-restarts-spent` — **[GAP]** (#8258, #6375) Why: a queued action must not wait 45 s for an engine that will not come back. The gate fails the queued requests inline at the moment the automatic restarts are spent (Step 8.3). Test (to write): `EngineReadyGateTests.swift` (new case).
- `engine.launch.queued-action-sent-once` — **[GAP]** (#8258) Why: a retry after an ambiguous failure must not apply a change twice. A retried request carries the same request id (Step 8.3) and the engine answers a repeated id with the first answer and applies nothing again (Step 8.4). Test (to write): `test_request_id_applied_once_8258.py` (new).

#### The engine's start budget

- `engine.launch.socket-bound-before-routes` — **[PARTIAL]** (#8258, #7105) Why: the client waits on the socket, not on route modules it will not call for seconds. The engine binds its socket and answers `/api/health` before it imports the route groups; the groups the first window calls (the readiness endpoint, registry, library open, documents, auth) mount first and the rest after, and a route group the build's tier hides is never imported. While groups import, health answers `status: "starting"` with the groups still loading named in `starting`, never `"unhealthy"`: `"unhealthy"` stays for a group that failed to import, named with its error (`engine.readiness-probe-proves-routes`). A request to a group still loading waits for it, never 404s; a request to a group that failed to import gets 503 with the group named, at once. Route modules imported only to register `@action`s are imported with their group, before that group's routes answer. `EngineReadinessProbe` reads the health body: `"starting"` is not ready (keep polling), `"unhealthy"` is a failed start shown with its reason, and only `"healthy"` with the authenticated leg passing is ready; HTTP 200 alone is not. Found: `__main__.py` imports `fichero-server/src/fichero_server/api/main.py` and its about 95 route modules before `uvicorn.Server` takes the socket (`__main__.py:637`), including the release-hidden groups that `register_tiered_routes()` then drops (estimated 1 to 5 s); `_with_server_proof` sets `"unhealthy"` whenever `_REQUIRED_ROUTES` are not yet served (`api/main.py:2597`, `api/main.py:2670-2672`); the probe classifies on the HTTP status only (`EngineReadinessProbe.swift:188`, `EngineReadinessProbe.swift:255`). Acceptance: the engine imports no `fichero_server.api.routes` module before its socket accepts; health during the imports says `"starting"` and names the groups; a group made to fail its import makes health `"unhealthy"` naming it, and a request to it a 503 naming it; a release-tier engine never imports a hidden group; a Swift test feeds the probe a 200 `"starting"` body and gets not-ready. Built: (#8258), part: a route group the build's feature tier hides is a lazy stand-in (`api/lazy_routes.py`) and its module is not imported at start. Not built: the socket-first order, the `starting` health state and the 503. Test: `fichero-server/tests/unit/api/test_app_import_defers_heavy_modules_8258.py`.
- `engine.launch.no-tls-prep-in-local-mode` — **[PARTIAL]** (#8258) Why: the local transport is a Unix socket; certificates are for Sharing. With Sharing off, a launch starts one engine process and prepares no TLS material: the spawn takes no certificate, key or pins (the TLS material is optional on the spawn path), so a TLS cache miss never delays the window or the engine; TLS is prepared when Sharing is turned on, off the launch path. Found: a cache miss runs a second engine process, `Fichero Server --prepare-local-access` (`EmbeddedBackendService+TLS.swift:146`), before the real engine, and turns the ahead-of-window start off (2.7 to 4.7 s on a first run or after each update); `makeEngineProcess` takes a `RemoteAccessTLSMaterial` unconditionally (`EmbeddedBackendService+Spawn.swift:160`). Acceptance: with the TLS cache deleted and Sharing off, a launch spawns exactly one engine process, passes no `--ssl-certfile`, and the launch summary has no TLS step; turning Sharing on prepares the material and restarts through `engine.one-restart-path`. Built: (#8258): in local socket mode the launch skips the TLS preparation and its second engine process. Test: `fichero/Tests/Unit/general/Transport/EmbeddedBackendServiceStartGuardTests.swift`.
- `engine.launch.health-opens-nothing` — **[PARTIAL]** (#8258, #6371) Why: health is the first answer the app waits on; it must cost microseconds. `/api/health` never opens a database (the shared database, `global.fichero` or a project), never imports scipy, numpy or a model runtime, and never runs a subprocess on the event loop, on every path: with no library header, and with one naming a project that is open, not open, missing, or not a directory. With a library header it reads only a handle that is already open, through a lookup that cannot open (never `db_manager.get_database`), and reports a project that is not open as not open. Facts that need a database, a model runtime or a subprocess (the sharing report, the Kraken version, the tailscale state) are computed in the background once the app database is open and reported as `"starting"` until known; `sharing.health-reports-sharing` still holds, its value `"starting"` until the background report lands. The shared database opens without rebuilding its indexes, which are rebuilt only after a WAL replay or a schema change (`engine.unique-indexes-rebuilt-after-wal-replay` keeps that case). Found (2026-12-27 review, the rest being built): with a library header naming an existing path that is not a directory, `_health_sync` calls `db_manager.get_database` (`fichero-server/src/fichero_server/api/main.py:2456`), and the open-library case reaches it through the thread pool (`api/main.py:2399-2403`). The no-header path is built: `_sharing_health()` reads a cached block (`api/main.py:2645`), the Kraken version comes from metadata without scipy (`api/main.py:2371`), and the shared database rebuilds its indexes only after a WAL replay. Acceptance: with `get_app_db`, `DatabaseManager.get_database` and `subprocess` patched to raise, and with the app database's background open held suspended, `/api/health` answers 200 for each header case above within 50 ms; the first health answer of a fresh engine leaves `scipy` out of `sys.modules`. (The test asserts that health starts and waits for no database work; it does not assert that nothing else in the process has opened one, since the app database's background open starts by itself at `api/main.py:1091-1114`.) Built: (#8258), part: `/api/health` answers from memory, the sharing block and the Kraken version are read without opening a database or importing scipy, and the shared database rebuilds its indexes only after a WAL replay. Next test: `test_health_opens_nothing_8258.py` (the library-header cases), Step 5.1. Tests: `fichero-server/tests/unit/api/test_health_is_cheap_8258.py`, `fichero-server/tests/unit/api/test_health_reports_sharing_to_spec.py`. *Note (#9433):* `api/main.py` only registers the agent-client router (its route list and import line); `/api/health` is unchanged. *Note (#9433):* the library gates in `api/main.py` call `user_within_agent_limit`; startup is unchanged. *Note (#9534):* `api/main.py` registers the working-reading router on two existing lines (no line added); `/api/health` and startup are unchanged.
- `engine.launch.ready-without-global-library` — **[GAP]** (#8258) Why: readiness proves the engine answers and the token works; it needs no project. Ready is health `"healthy"` plus one authenticated `GET /api/ready`, which opens no database: it is behind the same authentication as every route, accepts the launch's bootstrap secret checked in memory (a session or device token, whose check reads the app database, waits for it as today), is exempt from `_wait_for_the_app_database` only for that bootstrap caller, and answers `{"ready": true, "routes_pending": [...]}`. `EngineReadyGate` opens when the authenticated leg passes, not on health alone. The after-ready warm-up and the MCP tool load fire on the first 200 from `GET /api/ready` (the signal `_observe_first_registry_200` gives today, renamed with its reader), so they neither stall nor start before the app is ready. `global.fichero` opens in the background, after the front project's open has started, and a request that needs it waits for it: `POST /api/library` registers the known library from a background task, so the front project's open never waits on `global.fichero`. Found: `EngineReadinessProbe` reads `GET /api/registry` (`EngineReadinessProbe.swift:211`), which waits on the shared database and opens `global.fichero` with its migrations and CHECKPOINT (0.5 to 2 s); the probe opens `EngineReadyGate` after health and before that leg (`EngineReadinessProbe.swift:210`); `_observe_first_registry_200` fires only on `GET /api/registry` 200 (`fichero-server/src/fichero_server/api/main.py:1673-1691`), the signal `_warm_after_ready` waits on (`api/main.py:1214`); `POST /api/library` calls `_register_known_library`, which opens `global.fichero` synchronously (`fichero-server/src/fichero_server/api/routes/library/core.py:52-57`, `core.py:173`). Acceptance: a stub that delays the opening of `global.fichero` by 5 s delays neither the readiness probe nor `POST /api/library`; `/api/ready` without a token is 401; the warm-up starts after the first `/api/ready` 200 and never before; no request but health, pairing and sign-in passes the gate before the authenticated leg; the probe's authenticated leg is the one existing probe type (`EngineReadinessProbe`), not a second one.
- `engine.launch.library-open-skips-done-work` — **[PARTIAL]** (#8258) Why: a project opened yesterday needs no migration today. A project records, in the one stamp `data.migrations.format-number` names, the format number and the maintenance level it was last brought to; the stamp is committed in the same transaction as the last migration step it covers and the CHECKPOINT runs after that commit, so a kill before the commit leaves the old stamp and the next open runs the rest again (every migration step is safe to run twice), and a kill between the commit and the CHECKPOINT leaves a WAL that replays the step and the stamp together. The format row itself is built by `architecture/data-layer.md` Step 4.1 (#8075); Step 5.2 adds the maintenance level to it and builds no second stamp. Each open-time backfill (page text repair, package paths, packed word index, image marker repair) records its own complete marker, so a current stamp never skips a backfill that was interrupted half-way. An open that finds the stamp current and every backfill marked complete and replayed no WAL runs no migration, no repair or relativize scan, no index rebuild and no open-time CHECKPOINT; an open that replayed a WAL still rebuilds the indexes (`engine.unique-indexes-rebuilt-after-wal-replay`) and checkpoints. Each migration runs once per open (none twice). An old project still migrates in full, and `engine.unreplayable-wal-is-set-aside`'s rule (a migration run ends in a CHECKPOINT) holds for the opens that migrate. Found: `migrate_workflow_table`, `migrate_saved_search_table` and `migrate_provider_refs_table` run in `fichero-server/src/fichero_server/db/__init__.py:1198` and again in `fichero-server/src/fichero_server/db/manager.py:295-297`; the open-time CHECKPOINT (`fichero-server/src/fichero_server/db/__init__.py:1240`) (0.5 to 6 s, with the size of the project); no stamp exists yet (`data.migrations.format-number` is [GAP]). Acceptance: the second open of an unchanged project runs zero migrations, zero index rebuilds and zero CHECKPOINTs (counted by the test); a project one format behind is migrated once; a migration added to the list (a test registers one) runs on the next open of a current project and only then; an open killed after the first of two migrations (the test raises in the second) leaves the old stamp, and the next open finishes the second and stamps; an open after a WAL replay rebuilds the indexes even with a current stamp. **Not built 2026-12-24:** the source-model commits (#5395, #8185) add the `PackedWord` table to `Database._all_schema_models` and tidy `_filtered`, and add one open-time step to `db/manager.py` (the packed word index backfill, beside the page text repair); none of this stamps or skips work, so this bullet is unchanged. Its cited lines are corrected to where the code now is. *Built (#8457):* `db/manager.py::_stop_jobs` also releases the library's kept Activity checkpoint reader on close (`activity.list-under-a-second`). *Tests:* `test_list_under_a_second_8457.py`. **Not built 2026-12-24 (#8583):** the folder-descendants read in `db/__init__.py` now runs under the library lock; this bullet is unchanged. Built: (#8258), part: the workflow, saved-search and provider-refs migrations run once per library open. Not built: the stamp (Step 5.2) and the skip with the backfill markers (Step 5.5). Test: test_open_runs_each_migration_once_8258.py in the db unit tests. Test (to write): `test_library_maintenance_stamp_8258.py` (Step 5.2) and `test_library_open_skips_done_work_8258.py` (Step 5.5, including an interrupted backfill that resumes with a current stamp). **Not built (#8310):** the open's seed of the built-in document prototypes (`_seed_builtin_document_prototypes` in `db/__init__.py`) now reads only the seeded and shipped keys and saves the changed rows in one batch; this bullet is unchanged. *Note (#9508):* `db/__init__.py` changed in three ingest dedup queries (`:2079`, `:2101`, `:2131`: source sizes, source stamps and dedup keys), which now skip a parent row marked `pages_incomplete` (its pages are not skipped), and in `transaction()` (`:2378`), which rolls the outermost transaction back on any exit, an interrupt included, and releases its gate, so the next file starts on a clean connection. Tests: `runner.import.a-failed-pdf-leaves-nothing` (in `compute/runner-reliability.md`) and the interrupt test named in `architecture/data-layer.md` Step 1.8. Not proven: a long PDF's page batches within the project's memory share with 16 projects open (`[PARTIAL]` of the PDF import: owed, the five-book import).
- `engine.launch.rescan-after-open` — **[GAP]** (#8258) Why: hashing a synced folder's files is not what the first window waits for. The synced-folder rescan runs after the project's open has returned, in the background, keeping `rescan(..., hold=True)`: what it finds waits for the launch alert and nothing starts by itself (#6584). Found: `sync_folder.rescan` runs inside the open (`fichero-server/src/fichero_server/db/manager.py:454`). Acceptance: the open of a project with a synced folder returns before the rescan starts (the test holds the rescan and sees the open answer); what the rescan then finds is held for the launch alert, as today.
- `engine.launch.app-store-starts-ahead` — **[PARTIAL]** (#8258, #3749) Why: the App Store build's person waits for the same engine; it should start as early. The App Store build starts its engine ahead of the first window as the DMG build does, without the orphan sweep it may not run; its socket check runs off the main actor; the bookmarks resolved at the previous quit are handed to the spawn so the post-ready grant sweep stays off the critical path. Found: the launch predicate used to be `false` under `FICHERO_APP_STORE`, so the engine spawned behind the first window's layout (estimated 2 to 2.6 s). Acceptance, two legs: a unit test of the launch predicate under `FICHERO_APP_STORE` (the builder runs it), and a real launch of the signed, sandboxed App Store build (not a simulated HOME) on the reference Mac, with Sharing off and then on, whose launch summary shows the engine spawned before the first frame, the bookmarks restored and a project in the person's Documents opened; that leg is the release gate's (the manager runs it), recorded with its log. `check_mas_flag_containment` still holds. Built: (#8258), part: the App Store build launches the engine ahead of the window and the ready transition restores saved libraries only when the launch did not (`LibraryManager.restoreSavedLibrariesAtLaunch`). Test: `fichero/Tests/Unit/general/Models/LibraryManagerTests.swift`. Not built: the signed App Store launch leg.

#### When something goes wrong

- `engine.launch.cached-ui-survives-engine-trouble` — **[GAP]** (#8258, #4064) Why: a slow or crashed engine must not take the person's window away. In every failure the cached window stays drawn and browsable, read-only: the sidebar can be expanded as far as the snapshot reaches, the document list scrolls and sorts within its cached rows, the open document's header and page placeholder stay; a control that would change data is disabled with the reason on hover. Each failure has one inline state, never a sheet or a modal:
  - an engine past its budget: "Still starting" in the toolbar, nothing else changes;
  - an engine that crashes: restarted by `engine.auto-respawn-bounded-backoff` while the cached panels stay; one restart loop only (the controller's), and only when the restarts are spent an inline bar names why with Retry and Quit; queued actions fail inline at that moment;
  - an engine that is incompatible (its contract identity differs, or it refuses the app's version): the inline bar says which version each side is, with Quit and, when another engine holds the socket, `engine.live-socket-is-a-user-decision`'s choices;
  - an engine binary that is missing: the inline bar says the app is damaged and to reinstall, with Quit;
  - a project that fails to open (corrupt, a newer format, refused access): its cached sidebar and rows stay with the mark, and its pane says why inline with Retry; the other projects go live;
  - a project on a drive that is not connected: stays in the list, dimmed, "Drive not connected", and loads when the drive appears;
  - a panel whose live load fails or never answers: keeps its cached content with the mark and says so inline, with Retry on the panel.
  Found: the spent-restarts state raises a modal alert (`appState.showBackendDropModal`, `FicheroApp.swift:353`, `LibraryWindow.swift:348`); a second restart loop sits in the spawn's `terminationHandler` (`EmbeddedBackendService+Spawn.swift:230`); `crashLoopWindow` is 60 s (`EmbeddedBackendService.swift:147`), so an engine that crashes every 61 s or more is restarted forever. Acceptance: with a test-only backoff of 50 ms, a UI test with an engine stub that exits after its first answer sees the cached sidebar stay drawn through five restarts and then the inline bar, with no modal; one test per state above with a stub that produces it (late, crashing, wrong contract, missing binary, a project whose open fails, a missing volume, a panel that never answers) sees the cached content stay and that state's inline words.

#### Measured

- `engine.launch.instant-budgets` — **[GAP]** (#8258, #7262) Why: "instant" is a number or it drifts. `LaunchProfile` emits one signpost per milestone: `window first frame`, `snapshot drawn`, `engine spawned`, `engine socket bound`, `engine first health`, `engine ready` (the authenticated leg passed), `first critical route` (the front project's roots answered 200), `front project live` (steps 1 to 3 of `engine.launch.progressive-load-order` drawn), `all projects live` and one `panel live (<name>)` per panel; a launch in which a project fails still writes its summary, with that project's step marked FAILED. The launch summary line holds them against these budgets, starting values that the ratchet (`perf-sweep.ratchet.budgets`) then holds as they fall:

  | Phase (from) | Warm | Cold |
  |---|---|---|
  | first frame, snapshot drawn (process start) | 300 ms | 300 ms |
  | engine spawned (process start) | 50 ms | 150 ms |
  | socket bound (spawn) | 300 ms | 1,200 ms |
  | first health (spawn) | 350 ms | 1,300 ms |
  | authenticated readiness (spawn) | 450 ms | 1,500 ms |
  | first critical route (spawn) | 1,000 ms | 3,000 ms |
  | front project live (process start) | 1,500 ms | 4,000 ms |
  | all projects live (process start) | 9,000 ms | 9,000 ms |

  Where: a release build on the reference Mac (the release gate's iMac, the machine `engine.idle-footprint-ceiling` is measured on), on W1's library from `perf-sweep.workload.set` plus two smaller projects, Sharing off. Cold is the first launch after a reboot; warm is a launch within five minutes of a quit of the same build. Each figure is the median of five launches, the 90th percentile printed beside it. These replace the starting set of `engine.launch.budgets-per-step` and `engine.launch.app-budgets-from-launch-profile` (first frame 1,500 ms, first health 2,000 ms after spawn, front project 1,500 ms and all projects 3,000 ms after ready, first window 3,000 ms), which are retired when this lands; the 8 s first-health ceiling of `engine.launch.engine-health-budget` stays a perf-tier backstop, not a budget. `scripts/perf_launch_check.py` takes `--mode warm|cold` and is red on a step over its budget for that mode. Acceptance: a launch log missing any of these milestones is red; a log over a budget is red with the step and the mode named; a log of a launch with a failed project is read, not refused.
- `engine.launch.startup-timing-test` — **[GAP]** (#8258) Why: the builder cannot launch the Mac app, but it can start the engine; most of #8258's seconds are on the engine side. A pytest in the unit tier (test_engine_startup_timing_8258.py, new, each deterministic check `xfail(strict=True)` naming the step that makes it pass (5.1, 5.5, 6.1, 7.1) so the ladder stays green and each of those steps removes its own mark, under `fichero-server/tests/unit/api`, which the builder's ladder runs; `scripts/verify_python.sh` leaves `tests/perf` out) starts `python -m fichero_server` on a temporary socket with a fixture project the test makes (three folders, 50 one-page documents) and checks, in one engine start: no route module is imported before the socket accepts; the first health answer has opened no database and imported no scipy; `/api/ready` answers with `global.fichero` held closed; the second open of the project runs no migration and no CHECKPOINT; and the wall-clock phases spawn to socket bound, spawn to first health, spawn to ready and spawn to first critical route (the fixture's roots) are each logged and held under ceilings for a shared runner: 3 s, 3 s, 5 s and 8 s. The release figures are `engine.launch.instant-budgets`', not these. Acceptance: each deterministic check has its own negative control in the test (the condition forced on, the check seen red); a check that cannot run fails, never skips; the test's phase figures are printed so a run's log shows them.

## Build order

Stage 1 comes first because every later step would otherwise be done once per path. The stage numbers are the waves: every step in a wave can be built at once, and a step names in `After:` only steps of an earlier wave, or one in its own wave that shares a file with it (the reason is in brackets). `After:` and `Depends on:` name the same local steps; a step in another spec is named in `After:` only. Two waves never overlap, so a file two waves edit is edited in order. A step marked "manager step" has a half a jailed worker cannot finish (a measurement on the reference Mac, a signed launch, a builder setting); the worker half is its test, the manager half is the run and its log in the issue.

### Stage 1 — One path for each job

#### Step 1.1 — one restart path through the controller (#7244)
- Status: done
- Behaviours: `engine.one-restart-path`
- Tests: fichero/fichero-core/Tests/FicheroCoreTests/EngineRestartPolicyTests.swift (new cases in that file: no file outside the controller and the service calls `backendService.stop()` or `.start()`; `restart(reason:)` runs stop, start, health, client re-pointing and the post-health handoff once), fichero/Tests/Unit/general/Sharing/EngineHostSwitchTests.swift
- Files: fichero/fichero/Services/EngineLifecycleController.swift, fichero/fichero/Views/Settings/Engine/EngineSettingsView.swift, fichero/fichero/Services/EngineHostSwitch.swift
- Done when: done (EngineRestartPolicyTests.swift and EngineHostSwitchTests.swift assert it)
- Size: M

#### Step 1.2 — a restarted dev engine hands the running app the secret it holds (#7247)
- Status: open
- Behaviours: `engine.dev-local-starts-its-engine`
- Tests: fichero-builder/tests/test_start_dev_local_engine.py (new case in that file: a restarted dev engine hands the running app the secret it already holds, #6532), fichero/Tests/Unit/general/Services/DevLocalEngineLauncherTests.swift
- Files: scripts/start_dev_local_engine.sh, scripts/dev_engine.sh, fichero-server/src/fichero_server/security/launch_secret.py, fichero-builder/tests/test_start_dev_local_engine.py
- Done when: test_start_dev_local_engine.py has a case that a restarted dev engine hands the running app the secret it already holds (#6532), and DevLocalEngineLauncherTests.swift stays green. (`engine.one-start-route` is built and tested: no script runs uvicorn on the engine's app.)
- Size: S

#### Step 1.3 — a project's load state in one place, one way out of the open list (#3989)
- Status: done
- Behaviours: `engine.library-load-state-is-one-machine`, `engine.library-scope-stopped-on-every-removal`
- Tests: fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift (new cases in that file: one load state per project, the three sets gone), fichero/Tests/Unit/general/Models/LibrarySecurityScopeBalanceTests.swift
- Files: fichero/fichero/Views/Library/LibraryView+FilterAndBatch.swift, fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift
- Done when: done (LaunchWindowLoadTests.swift and LibrarySecurityScopeBalanceTests.swift assert it)
- Size: M

#### Step 1.4 — Use it on a :8765 holder goes through the socket's contract check (#6262)
- Status: done
- Behaviours: `engine.port-8765-use-it-checks-the-contract`
- Tests: fichero/Tests/Unit/general/Services/PortConflictDecisionTests.swift
- Files: fichero/fichero/Services/EmbeddedBackendService+Ports.swift
- Done when: done (PortConflictDecisionTests.swift asserts it)
- Size: S

### Stage 2 — Launch in seconds, measured

#### Step 2.1 — the launch summary line and its budgets (#7262)
- Status: open
- Behaviours: `engine.launch.budgets-per-step`, `engine.launch.app-budgets-from-launch-profile`, `engine.launch.engine-health-budget`, `engine.adopting-a-live-engine-is-instant`
- Tests: fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift, fichero-builder/tests/test_launch_budgets.py, fichero-server/tests/perf/test_engine_launch_budget_perf.py
- Files: scripts/perf_launch_check.py, fichero-builder/tests/test_launch_budgets.py, fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift
- Done when: test_launch_budgets.py and test_engine_launch_budget_perf.py fail above a budget on a release build, and LaunchPerformanceUITests prints the one launch summary line with each step's time and budget. Manager step: the worker writes the checks; the manager records the release-build figures on the reference Mac in the issue.
- Size: M

#### Step 2.3 — a launch asks only for what the first window shows (#5228)
- Status: open
- Behaviours: `engine.launch.library-lists-load-on-demand`
- Tests: fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift (new cases in that file: a stub engine sees no workflows or comparisons request in a launch with no such pane; opening the pane sends one)
- Files: fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift, fichero/fichero/Models/LibraryManager.swift
- After: Step 1.3 (done)
- Depends on: 1.3
- Done when: NoEngineCallBeforeReadyTests: a stub engine sees no workflows or comparisons request in a launch with no such pane, and opening the pane sends one
- Size: M

#### Step 2.4 — the sidebar group is built once per change (#7249)
- Status: open
- Behaviours: `engine.launch.sidebar-built-once-and-no-focus-churn`
- Tests: fichero/Tests/Unit/general/Models/SidebarBuiltOnceTests.swift (new cases in that file: at most two builds per project over a launch), fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift
- Files: fichero/Tests/Unit/general/Models/SidebarBuiltOnceTests.swift, fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift, fichero/fichero/Views/Sidebar/Components/SidebarObservers.swift (only where the count shows a repeated build or a focused value written twice a frame)
- After: Step 2.1 (shares LaunchPerformanceUITests.swift)
- Depends on: 2.1
- Done when: SidebarBuiltOnceTests: at most two builds per project in a launch; LaunchPerformanceUITests shows no repeated focused-value write
- Size: S

#### Step 2.5 — the launch hangs traced again on a release build (#3979)
- Status: open
- Behaviours: `engine.launch-path-never-blocks-main`
- Tests: fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift, fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift
- Files: fichero/fichero/FicheroApp.swift, fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift
- Done when: a release-build trace of the launch is attached to the issue and each main-thread hang over 250 ms is fixed or closed with it; StartupWorkGateTests and LaunchPerformanceUITests stay green. Manager step: the manager takes the release-build trace and names each hang; the worker fixes the ones named.
- Size: S

#### Step 2.6 — the app import stays inside its module budget until the engine is ready (#7105)
- Status: open
- Behaviours: `engine.launch.tool-stack-not-before-ready`
- Tests: fichero-server/tests/unit/api/test_lazy_engine_imports.py, fichero-server/tests/unit/mcp/test_mcp_tools_load_at_start.py
- Files: fichero-server/src/fichero_server/api/main.py, fichero-server/tests/unit/api/test_lazy_engine_imports.py
- Done when: first, test_lazy_engine_imports.py is run in the ladder's own environment and the result recorded in the issue: if the 7 failures do not reproduce there, the tag returns to [OK] and the step closes as an environment fix; if they do, the file passes in full (no Quartz, httpx, PIL or defusedxml before ready; module count within the stated budget, never raised) and test_mcp_tools_load_at_start.py passes
- Size: M

### Stage 3 — Hold the line

#### Step 3.1 — a refusal's reason reaches the person: the card routes declare their refusal (#3931)
- Status: open
- Behaviours: `engine.error-detail-reaches-the-caller`
- Tests: fichero/fichero-core/Tests/FicheroCoreTests/AccessErrorTests.swift, fichero-server/tests/unit/api/test_body_dropping_sites_3931.py (the count of sites, held at 0), fichero-server/tests/unit/api/test_structured_refusals_declared_5094.py
- Files: fichero-server/src/fichero_server/api/routes/system/recipe_cloud_cap.py (the card routes near line 650: four `responses=` declarations of ErrorDetail), fichero-server/tests/unit/api/test_structured_refusals_declared_5094.py, fichero-server/tests/contracts/openapi.json, docs/contributor_manual/api-reference/openapi.json, fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json (regenerated)
- After: Step 1.1
- Depends on: 1.1
- Done when: test_structured_refusals_declared_5094.py passes (the four named operations declare their 404 as ErrorDetail; the shrink-only list is not raised) and test_body_dropping_sites_3931.py stays at 0
- Size: S

#### Step 3.2 — live updates reconnect without a notice (#3403)
- Status: open
- Behaviours: `engine.live-updates-pause-ux`
- Tests: fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift
- Files: fichero/fichero/Services/LibraryChangeStream.swift, fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift
- After: Step 1.1
- Depends on: 1.1
- Done when: ChangeStreamReconnectRegistersLibraryTests passes on the builder's ladder and a stream that reconnects while the engine is ready shows no notice. Manager step (half): that the ladder runs this Swift test is a builder setting, set by the manager; the worker adds any missing no-notice case.
- Size: S

#### Step 3.3 — an idle engine releases what a job loaded (#4999)
- Status: open
- Behaviours: `engine.idle-footprint-ceiling`
- Tests: fichero-server/tests/perf/test_engine_cold_start_perf.py (new case in that file: resident memory five minutes after a job ends)
- Files: fichero-server/tests/perf/test_engine_cold_start_perf.py, fichero-server/src/fichero_server/knowledge
- Done when: test_engine_cold_start_perf.py has a case that fails when resident memory five minutes after a job ends is above the measured ceiling. Manager step (half): the ceiling is measured on the reference Mac by the manager and recorded in the issue; the worker writes the case.
- Size: M

#### Step 3.4 — botocore named, dropped if unused, and pinned out (#3929)
- Status: done
- Behaviours: `engine.bundle-trim-litellm`
- Tests: fichero-server/tests/unit/scripts/test_check_engine_embed_filelist.py (new case in that file: neither package is in the lock)
- Files: fichero-server/uv.lock, fichero-server/tests/unit/scripts/test_check_engine_embed_filelist.py
- Depends on: 1.2
- Done when: done (test_check_engine_embed_filelist.py passes; botocore stays, named as the langchain-aws chain)
- Size: S

#### Step 3.5 — the App Store build opens a project under its container home (#3982)
- Status: open
- Behaviours: `engine.dmg-mas-byte-identical-guard`
- Tests: fichero-server/tests/unit/scripts/test_embed_phase_one_engine_for_dmg_and_mas_3982.py, fichero-server/tests/unit/api/test_owner_opened_library_is_served.py (new case in that file: a project under the container home is allowed)
- Files: fichero-server/tests/unit/scripts/test_embed_phase_one_engine_for_dmg_and_mas_3982.py, fichero-server/tests/unit/api/test_owner_opened_library_is_served.py
- After: Step 1.2
- Depends on: 1.2
- Done when: the two tests pass. Manager step (half): the signed sandboxed App Store launch leg is run once at the release gate and its log recorded in the issue.
- Size: S

#### Step 3.6 — the launch layout crash: a repro, then the fix (#5628)
- Status: waiting (needs a repro; manager decision 2026-12-27: wait for a second report)
- Behaviours: `engine.launch-layout-settles`
- Tests: fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift (a cold launch settles for 15 s)
- Files: fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift
- Done when: a crash report that names the control gives a repro; then a cold launch settles for 15 s in LaunchPerformanceUITests
- Size: S

### Stage 4 — Measure the instant window (#8258)

Measurement first, so every later step shows its seconds; then the engine's start, then the window. Each step is about
one worker-hour and lands with its own test; the queue name is in brackets. The five startup steps queued before this
revision are reconciled by name: `startup-health-lean` is kept and narrowed (Step 5.1: the library-header paths only; the
no-header path is built); `startup-lazy-routes` is kept and re-scoped (Step 7.1: the `"starting"` status and a failed
group; the probe reading it is Step 7.3); `startup-open-once` is kept and split (Step 5.2: the maintenance stamp; Step 5.5:
the skip and the per-backfill markers), with its rescan half split out (Step 6.2); `startup-no-tls-spawn` is kept as it
was (Step 5.3); `startup-window-first` is re-scoped to the restore leaving the first frame (Step 5.4), the snapshot
itself becoming Steps 6.4 to 6.6 and 7.5. The readiness endpoint, the timing test, the App Store start and the failure
states are new steps. Deferred route registration (7.1) and the cached-to-live reconciliation (7.5) carry the most
risk: each is timeboxed at one hour, leaves a named follow-up if it runs over, and is not marked built until its
end-to-end acceptance passes.

The #8258 steps were Steps 4.1 to 4.13 before the 2026-12-27 grooming; they were renumbered into waves 4 to 8 (the queue names in brackets did not change), and the independent review of the same day split the steps that carried more than one worker-hour (the stamp from the skip, the snapshot's store from its writers and its first frame, the cached-window step into six, the failure step into six).

#### Step 4.1 — the instant budgets and the engine startup-timing test (#8258) [startup-timing-test]
- Status: open
- Behaviours: `engine.launch.instant-budgets`, `engine.launch.startup-timing-test`
- Tests: fichero-builder/tests/test_launch_budgets.py (new cases in that file: the new milestones, the warm and cold budgets, a summary with a failed project), test_engine_startup_timing_8258.py (new, under fichero-server/tests/unit/api; each deterministic check is `xfail(strict=True)` naming the step that makes it pass)
- Files: fichero-builder/tests/test_launch_budgets.py, test_engine_startup_timing_8258.py (new, in fichero-server/tests/unit/api)
- After: Step 2.1 (shares test_launch_budgets.py)
- Depends on: 2.1
- Done when: test_engine_startup_timing_8258.py (new) holds one test per deterministic check, each `xfail(strict=True)` with its step in the reason (5.1 health, 5.5 open, 6.1 ready, 7.1 routes), so the unit tier stays green and a check that starts to pass fails until its step removes the mark; test_launch_budgets.py has the new milestones and the warm and cold budgets. Steps 5.1, 5.5, 6.1 and 7.1 each end by removing their own xfail.
- Size: M

#### Step 4.2 — blocking routes are plain defs, off the event loop (#8466)
- Status: open
- Behaviours: `engine.no-sync-work-on-loop`
- Tests: fichero-server/tests/unit/api/test_compare_readers_off_the_loop_8466.py, test_no_blocking_in_async_routes_8466.py (new, in fichero-server/tests/unit/api)
- Files: fichero-server/src/fichero_server/api/routes/document/compare_readings.py, fichero-server/tests/unit/api/test_compare_readers_off_the_loop_8466.py, test_no_blocking_in_async_routes_8466.py (new, in fichero-server/tests/unit/api), fichero-server/tests/unit/api/async_route_blocking_known_8466.txt (new)
- Done when: test_compare_readers_off_the_loop_8466.py passes, and the new walk test lists every `async def` route under api/routes that holds a blocking call in a shrink-only file (today's offenders; the list is never raised and the test fails for a new one). The manager then files one step per route group in the list.
- Size: S

### Stage 5 — The engine's start, cut to what the first window needs (#8258)

#### Step 5.1 — health opens nothing on a library header (#8258) [startup-health-lean]
- Status: open
- Behaviours: `engine.launch.health-opens-nothing`, `engine.launch.health-answers-before-the-rest`, `engine.health.answers-fast-under-load`
- Tests: test_health_opens_nothing_8258.py (new, under fichero-server/tests/unit/api: a library header naming a project that is open, not open, missing, or an existing path that is not a directory, with the openers patched to raise; a `"starting"` sharing block carries the real `on` and no address change), fichero-server/tests/unit/api/test_provider_seed_after_yield.py, test_engine_startup_timing_8258.py (the health check loses its xfail)
- Files: fichero-server/src/fichero_server/api/main.py, test_health_opens_nothing_8258.py (new, in fichero-server/tests/unit/api), test_engine_startup_timing_8258.py
- After: Step 2.6 (shares api/main.py), Step 4.1 (the xfail file)
- Depends on: 2.6, 4.1
- Done when: test_health_opens_nothing_8258.py (new): with a library header naming an existing path that is not a directory, `db_manager.get_database` is never called (the lookup cannot open) and health answers 200 within 50 ms; the open-project case reads only an open handle; test_provider_seed_after_yield.py passes; the health xfail is removed
- Size: S

#### Step 5.2 — the maintenance stamp rides the format row (#8258) [startup-open-once]
- Status: open
- Behaviours: `data.migrations.format-number` (the format row is built by data-layer Step 4.1, #8075; this step adds the maintenance level to that row and builds no second stamp)
- Tests: test_library_maintenance_stamp_8258.py (new, under fichero-server/tests/unit/db: the stamp is committed in the same transaction as the last migration step it covers; the CHECKPOINT runs after that commit; a kill before the commit leaves the old stamp and the next open runs the rest; a kill after the commit and before the CHECKPOINT leaves a stamp the WAL replay restores)
- Files: format_number.py, fichero-server/src/fichero_server/db/manager.py, test_library_maintenance_stamp_8258.py (new, in fichero-server/tests/unit/db)
- After: data-layer Step 4.1 (#8075, the format row)
- Done when: test_library_maintenance_stamp_8258.py (new) passes: the stamp is written in the migration's transaction, the CHECKPOINT follows the commit, and an interrupted migration leaves the old stamp
- Size: S

#### Step 5.3 — one engine process, no TLS with Sharing off (#8258) [startup-no-tls-spawn]
- Status: open
- Behaviours: `engine.launch.no-tls-prep-in-local-mode`
- Tests: fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift (new cases in that file: no TLS step and no certificate argument with Sharing off; Sharing on prepares it and restarts once)
- Files: fichero/fichero/Services/EmbeddedBackendService+Spawn.swift, fichero/fichero/Services/EmbeddedBackendService+TLS.swift, fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift
- After: Step 4.1
- Depends on: 4.1
- Done when: StartupWorkGateTests: no TLS step and no certificate argument with Sharing off; Sharing on prepares it and restarts once
- Size: M

#### Step 5.4 — the saved projects never block the first frame (#8258) [startup-window-first]
- Status: open
- Behaviours: `engine.launch.saved-projects-never-block-first-frame`
- Tests: fichero/Tests/Unit/general/Models/SavedLibraryProbeTests.swift (new cases in that file: restore runs once, after the first frame; a volume that never answers dims its project), fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift
- Files: fichero/fichero/Models/Library/SavedLibraryProbe.swift, fichero/fichero/FicheroApp.swift, fichero/fichero/Models/LibraryManager+Helpers.swift, fichero/fichero/Models/LibraryManager+Persistence.swift, fichero/Tests/Unit/general/Models/SavedLibraryProbeTests.swift
- After: Step 4.1
- Depends on: 4.1
- Done when: SavedLibraryProbeTests: restore runs once, after the first frame (the second run in LibraryManager+Helpers is gone), and a volume that never answers dims its project; LaunchWindowLoadTests stays green
- Size: M

#### Step 5.5 — a current project opens without redoing its migrations or its backfills (#8258) [startup-open-once]
- Status: open
- Behaviours: `engine.launch.library-open-skips-done-work`
- Tests: test_library_open_skips_done_work_8258.py (new, under fichero-server/tests/unit/db: second open counts zero; one format behind migrates once; a new migration runs once; an interrupted migration finishes on the next open; a WAL replay still rebuilds; a backfill interrupted half-way resumes on the next open with a current stamp), fichero-server/tests/unit/db/test_wal_poison_recovery.py, test_engine_startup_timing_8258.py (the open check loses its xfail)
- Files: fichero-server/src/fichero_server/db/manager.py, fichero-server/src/fichero_server/db/__init__.py, test_library_open_skips_done_work_8258.py (new, in fichero-server/tests/unit/db), test_engine_startup_timing_8258.py
- After: Step 5.2 (the stamp; shares db/manager.py), Step 5.1 (shares the xfail file), Step 4.1
- Depends on: 5.1, 5.2, 4.1
- Done when: test_library_open_skips_done_work_8258.py (new): second open counts zero migrations, one format behind migrates once, an interrupted migration finishes, a WAL replay still rebuilds, each open-time backfill (page text repair, package paths, packed word index, image marker repair) has its own complete marker and one interrupted half-way resumes with a current stamp; `fichero-server/scripts/upgrade_launch_gate.py` stays green; the open xfail is removed
- Size: M

### Stage 6 — Readiness, the rescan, the App Store start and the snapshot (#8258)

#### Step 6.1 — readiness by an authenticated endpoint that opens nothing (#8258) [startup-ready-endpoint]
- Status: open
- Behaviours: `engine.launch.ready-without-global-library`
- Tests: test_ready_without_global_library_8258.py (new, under fichero-server/tests/unit/api: `/api/ready` 401 without a token, answers with `global.fichero` held, the warm-up fires on its first 200, `POST /api/library` does not wait on `global.fichero`), test_engine_startup_timing_8258.py (the ready check loses its xfail)
- Files: fichero-server/src/fichero_server/api/main.py, fichero-server/src/fichero_server/api/routes/library/core.py, test_ready_without_global_library_8258.py (new, in fichero-server/tests/unit/api), test_engine_startup_timing_8258.py, fichero-server/tests/contracts/openapi.json, docs/contributor_manual/api-reference/openapi.json, fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json (regenerated; the contract identity changes with the new route, which the "Use it" check compares)
- After: Step 5.1 (shares api/main.py and the xfail file)
- Depends on: 5.1
- Done when: test_ready_without_global_library_8258.py (new): /api/ready is 401 without a token and answers with global.fichero held; the contract files are regenerated; the ready xfail is removed
- Size: M

#### Step 6.2 — the synced-folder rescan runs after the open returns (#8258) [startup-rescan-after-open]
- Status: open
- Behaviours: `engine.launch.rescan-after-open`
- Tests: test_library_open_skips_done_work_8258.py (new cases in that file, created by Step 5.5: the open returns before the rescan starts; what the rescan finds is held for the launch alert; a project released or closed while the rescan runs neither crashes nor reopens its database)
- Files: fichero-server/src/fichero_server/db/manager.py, test_library_open_skips_done_work_8258.py
- After: Step 5.5 (shares db/manager.py and the test file)
- Depends on: 5.5
- Done when: test_library_open_skips_done_work_8258.py: the open returns before the rescan starts, what the rescan finds is held for the launch alert, and a project released while the rescan runs neither crashes nor reopens
- Size: S

#### Step 6.3 — the App Store build starts its engine ahead of the window (#8258) [startup-app-store-ahead]
- Status: open
- Behaviours: `engine.launch.app-store-starts-ahead`
- Tests: fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift (new case in that file: the predicate under `FICHERO_APP_STORE`)
- Files: fichero/fichero/Services/EmbeddedBackendService+Spawn.swift, fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift
- After: Step 5.3
- Depends on: 5.3
- Done when: StartupWorkGateTests: the start-ahead predicate under FICHERO_APP_STORE. Manager step (half): the signed sandboxed launch leg is run at the release gate and its log recorded in the issue.
- Size: S

#### Step 6.4 — the launch snapshot store: its allowlist, its bound and when it is thrown away (#8258) [startup-snapshot-store]
- Status: open
- Behaviours: `engine.launch.snapshot-store-is-bounded-and-private`
- Tests: LaunchSnapshotTests.swift (new, under fichero/Tests/Unit/general/Models: keys at every depth against the allowlist; a shared project absent; one case per invalidation rule; the bound; the file's place and mode)
- Files: LaunchSnapshotStore.swift (new, in fichero/fichero/Models, beside DocumentStore.swift), LaunchSnapshotTests.swift (new, in fichero/Tests/Unit/general/Models)
- After: Step 5.4
- Depends on: 5.4
- Done when: LaunchSnapshotTests (new): keys at every depth against the allowlist, a shared project absent, one case per invalidation rule, the size bound
- Size: M

#### Step 6.5 — the launch snapshot is written as the person works (#8258) [startup-snapshot-writers]
- Status: open
- Behaviours: `engine.launch.snapshot-is-kept-fresh`
- Tests: LaunchSnapshotWriterTests.swift (new, under fichero/Tests/Unit/general/Models: written after a live load at most once every 5 s per project; navigation recorded as it happens; written atomically at quit; the open page's 256-pixel greyscale thumbnail and no other page's)
- Files: LaunchSnapshotWriter.swift (new, in fichero/fichero/Models), LaunchSnapshotStore.swift, fichero/fichero/FicheroApp.swift (the quit hook), LaunchSnapshotWriterTests.swift (new, in fichero/Tests/Unit/general/Models)
- After: Step 6.4 (shares LaunchSnapshotStore.swift)
- Depends on: 6.4
- Done when: LaunchSnapshotWriterTests (new): the write rate, the navigation record, the atomic write at quit and the thumbnail rule
- Size: M

#### Step 6.6 — the first frame is drawn from the snapshot (#8258) [startup-first-frame]
- Status: open
- Behaviours: `engine.launch.window-from-snapshot`
- Tests: fichero/Tests/UI/general/Launch/ColdLaunchReachesLibraryUITests.swift (new case in that file: a snapshot on disk and the engine binary missing, the project list, the expanded sidebar, the document rows and the open document's header with its page placeholder are drawn within 300 ms, each marked cached)
- Files: fichero/fichero/FicheroApp.swift, fichero/fichero/App/LibraryWindow.swift, fichero/Tests/UI/general/Launch/ColdLaunchReachesLibraryUITests.swift
- After: Step 6.5 (shares FicheroApp.swift), Step 6.4, Step 5.4
- Depends on: 6.4, 6.5, 5.4
- Done when: ColdLaunchReachesLibraryUITests: with a snapshot on disk and the engine binary missing, the first frame draws the cached window within 300 ms; a returning person whose snapshot is gone opens the empty shell at once. Timeboxed at one hour; a named follow-up if it runs over.
- Size: M

### Stage 7 — Deferred routes, and panels cached then live (#8258)

#### Step 7.1 — the socket binds before the route groups import (#8258) [startup-lazy-routes]
- Status: open
- Behaviours: `engine.launch.socket-bound-before-routes`, `engine.readiness-probe-proves-routes`
- Tests: fichero-server/tests/unit/api/test_lazy_engine_imports.py (new cases in that file: no route module before the socket accepts; no hidden-tier group in a release tier; `"starting"` while groups import; a failed group is `"unhealthy"` and its requests 503), fichero-server/tests/unit/api/test_health_proves_routes_4874.py (new case: a `"starting"` body carries the contract identity, so an app that reads 200 alone is refused by the identity check), test_engine_startup_timing_8258.py (the routes check loses its xfail)
- Files: fichero-server/src/fichero_server/api/main.py, fichero-server/src/fichero_server/api/lazy_routes.py, fichero-server/src/fichero_server/__main__.py, fichero-server/tests/unit/api/test_lazy_engine_imports.py, test_engine_startup_timing_8258.py
- After: Step 6.1 (shares api/main.py and the xfail file), Step 2.6 (shares api/main.py and test_lazy_engine_imports.py)
- Depends on: 6.1, 2.6
- Done when: test_lazy_engine_imports.py: no route module before the socket accepts, status starting while groups import, a failed group is unhealthy and its requests 503; an adopted or shared engine newer than the app is still refused by the contract identity whatever its status; the routes xfail is removed
- Size: M

#### Step 7.2 — a late answer never overwrites newer navigation (#8258) [startup-progressive-live]
- Status: open
- Behaviours: `engine.launch.late-answer-never-overwrites-navigation`
- Tests: NavigationGenerationTests.swift (new, in fichero/Tests/Unit/general/Models: each request carries the navigation generation it was made for; an answer for an older generation is dropped, not drawn)
- Files: fichero/fichero/Models/DocumentStore.swift, NavigationGenerationTests.swift (new, in fichero/Tests/Unit/general/Models)
- After: Step 6.1
- Depends on: 6.1
- Done when: NavigationGenerationTests: a late answer for an older navigation is dropped
- Size: S

#### Step 7.3 — the app reads a starting engine as not ready (#8258) [startup-probe-starting]
- Status: open
- Behaviours: `engine.launch.no-engine-call-before-ready`
- Tests: fichero/Tests/Unit/general/Transport/EngineReadinessProbeTests.swift (new cases in that file: the gate opens after the authenticated `/api/ready` leg; a 200 `"starting"` body is not ready; a `"starting"` body with a different contract identity is refused), fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift (new case in that file: every remaining launch caller waits for EngineReadyGate; none dials before the first health answer)
- Files: fichero/fichero/Services/EngineReadinessProbe.swift, fichero/Tests/Unit/general/Transport/EngineReadinessProbeTests.swift, fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift
- After: Step 6.1
- Depends on: 6.1
- Done when: EngineReadinessProbeTests: the gate opens after the authenticated leg and a 200 starting body is not ready; NoEngineCallBeforeReadyTests: every remaining launch caller waits for EngineReadyGate
- Size: M

#### Step 7.4 — after ready, work runs in the order the eye reaches it (#8258) [startup-progressive-order]
- Status: open
- Behaviours: `engine.launch.progressive-load-order`
- Tests: fichero/Tests/Unit/general/Models/LaunchLoadOrderTests.swift (new: the request order with staggered replies; sign-in, renewal, session and identity run beside the front project's open; the front project is marked loaded when steps 1 to 3 have answered; hidden side panels do not load at launch)
- Files: fichero/fichero/Models/LibraryManager+Helpers.swift, fichero/fichero/Services/EngineLifecycleController.swift, fichero/fichero/App/AppState/AppState+Readiness.swift, fichero/fichero/Services/EmbeddedBackendService+Readiness.swift, fichero/Tests/Unit/general/Models/LaunchLoadOrderTests.swift (new)
- After: Step 5.4 (shares LibraryManager+Helpers.swift)
- Depends on: 5.4
- Done when: LaunchLoadOrderTests: the request order with staggered replies, sign-in beside the open, the mark rule, and no hidden panel loaded at launch
- Size: M

#### Step 7.5 — panels drawn cached, then live, with no connecting screen (#8258) [startup-progressive-live]
- Status: open
- Behaviours: `engine.launch.no-connecting-screen`
- Tests: fichero/Tests/UI/general/Launch/ColdLaunchReachesLibraryUITests.swift (new cases in that file: a late stub sees cached panels first, the state invariant on every recorded change, each mark gone after its panel's live answer)
- Files: fichero/fichero/Models/DocumentStore.swift, LaunchSnapshotStore.swift, scripts/store_wholesale_reload_allowlist.json (the cached-to-live swap entered as by-design), fichero/Tests/UI/general/Launch/ColdLaunchReachesLibraryUITests.swift
- After: Step 7.2 (shares DocumentStore.swift), Step 6.6, Step 6.1
- Depends on: 7.2, 6.6, 6.1
- Done when: ColdLaunchReachesLibraryUITests: a late stub sees cached panels first and the state invariant holds on every recorded change; the swap reconciles by id, keeps selection and expansion and removes a row the live answer no longer has
- Size: M

#### Step 7.6 — the engine's state lives in the toolbar item, and the transport spec says so (#8258) [startup-toolbar-state]
- Status: open
- Behaviours: `transport.starting-is-not-unreachable` (amended here: the starting-versus-outage distinction moves to the toolbar item when a snapshot is drawn)
- Tests: ConnectionPresentationStartingTests.swift (new, in fichero/Tests/Unit/general/Models: with a snapshot drawn, starting shows only in the toolbar item; no pane is replaced by a connection view)
- Files: fichero/fichero/Views/Components/BackendConnection/ConnectionPresentation.swift, docs/contributor_manual/specs/transport/transport-http-uds.md, ConnectionPresentationStartingTests.swift (new, in fichero/Tests/Unit/general/Models)
- After: Step 6.6
- Depends on: 6.6
- Done when: ConnectionPresentationStartingTests passes and the transport spec's text carries the amendment in this commit
- Size: S

### Stage 8 — Failure keeps the cached window (#8258)

#### Step 8.1 — one restart loop, and a crash every 74 s is counted (#8258) [startup-failure-keeps-cache]
- Status: open
- Behaviours: `engine.auto-respawn-bounded-backoff`
- Tests: fichero/Tests/Unit/general/App/BackendDropAutoRestartTests.swift (new cases in that file: one restart loop; a crash every 74 s is counted)
- Files: fichero/fichero/Services/EmbeddedBackendService+Spawn.swift, fichero/fichero/Services/EmbeddedBackendService.swift, fichero/fichero/Services/EngineLifecycleController.swift, fichero/Tests/Unit/general/App/BackendDropAutoRestartTests.swift
- Done when: BackendDropAutoRestartTests: the spawn's `terminationHandler` loop is gone (the controller's is the one), and `crashLoopWindow` counts a crash every 74 s
- Size: M

#### Step 8.2 — the inline bar replaces the modal when the restarts are spent (#8258) [startup-failure-bar]
- Status: open
- Behaviours: `engine.launch.cached-ui-survives-engine-trouble`
- Tests: fichero/Tests/UI/general/Launch/LaunchStabilityUITests.swift (new case in that file: restarts spent, the cached sidebar stays drawn and the inline bar names why with Retry and Quit, no modal)
- Files: fichero/fichero/FicheroApp.swift, fichero/fichero/App/LibraryWindow.swift, fichero/fichero/App/AppState/AppState.swift, fichero/Tests/UI/general/Launch/LaunchStabilityUITests.swift
- Done when: LaunchStabilityUITests: with a test-only backoff of 50 ms and a stub that exits after its first answer, the cached sidebar stays drawn through five restarts, then the inline bar, with no modal (`showBackendDropModal` is gone)
- Size: M

#### Step 8.3 — queued requests fail early when the restarts are spent, and a retry carries one request id (#8258) [startup-queued-fail-early]
- Status: open
- Behaviours: `engine.launch.queued-actions-fail-when-restarts-spent`
- Tests: fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineReadyGateTests.swift (new cases in that file: queued requests fail when the restarts are spent, before the 45 s; a retry after an ambiguous failure carries the same request id)
- Files: fichero/fichero-api-client/Sources/FicheroAPIClient/EngineReadyGate.swift, fichero/fichero-api-client/Tests/FicheroAPIClientTests/EngineReadyGateTests.swift
- Done when: EngineReadyGateTests: queued requests fail when the restarts are spent, and a retry reuses its request id
- Size: S

#### Step 8.4 — the engine applies a request id once (#8258) [startup-request-id]
- Status: open
- Behaviours: `engine.launch.queued-action-sent-once`
- Tests: test_request_id_applied_once_8258.py (new, under fichero-server/tests/unit/api: a second request with the same id and body answers the first answer and applies nothing twice; a different body with the same id is refused)
- Files: request_id_replay.py (new, in fichero-server/src/fichero_server/api), fichero-server/src/fichero_server/api/main.py, test_request_id_applied_once_8258.py (new, in fichero-server/tests/unit/api)
- Done when: test_request_id_applied_once_8258.py passes
- Size: M

#### Step 8.5 — a control that waits on the engine shows a spinner, then its own failure (#8258) [startup-control-spinner]
- Status: open
- Behaviours: `engine.launch.actions-queue-not-modal`
- Tests: QueuedActionStateTests.swift (new, in fichero/Tests/Unit/general/Models: a queued action's state is waiting, then done or failed inline with Retry; its target is re-checked against the live data first and a document the live answer no longer has fails inline, "no longer here")
- Files: QueuedActionModifier.swift (new, in fichero/fichero/Views/Components; the shared spinner and inline failure), QueuedActionState.swift (new, in fichero/fichero/Views/Components/BackendConnection), QueuedActionStateTests.swift (new, in fichero/Tests/Unit/general/Models)
- Done when: QueuedActionStateTests passes; the helper is applied to the toolbar's actions here, and the manager files one step per remaining control group (a row's context menu, the inspector's edits, import and drop) when it lands
- Size: M

#### Step 8.6 — one UI test per engine failure state, none with a modal (#8258) [startup-failure-states]
- Status: open
- Behaviours: `engine.live-socket-is-a-user-decision` (the incompatible-engine state offers its choices)
- Tests: fichero/Tests/UI/general/Launch/LaunchStabilityUITests.swift (new cases in that file: one per state: late, crashing, wrong contract, missing binary, a project whose open fails, a missing volume, a panel that never answers)
- Files: fichero/Tests/UI/general/Launch/LaunchStabilityUITests.swift
- After: Step 8.2 (shares LaunchStabilityUITests.swift)
- Depends on: 8.2
- Done when: LaunchStabilityUITests: one case per failure state sees the cached content stay and that state's inline words, no modal
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | ownership, restart policy, conflict decisions, the sweep, the launch gates | `fichero/Tests/Unit/general/Services/PortConflictDecisionTests.swift`, `StaleEngineSweepTests.swift`, `EngineRestartPolicyTests.swift`, `StartupWorkGateTests.swift` |
| Availability (Swift) | y | a window cannot start the engine; one restart path | `fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift`, `EngineRestartPolicyTests.swift` (Step 1.1) |
| Backend (pytest) | y | health and readiness, one engine per socket, the log, lazy imports; the engine startup-timing test, in the unit tier so the ladder runs it (#8258, Step 4.1) | `fichero-server/tests/unit/api/test_health_proves_routes_4874.py`, `test_one_engine_per_socket.py`, `fichero-server/tests/unit/core/test_engine_log.py`, `test_engine_startup_timing_8258.py` (Step 4.1) |
| MCP | y | attaches, never spawns | `fichero-mcp/tests/test_launcher_attaches.py` |
| CLI | n | the CLI dials an engine; it starts none | n/a |
| Click-around (XCUITest, Mac) | y | a cold launch reaches the project inside its budgets | `fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift` |
| iPhone (iOS) | n | iPhone runs no engine (`transport/transport-http-uds.md`, Stage 3) | n/a |
| iPad | n | as iPhone | n/a |
| Load (#4634) | y | first health, CPU at ready, idle footprint; the release launch budgets, warm and cold, on the reference Mac (#8258) | `fichero-server/tests/perf/test_engine_launch_budget_perf.py`, `test_engine_cold_start_perf.py`, `scripts/perf_launch_check.py` |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual | n | nothing to tell beyond "the app opens"; a conflict alert explains itself |
| Contributor | developer docs | y | `docs/contributor_manual/guide/16-the-embedded-engine.md` + this spec |
| AI / agent | MCP tool description | n | n/a |
| Scripter | CLI `--help` | n | n/a |
| Reference | capability/endpoint reference | y | generated (`GET /api/health`) |

## Decisions

- 2026-12-01 owner: q.35 #5272: may the engine be kept warm between launches? Answer: No: the engine is never warm between launches. (moved from the questions list, #8514)
- 2026-12-01 owner: q.36 #3929: drop litellm and botocore? Answer: Drop them if unused. (moved from the questions list, #8514)
- undated: Decision with no spec home or a partial one: A library may be anywhere; a folder grant is minted only from a panel the person used; three keychain states (deleted library-location-grants-and-keychain-states.md, b6e91e7476). No line says 'only from a panel'; #7076 and #7092 just fixed bugs in exactly this. Phase 1. (moved from the master plan of 2026-11-28, §15.1 row 4, #8514)
- 2026-12-27 manager (engineering, grooming): the #8258 steps are renumbered into waves 4 to 8 so cheap workers build each wave in parallel; the queue names in brackets are unchanged. Behaviours with a red test on the base (`engine.launch.tool-stack-not-before-ready`, `engine.error-detail-reaches-the-caller`) are [PARTIAL] until the test passes; a test's budget or list is never raised to make it pass (Steps 2.6 and 3.1).
- 2026-12-27 manager (engineering, independent Fable review of the grooming): confirmed and fixed: the timing test's checks are strict xfails removed by their steps, not a red test in the ladder (4.1); the stamp is split from the skip, built on data-layer's format row (#8075), committed in the migration's transaction with the CHECKPOINT after it, with per-backfill complete markers (5.2, 5.5); the two [BROKEN] health tags are [PARTIAL], their false "Broken:" text gone, and Step 5.1 is the library-header cases only (verified: `_sharing_health()` reads a cached block, the Kraken version is read from metadata); Step 8.1 is six steps (8.1 to 8.6) and Step 7.2 is five (7.2 to 7.6), each with its own Files; Step 3.1's files are `recipe_cloud_cap.py` and the three OpenAPI files; Step 6.1 names the contract files and the identity change; Step 5.4 names `LibraryManager+Helpers.swift` and `+Persistence.swift`; the snapshot is a store (6.4), its writers (6.5) and its first frame (6.6); Step 2.4 cites `SidebarBuiltOnceTests` (the observer test is gone); Step 2.2 had no work of its own and is folded into Step 7.3 (its behaviour moves there; #8977 closed as not planned); `After:` and `Depends on:` name the same steps, the Step 2.1 edges to 2.5, 3.3 and 3.6 are removed (no shared file; 2.4 keeps it for `LaunchPerformanceUITests.swift`); 7.1 and 6.1 follow 2.6 on `api/main.py`; manager steps are marked (2.1, 2.5, 3.2, 3.3, 3.5, 6.3); Step 4.2 writes a walk test with a shrink-only list and the manager files one step per route group; Step 2.6 starts by running the file in the ladder's environment; line numbers corrected; a 200 `"starting"` body is refused by the contract identity for an adopted engine (7.1, 7.3); a rescan racing a release is tested (6.2). Rejected: a Swift change for the `"starting"` sharing block (5.1's reviewer asked to name the reader): the block carries the real `on` and no address change and the app reads only `addressChanged` (`AppState+HealthCheck.swift:120`), so no "Sharing off" can show; the server-side case is in Step 5.1's test.
- 2026-12-27 manager (#5628): the launch layout crash waits for a second report or a repro; the issue stays open at P0 with `needs-your-test`; Step 3.6 starts when a report names the control; a guard written without the control is a guess.
- 2026-12-27 manager (engineering): issues #7497, #7498 and #7499 belong to `libraries-and-registry`, #7340 to `concepts-and-terms`, #8263 and #8119 to `test-environment-contract`, and #8271 to `about`; they leave this milestone. #6093 is built by Step 5.1, #8568 by Step 8.1, #7262 and #5257 by Step 2.1, #7249 by Step 2.4, #3979, #3980 and #4441 by Step 2.5, #6532 by Step 1.2, #4999 by Step 3.3.

## Open questions for the creative director

- **#5628, the launch layout crash (P0, one report, no repro).** Wait for a second crash report or a repro on the
  current macOS, or ship a guard around move-transitioned AppKit controls now? Recommended: wait; keep the issue open
  at P0 with `needs-your-test`, and Step 3.6 starts when a report names the control. A guard written without the
  control is a guess.

Answered from the master plan and the rulings, no longer open: the engine is never kept warm between launches
(question 35, #5272 closed); `litellm` and `botocore` leave the bundle if unused (question 36, Step 3.4); UDS at rest
and the network listener belong to the transport spec (#4037); undeclared refusals are declared route by route where
a client reads the body, with the Swift sites under a shrinking count (#7265, Step 3.1); the launch budgets are
starting values held by a ratchet, not a further ruling; a shared project is left out of the launch snapshot by default
(#8258, the manager's brief of 2026-12-20), and including it would be a new owner question.
