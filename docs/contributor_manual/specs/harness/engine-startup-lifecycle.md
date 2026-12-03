# Engine Startup & Shutdown Lifecycle — Design Spec (#TBD)

> Milestone: engine-startup-lifecycle
> Manual: TBD — contributor-facing only for now (this is app architecture, not a user-visible
> surface beyond "the app launches fast and never loses the engine").

> Design-led (Testing Constitution). Creative director owns intent; tests enforce it; code
> makes them pass. **Status: DRAFT — awaiting approval.** Legacy milestone "Engine - Connection
> & Startup Bulletproofing" (#110) accumulated 13 open issues, most descending from one 2026-07
> design review (#3947, "the app owns the engine"). This is Pass 1: the spec that review never
> got, written against the code as it stands today. Most of #3947's own design landed; this spec
> states precisely what did and what didn't, rather than restating the EPIC as still-future.
> Tags: **[OK]** built and tested · **[PARTIAL]** built, unproven or partly wired ·
> **[GAP]** intended, never built (needs an issue) · **[BROKEN]** regression, code
> contradicts the intent (needs an issue).
>
> **Territory this spec does NOT own — read first, cited not restated:**
> - `transport/transport-http-uds.md` — which TRANSPORT (`.https`/`.uds`/`.inMemory`) a client
>   dials and why. This spec assumes a transport is already chosen; it owns what happens before
>   and after that dial (spawn, readiness, respawn, shutdown).
> - `testing/test-environment-contract.md` and `testing/xcode-build-configs.md` — the UI-test
>   harness's own environment contract and Debug/Release/Dev-Embedded build-configuration rules.
>   This spec cites specific launch-path bugs the harness exposed, without restating the harness
>   contract itself.
> - `ai/ai-settings.md` (section K, provider keys) — API-key persistence, verification, and the Keychain-and-engine sync
>   fix. This spec notes only that keys are pushed to the engine as part of the connect sequence
>   (`EngineLifecycleController+ProviderKeys.swift`), not how keys themselves are stored/verified.

## Why a new spec, not a fold

Read all four existing specs above before writing this one. None of them owns the subject #110's
13 issues are actually about: **the engine process's own start/respawn/stop lifecycle and who
drives it.** Transport is "which pipe"; the harness contract is "how a test's environment
differs from a real launch"; provider-keys is "how a credential is stored." None describes
`EngineLifecycleController` itself, the ownership model that decides which recovery buttons a
user may see, or the readiness handshake that gates change streams — that subject has no spec.
This is a genuinely new spec, not a thin wrapper that should have folded elsewhere.

## Intent (the design)

Exactly one object, owned by the app (not any window or scene), controls the engine process's
entire life: start it once at launch, know when it is ready, respawn it within a bounded budget
if it drops, and stop it once at quit. A window never triggers a connection event and never
decides whether it may show a "Restart" button — that decision is a pure function of **how this
engine came to exist** (spawned locally vs. adopted vs. remote), computed once and read
everywhere. The two ownership axes stay separate and don't leak into each other: **the app owns
the process** (is it alive, should it respawn); **the library owns the connection** (is a
specific library's own state loaded, granted, and safe to use). A user of the app's own local
engine is never asked to sign in, never sees a login gate, and is never shown a control for a
capability they don't have (a "Restart" button on an engine they didn't spawn is a lie).
Deterministic, typed failure everywhere: a denial from the engine carries its reason to the
screen that shows it; nothing "fails healthy."

**Two facts from this week, recorded as evidence for why this discipline matters, not as
history:**
- A missing *undeclared* dependency (`pytz`) made every workflow run-status read fail with a 500
  while the engine's own health probe stayed green (fixed 670772e77) — proving "healthy" can mean
  nothing more than "the process is alive and answering `/health`," never "every route works."
  The readiness handshake this spec documents answers "is the engine up," not "is every route
  correct" — that gap is real and worth naming rather than assuming health-checks cover it.
- The engine imports `knowledge/readable.py` at load time, reached transitively through the
  render routes wired into `api/main.py` — so a broken import anywhere in that module's chain
  stops the ENTIRE engine from starting, not just the KG-readable-representation feature. A
  single feature module's import error is a full-startup failure, an architectural fact worth
  stating explicitly rather than discovering it live.

## Grounding: what #3947's design actually built (verified against HEAD, 2026-09-19)

`EngineLifecycleController` (`fichero/fichero/Services/EngineLifecycleController.swift`) exists,
is `@MainActor`/`@Observable`, and is owned by `FicheroAppDelegate` (`FicheroApp.swift:26`) — an
app-scoped singleton, not a window or scene property. It composes:
- `backendService: EmbeddedBackendService` — the process half (spawn/watch/stop).
- `appState: AppState` — the connection half (readiness probe, auth, heartbeat).
- `libraryManager: LibraryManager` — the open-library manager.

**Started from `applicationDidFinishLaunching`, stopped from `applicationWillTerminate`**
(confirmed by direct comment and code at `FicheroApp.swift:15`, `:28`) — exactly #3947's
structural ask, not a window's `.task`. `shouldReuseExistingConnection`, the reuse guard #3947 said to delete, had no call site and is deleted
(`engine.dead-reuse-guard-not-removed`).

**Ownership** is a pure, derived-once function (`EngineOwnership`,
`EmbeddedBackendService+Ports.swift:11`) — `.ownedEmbedded` / `.adoptedExternal` — computed from
`(strategy, transportMode, portResolution)`, not `#if os` or a UI heuristic. This is a SIMPLER
two-case model than #3947's proposed three-way `.supervised | .externalLocal | .remote`, but it
achieves the same governing property: "which buttons may exist" is read from one derived value,
not scattered per-view guesses.

**Auto-respawn with a bounded, backing-off budget** is built:
`handleSupervisedBackendDropped` (`EngineLifecycleController.swift:96-153`),
`supervisedAutoRestartAttempts = 3`, exponential backoff (`1 << (attempt - 1)` seconds), a
crash-budget check (`shouldAutoRestartAfterCrash`), and a pure decision function
(`shouldShowBackendDropModal`) deciding when the Retry/Quit modal may appear. Tested:
`BackendDropAutoRestartTests` (7 `@Test` cases, `fichero/Tests/Unit/general/App/
BackendDropAutoRestartTests.swift`) — covers auto-restart with no diagnosis, dev-command
visibility per strategy, modal suppression while ready, modal suppression before the retry
budget is exhausted, and modal surfaced immediately on crash-budget exhaustion.

**Port conflict stays an in-window decision** (`handlePortConflict`,
`EngineLifecycleController.swift:338-346`) — matches #3947's explicit "keep it" ruling (#3111).

**Main-thread blocking during launch is fixed**, not merely claimed: `waitForPortToClear`,
`resolvePortConflict`, and the TLS-material prep path are all `async`, running their actual
blocking `Process`/`waitUntilExit`/poll work inside `Task.detached(priority: .userInitiated)`
(`EmbeddedBackendService+Ports.swift`, `EmbeddedBackendService+TLS.swift`) — the TLS file's own
comment states the intent directly: "so it can run off the @MainActor in a detached task without
blocking first frame" (citing #3936, the fix issue for #3928's defect).

**The embedded-launch UI-test carve-out is fixed and unified**: `FicheroApp.swift:182-190`'s own
comment names #3968 directly and describes the fix — the two competing predicates (an inline
check here, a second one in `currentEngineProvisioningInputs`) were replaced with ONE shared
predicate, `suppressesBootSideEffectsForUITesting()`, so embedded-engine UI-test mode is no
longer accidentally caught by the general `isUITesting()` carve-out that used to suppress the
very engine spawn those tests exist to exercise.

## What did NOT land

- **Transactional library open/close** (#3989) — **NOT built.** `LibraryManager` still tracks
  `loadedLibraryIds`/`loadingLibraryIds` as separate `Set<UUID>` properties
  (`LibraryManager.swift:46-47`, `LibraryManager+Helpers.swift`), the exact anti-pattern #3989
  describes ("ready→loaded→closed... is not transactional... separate, unsequenced steps").
  `grantedLibraryIds` (a third set #3989's own text names) was not found at all — either already
  consolidated away or never existed under that name; not independently confirmed either way
  this pass. No single `loadState` enum exists.
- **182-site dropped error body** (#3931) — **BROKEN, and worse than filed.** The issue's own
  count (182 call sites discarding the engine's error detail via `case .undocumented(let
  statusCode, _)`) is now **216** (`grep -c` against `fichero/fichero/`, run fresh this pass) —
  the class grew, it did not shrink.
- **UDS-default at rest** (#4037) — **NOT built.** `transport/transport-http-uds.md`'s own
  behavior table lists `.https` as the DEFAULT transport; UDS is an explicit override
  (`FICHERO_FORCE_UDS`/`FICHERO_FORCE_UDS_PATH`) used for Dev Local and the UI-test harness, not
  the engine's own at-rest listen socket. uvicorn binding a Unix-domain socket by default (no TCP
  port, no `portConflict` failure class at all) — this issue's actual ask — has not landed.
- **Byte-identical DMG/MAS engine parity guard** (#3982) — **NOT built.** No script under
  `scripts/` implements the "add a parity guard" ask (a release/preflight check asserting both
  targets embed matching `.pyc` sets from the same staged source). The issue's own text says the
  underlying goal is "already mostly met" structurally (both targets stage from the same bundle)
  — this spec did not re-verify that structural claim, only that no automated guard exists.
- **Bundle trim: litellm/botocore** (#3929) — **NOT built.** `litellm` remains a declared
  dependency in `fichero-server/pyproject.toml`; it was not vendored down to a pricing-only JSON
  table or made a lazy import as the issue proposed.
- **Launch Time-Profiler hangs** (#3979, #3980) — **unverified, not gradable from source alone.**
  Both are Instruments-trace findings (two main-thread hangs ~601ms/991ms; a 729ms atfork static
  init; a deferrable 384ms Sparkle-framework map) that need a fresh profiling run to confirm
  fixed or still present — reading the launch-path source cannot establish whether a specific
  hang backtrace still fires. Recorded as open, pending re-profiling, not asserted either way.
- **Sandboxed "Dev Embedded" App Store footgun** (#3993) — **not independently re-verified this
  pass.** Confirming whether the `Fichero (App Store)` target still lists a "Dev Embedded"
  buildable configuration (the reported footgun) requires parsing `project.pbxproj`'s target→
  configuration-list mapping precisely; this pass did not complete that check and states so
  rather than guessing from a partial grep.
- **Live-updates-paused reconnect UX** (#3403) — **partially this spec's territory, partially
  not.** The readiness/reconnect BACKEND loop (heartbeat, backoff, when the engine is considered
  "up") is `EngineLifecycleController`'s job and IS built (see `HeartbeatLowersAlarmTests`,
  `SpawnedEngineLivenessWaitTests`). The UI-visible pause banner itself
  (`LiveUpdatesPausedPill.swift`) and the per-store pause/resume state live in
  `ObservableDomainStore` and its change-stream extensions — that half belongs to the
  not-yet-written `harness/observable-data-layer.md` (row 17, queued). This issue likely needs
  splitting across both specs once both exist; not decided here.
- **New-window re-authentication / spinning connection screen** (#3362) — **likely fixed as a
  side effect of the app-scope move, not independently pinned.** Since the engine connects once
  at `applicationDidFinishLaunching` and windows only observe (`EngineSession` is the shared
  observable phase, `EngineLifecycleController`'s sole writer), a new window opening can no
  longer itself trigger a reconnect or token rotation — the mechanism the issue describes no
  longer exists in the code. No test specifically pins "opening a second window does not
  re-authenticate," so this is stated as a strong structural inference, not a verified fact.

## Behaviors

### A. Ownership and the app-scoped controller

- `engine.mcp-never-spawns-a-second-engine` — **[PARTIAL]** (#5512) an MCP client attaches to the engine
  that is running and never launches one: nothing under `fichero-mcp/src` or the CLI's `client.py`
  imports `engine_manager`, `uvicorn` or `multiprocessing`, and only `ui_control.py` imports `subprocess` (to run `osascript` against the app's panes). Ruled 2026-10-17: attach-only; if none is
  running the call fails saying so. Pinned by a source scan:
  `fichero-server/tests/unit/seams/test_mcp_never_spawns_an_engine_5512.py`. PARTIAL because the 2026-10-05
  stray engines came from the user-level `~/.local/bin/fichero-mcp`, whose installed copy this scan
  cannot see; the checkout has no spawn path to remove.
- `engine.owned-by-app-not-window` — **[OK]** (→ #3945) `EngineLifecycleController` is
  owned by `FicheroAppDelegate`, started from `applicationDidFinishLaunching`, stopped from
  `applicationWillTerminate`; no `WindowGroup`/scene owns or triggers it. Pinned:
  `StartupWorkGateTests` ("engine spawn is triggered from the AppDelegate, not a window .task",
  "main WindowGroup observes UI without owning backend lifecycle"). The historical reuse-guard
  workaround (`shouldReuseExistingConnection`) is confirmed dead code (zero call sites), not
  deleted — see `engine.dead-reuse-guard-not-removed` below.
  Built 2026-12-01: the reuse guard is deleted (`engine.dead-reuse-guard-not-removed`). Test: `fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift`.
- `engine.ownership-is-a-pure-function` — **[PARTIAL]** (#3947, → #4057) `EngineOwnership`
  (`.ownedEmbedded`/`.adoptedExternal`) is derived once from `(strategy, transportMode,
  portResolution)`, not `#if os` or a view-level heuristic — the governing property the EPIC
  wanted is real. Pinned: `PortConflictDecisionTests` ("release embedded spawn is owned and stopped on
  quit", "release embedded user-approved adoption is external and left running", "dev UDS engine
  is owned so app quit tears it down", "adopted Debug HTTPS engine remains external", "configured
  and inert strategies never own lifecycle"). Not full parity with the EPIC's own proposed shape:
  two cases, not the three-way `.supervised | .externalLocal | .remote` split (which would also
  encode a genuinely remote Mac/iOS client, not just local-embedded-vs-adopted). Whether a third
  case is still needed for the remote-client class of "which buttons may exist" decisions was not
  re-checked this pass.
- `engine.dead-reuse-guard-not-removed` — **[PARTIAL]** (#3947) `shouldReuseExistingConnection`
  still exists in source with zero callers — the EPIC's own explicit instruction ("Delete the
  WindowGroup `.task` and `shouldReuseExistingConnection` with it") is half-done: the `.task`
  trigger is gone (confirmed), the dead function it left behind is not.
  Built 2026-12-01: `shouldReuseExistingConnection` is deleted with the suite that tested only it (`ConnectionReuseDecisionTests`); `fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift` still fails if the main WindowGroup names it. Not built: no Swift build has compiled the deletion.

### B. Respawn, port conflict, and the crash budget

- `engine.auto-respawn-bounded-backoff` — **[OK]** (descends from the app-owns-the-engine EPIC
  above, whose own tracking issue stays open — not cited here for that reason) a supervised
  backend drop
  auto-restarts within a bounded budget (3 attempts, exponential backoff), with a pure function
  deciding when the Retry/Quit modal may show. Pinned: `BackendDropAutoRestartTests` (7 cases:
  `releaseEmbeddedDropAutoRestarts`, `releaseEmbeddedCannotConnectDiagnosisNoDevCommand`,
  `debugExternalKeepsDevHint`, `remoteAndInertDropsHaveNoDevCommand`, `modalSuppressedWhenReady`,
  `modalSuppressedUntilAttemptsExhausted`, `modalSurfacedWhenCrashBudgetExhausted`).
- `engine.port-conflict-is-a-user-decision` — **[OK]** (→ #3111) a process holding the
  engine's port that this app didn't spawn surfaces as an in-window decision
  (`handlePortConflict`), never silently adopted or silently killed. Pinned:
  `PortConflictDecisionTests` ("foreign holder + no decision → surface the portConflict phase,
  never adopt or spawn", "portConflict is a non-ready phase with a PID-bearing diagnosis (renders
  the connection view, not blank)").
- `engine.live-socket-is-a-user-decision` — **[OK]** (→ #3111's socket half, 2026-09-28) another
  Fichero engine already ANSWERING on the container socket -- the installed app's, a dev build's --
  is the same in-window decision as a held port (Use it / Quit; Stop it once its pid is known), worded
  "Another Fichero Is Running" with its version when its health says it. The app never spawns a
  second engine over a live socket, so never rebinds the path or rewrites `.api-key` under it (the
  2026-09-28 401s: the installed build started beside a dev build). A socket FILE with nothing
  listening is not live and the spawn goes ahead. `EngineSocketConflict` (pure decision + AF_UNIX
  liveness), `resolveLiveSocket` in the pre-flight after the orphan sweep; pinned by
  `EngineSocketConflictTests` against a real listening socket. The other engine's pid comes from its
  `/api/health` `engine_pid` (7c00a47ed): named in the window, and Stop it is offered with it outside
  the App Store build (SIGTERM, then the spawn waits for the socket to fall silent -- an engine started
  over a live one refuses to start, 7c00a47ed, bugs lane). The owning app (`engine_owner`) is named too:
  "from Fichero.app in /Applications", or "started from a script". `EngineSocketConflictTests` ran
  green 2026-09-28.
- `engine.conflict-waits-for-the-choice` — **[PARTIAL]** (#6244, 2026-10-28) a conflict (socket or
  port) stays up until the person chooses: the 5 s heartbeat does not probe while it is up
  (`EngineSession.awaitsAChoice`), because its probe dials the same socket with the same `.api-key`
  and a "ready" there adopted the other engine silently (the 2026.10.27 Dev Embedded smoke attached to
  a script-started 2026.10.26 engine with no window). Use it is not offered, and not taken, for an
  engine whose health `contract` is not this app's, names none, or whose health cannot be read at all: the
  window says it is built for a different version of Fichero and offers Stop it (with a pid), Try Again
  (the pre-flight once more: ours starts if the other has gone) and Quit. Pinned by `EngineSocketConflictTests`
  (heartbeatLeavesAConflictAlone, useItRefusesAnotherContract, anotherContractIsWorded); uncompiled
  until the Lead's build.
- `engine.orphan-sweep-precedes-spawn-decision` — **[PARTIAL]** (#4570, #4896) the sweep that
  terminates orphaned engines COMPLETES before the app decides to spawn its own. Built:
  `resolvePortConflict()` (`EmbeddedBackendService+Ports.swift`) awaits the detached sweep's
  value before the port preflight and before returning `.spawnOurs`; the spawn happens only
  on that return. It was broken once: run detached and not awaited, the sweep could kill the
  engine the app had just spawned, a launch failure; f9a737d5f restored the await. PARTIAL
  because nothing tests it: the fix shipped with no test, and only review would catch the
  await being dropped again. This is a separate rule from `engine.launch-path-never-blocks-main`,
  which says WHERE the sweep runs (off the main thread), not WHEN relative to the spawn: a
  change can keep the sweep off-main and still race it against the spawn. The test must
  drive the real function with an injected slow sweep and assert it had finished when the
  decision was returned; a test of an extracted "await a, then b" helper would still pass
  with the await dropped at the call site.

  **Tested, 2026-09-19 (cc3c977db).** `resolvePortConflict` now takes the sweep and the
  transport mode as parameters defaulting to today's production values, so the REAL function
  can be driven with no port or process calls; the default sweep is a named function,
  `awaitedOrphanSweep`, because the original bug lived inside it (a detached task whose value
  went unawaited). Three tests, exactly the shape this behavior called for: `PortConflictDecisionTests`'s
  "does not return until the detached terminate() call has finished" (the regression itself —
  drop the `.value` await and this fails), "a slow sweep has already finished by the time
  resolvePortConflict returns .spawnOurs", and "the sweep runs exactly once per call." All three
  executed through Xcode, passing. **Retag rule, since #4896 is still open**: this moves to OK
  only when the maintainer (or whoever owns issue triage) closes #4896 — the same rule this
  session applied everywhere a fix landed and was tested but its own tracking issue stayed open
  (e.g. `search.zero-results-for-visible-text`/#4236,
  `kg.tables.folder-scope-misses-subfolders`/#4885): PARTIAL names "built and tested, issue
  still open," not "something is still broken in the code." Nothing further needs to change in
  this behavior's own text for that retag — it is a triage action, not a code or test gap.
- `engine.launch-path-never-blocks-main` — **[PARTIAL]** (implemented and tested, the fix
  commit's own tracking issue is closed; #3928 still open pending close) the port-clear poll,
  orphan-engine sweep, and
  TLS-material preparation all run inside `Task.detached(priority: .userInitiated)`, off the
  `@MainActor`, during launch. Pinned: `StartupWorkGateTests` ("the TLS-prep subprocess is
  dispatched off the main actor", "the launch TLS-prep function is nonisolated, keeping its
  blocking wait off-main"). The shutdown path's own synchronous wait (`applicationWillTerminate`
  must block for graceful shutdown) is deliberately unchanged and out of scope for this behavior.
- `engine.embedded-uitest-carve-out-unified` — **[PARTIAL]** (#3968) the boot-side-effect
  suppression predicate for UI tests is now ONE function,
  `suppressesBootSideEffectsForUITesting()`, so embedded-engine UI-test mode is no longer
  accidentally caught by the general test carve-out that used to suppress its own engine spawn —
  confirmed by direct code read (`FicheroApp.swift:182-190`) but no dedicated unit test for this
  specific predicate was found this pass, and the issue's own UI tests
  (`ColdLaunchReachesLibraryUITests`, `LaunchPerformanceUITests`) were not re-run to confirm they
  now pass end to end.

### C. Readiness, health, and the change-stream handshake

- `engine.health-green-does-not-mean-every-route-works` — **[BROKEN, ongoing risk, no single
  fix]** (→ #4874, filed this pass) recorded as a standing architectural fact, evidenced this
  week: a missing declared dependency (`pytz`) made every workflow run-status read return 500
  while the top-level health probe stayed green (fixed 670772e77). No behavior in this spec
  claims the readiness handshake validates more than "the process is up and answering" — stated
  here so a future reader doesn't assume health-green implies route-correct.
- `engine.readable-py-import-is-a-startup-single-point-of-failure` — **[OK]** (#4875) a broken
  `knowledge/readable.py` import costs only the readable-paragraph route: the engine starts, and
  `GET /api/kg/render/entities/{id}/readable` answers 503 naming the module. Ruled 2026-10-17:
  isolate that one module, lazily, inside its route; the rest of the monolith keeps eager imports
  (a broken module elsewhere should still fail loudly at start). Pinned:
  `fichero-server/tests/unit/api/test_engine_starts_without_readable_4875.py`.
- `engine.provider-keys-pushed-every-connect` — **[PARTIAL, cross-referenced, not restated]**
  (→ #4534; see `ai/ai-settings.md` (section K, provider keys) for the pinning, not duplicated here) `finishSuccessfulConnect`
  pushes app-owned provider keys to the engine on every successful connect
  (`supplyProviderKeysToEngine`, `EngineLifecycleController+ProviderKeys.swift`) — the mechanics
  of key storage/verification, and that spec's own test citation, are that spec's territory.
- `engine.reconnect-heartbeat` — **[OK]** (pre-existing) heartbeat-driven liveness with alarm
  suppression on recovery. Pinned: `HeartbeatLowersAlarmTests`,
  `SpawnedEngineLivenessWaitTests` (`fichero/Tests/Unit/general/App/`,
  `fichero/Tests/Unit/general/Transport/`).
- `engine.live-updates-pause-ux` — **[GAP, split territory]** (#3403) the connection-level
  reconnect loop above is built; the UI-visible "Live updates paused" banner and per-store
  pause/resume state (`LiveUpdatesPausedPill.swift`, `ObservableDomainStore`) are NOT this
  spec's own behaviors — they belong to `harness/observable-data-layer.md` (queued, not yet
  written). Recorded here only so this issue isn't silently dropped from every spec's view.
- `engine.new-window-does-not-reauthenticate` — **[PARTIAL, structural inference, not pinned]** (#3362)
  (#3362) since only the app-scoped controller writes `EngineSession` and windows merely
  observe, a new window opening cannot itself trigger reconnect or token rotation by
  construction — but no test specifically exercises "open a second window, assert no
  reconnect/no token change," so this is inferred from the architecture, not proven by a named
  test.

### D. The library connection axis (separate from the engine process axis)

- `engine.library-load-not-transactional` — **[GAP]** (#3989) the library open/load/close
  lifecycle is still ad-hoc: `LibraryManager` tracks `loadedLibraryIds`/`loadingLibraryIds` as
  separate `Set<UUID>` properties (`LibraryManager.swift:46-47`) rather than one explicit
  per-library `loadState` (`unopened → granting → loading → loaded | failed(Error) → closing →
  closed`). This is the LIBRARY half of the two-axis ownership ruling — the app owns the
  process (built, see section A above); the library owns its own connection state (not built).
  A `grantedLibraryIds`-style third set, named in the issue's own text, was not found under that
  name this pass — not confirmed consolidated away or never existing.
- `engine.owner-opened-library-is-served` — **[OK]** (#5464) a project the app has open is never
  refused by its own engine, wherever it lives: when the owner (loopback + the bootstrap token)
  notes a `.fichero` package through `POST /api/registry/add`, as the app does for every project it
  opens, the library-path check accepts that exact package for the life of the engine process, and
  forgets it when the owner removes it from the registry. The check stays fail-closed for everything
  else: an unknown path, the package's folder or a sibling, and a package registered by a non-owner
  caller (a paired device, a remote session) are still refused (403
  `library_outside_allowed_locations`, logged `failed_check=roots`). Before, an unsandboxed engine
  (Dev Local external) refused projects in a folder outside the fixed roots (~/Fichero Test
  Library) on every Activity poll, since it cannot read the app's bookmarks. Pinned by
  `fichero-server/tests/unit/api/test_owner_opened_library_is_served.py`.
- `engine.reconnect-re-registers-open-projects` — **[OK]** (#5468) the engine serves a registered
  project only until it stops, so an engine that restarts while the app keeps running would refuse
  every open project (403, `failed_check=roots`) until the app relaunched. Each open project's change
  stream registers it again before every reconnect (never the first connect), through the same
  `KnownLibraryRegistryStore` call an open makes (`noteReconnected` lifts this session's de-dup for
  that one path, then `noteOpenedLibrary` posts `POST /api/registry/add`), so the stream and every
  later request find the project served. Wired in `LibraryReference.changeStream`
  (`fichero/fichero/Models/LibraryManager.swift`, `beforeReconnect`). Pinned through the real
  reconnect loop by `fichero/Tests/Unit/general/Transport/ChangeStreamReconnectRegistersLibraryTests.swift`.
- `engine.release-keeps-the-project-registered` — **[OK]** (#5563) an agent or operator can release a
  project without unregistering it: `POST /api/registry/release` (the audited `library.release`
  action; CLI `fichero registry release-library`, MCP `fichero_library_release`) closes the engine's
  connection to it and stops its background work, as a close does: its job threads finish the page
  in hand and its waiting jobs wait, and its conversion stops at a page boundary. The project stays
  in the registry and the app's sidebar, and the next request naming it opens it as before, its jobs
  carrying on. A release never opens a project to release it (`not_open`), and never starts a
  conversion or a snapshot (#5562). It is refused, saying which, while a workflow run or batch is
  going in the project, since a run has no page-boundary stop. `DELETE /api/registry/{path}` (CLI
  `library close`) is still the one that unregisters. Pinned through the real route by
  `fichero-server/tests/unit/api/test_release_project.py`.

### E. Typed errors, not silent fallbacks

- `engine.error-detail-reaches-the-caller` — **[PARTIAL]** (#5094, #3931) 216 call sites (up from the
  issue's own count of 182, re-measured fresh this pass) discard the engine's error body via
  `case .undocumented(let statusCode, _)` — the underlying taxonomy
  (`AccessError.classify(statusCode:body:)`, `DenialBody.decode`) exists and works; these sites
  simply never feed it. A 403 with a `detail` explaining exactly why (e.g. "Library path is not
  in an allowed location") is unreportable at these sites — the user gets a generic failure. The
  issue's own guidance (fix the shared generator/helper seam, not a 216-site hand-sweep) still
  stands.
  **Engine half (#5094), WITHDRAWN as app-wide (review 112):** the one shared `ErrorDetail` body (`api/errors.py`; `detail` is a string or an object) is no longer declared on every operation. An app-wide 400/403/404/409 made each one a typed case in the generated client, which broke the Swift branches that read those statuses through `.undocumented(...)` (296 sites, e.g. Grant Access's 403 `code` in `ImportService+Ingest.swift`) and the build cannot catch it. The rule now: declare `responses={400: {"model": ErrorDetail}, ...}` per route where a client reads the body, as #5089 did. The app-wide assertions in `test_every_operation_declares_its_refusals_5094.py` are strict xfails until that per-route pass lands. Still open: the per-route declarations, and the Swift half (#3931: the 216 `.undocumented` sites).

### F. Distribution and bundle hygiene (P3, not urgent)

- `engine.dmg-mas-byte-identical-guard` — **[OK]** (#3982) DMG and App Store are configurations of
  one `Fichero` target sharing one "Embed Fichero Server" phase with one unconditional source path;
  a second phase, a second source, or a branch on the channel fails the guard. Pinned:
  `fichero-server/tests/unit/scripts/test_embed_phase_one_engine_for_dmg_and_mas_3982.py`. The
  sandbox-path half of the issue (MAS container HOME) is not covered here.
  Built: the sandbox-path half was already covered: with HOME set to a sandbox container, a project outside it is served only under a security-scoped grant and refused without one (`fichero-server/tests/unit/api/test_library_path_allowlist.py`: `test_security_scoped_grant_allows_library_outside_container_home`, `test_ungranted_library_outside_container_home_is_rejected`).
- `engine.bundle-trim-litellm` — **[GAP]** (#3929) `litellm` (+ the AWS SDK it drags in via
  `botocore`, ~84 MB) remains a full dependency though project policy says LLM calls route
  through langchain providers and litellm is used for pricing-lookup ONLY; not vendored down or
  made lazy.
- `engine.launch-profiler-hangs` — **[GAP, unverified without re-profiling]** (#3979, #3980)
  two main-thread hangs (~601ms, ~991ms) and a 729ms atfork static-init cost were measured by
  Instruments 2026-07-17; whether they still fire needs a fresh trace, not a source read.
- `engine.sandboxed-dev-embedded-footgun` — **[PARTIAL]** (#3993) whether the
  `Fichero (App Store)` target still exposes a sandboxed "Dev Embedded" configuration (the
  reported footgun — selecting it silently rejects `~/code` libraries) was not conclusively
  re-checked against `project.pbxproj`'s current target/configuration mapping this pass.
  Built 2026-12-01: checked, and held by a guard: the second App Store target is gone (`config.mas-is-a-configuration`), and `scripts/check_mac_app_store_target.py` fails if any configuration but `App Store` is signed with the App Store entitlements or if the `Fichero (App Store)` scheme names a configuration other than `Release` and `App Store` (`fichero-server/tests/unit/scripts/test_check_mac_app_store_target.py`: `test_another_configuration_signed_with_the_app_store_entitlements_is_caught`, `test_the_app_store_scheme_running_a_dev_configuration_is_caught`, `test_the_real_project_has_no_sandboxed_dev_build_of_the_app_store_app`). Not built: a Mac build and run of that scheme.
- `engine.uds-default-at-rest` — **[GAP]** (#4037) the engine's own at-rest listen socket is
  still HTTPS/TCP by default (per `transport/transport-http-uds.md`'s own behavior table); the
  uvicorn-binds-UDS-by-default design (removing the `portConflict` failure class entirely at
  the source) has not been adopted. This is the one item in this milestone that most overlaps
  `transport-http-uds.md`'s territory — cited there, not duplicated as a competing claim; that
  spec's own maintainers should decide which spec's milestone eventually owns the fix.
- `engine.embed-filelist-stays-current` — **[OK]** (#4909) the manifest that tells Xcode's
  Embed phase which engine sources to copy into the app must stay current with the real engine
  tree — a source missing from it means edits to that file are silently never picked up by the
  built app. Pinned: `scripts/check_engine_embed_filelist.py` (green, 785 sources) and
  `fichero-server/tests/unit/scripts/test_check_engine_embed_filelist.py`; to refresh run
  `scripts/regen_engine_embed_filelist.py` and commit the result.

### G. Logs that stay bounded, and stale engines the app ends (owner's order 2026-10-30)

Why: one machine's `engine.log` grew to 166 MB (another 57 MB) because the app captures the engine's
stdout/stderr into it (`EmbeddedBackendService.engineLogURL`, opened by `openEngineLogHandle`) and the
engine's own `RotatingFileHandler` (`core/logging.py`, 10 MB x 5) never sees that raw stream. One line
(`Failed to create embedding for ...`) was written 380,611 times. Twice a tester's Mac kept an
errant `Fichero Server` from an earlier run, and the new app could not reach its own engine.

- `engine.log-rotates-by-size` — **[PARTIAL]** (owner 2026-10-30; under umbrella #3947, a dedicated issue is requested) `engine.log` is rotated by size, default
  10 MB, keeping the last 5 (`engine.log.1` .. `engine.log.5`), whoever writes it. Built in the engine, not
  the app: the app passes the log path as `FICHERO_ENGINE_LOG_PATH`; the engine (`core/engine_log.py`)
  rotates at its own start and then every few seconds while running, by renaming the files and re-pointing its own descriptors 1 and 2 at a fresh `engine.log`. **A rotated file is never replaced**: a process that inherited stdout/stderr (the embedder's workers, any subprocess) keeps writing to the inode it was given, wherever the file now lives, so nothing it writes is lost until that file is itself rotated out past the 5 kept. A file already more than twice the cap (the 166 MB case) is cut to its last 10 MB IN PLACE (same inode, tail written at offset 0 and truncated), after our own writer has moved off it. Python-level writes (`print`, `sys.stderr`) retry through the descriptor swap (`dup2` onto 1/2 is not atomic on macOS: an unretried write can fail with EBADF); a C-level writer (torch, faulthandler) that lands inside that instant may lose one line. A holder of a rotated file keeps its disk space until it exits (known edge). Start order: the rotation and prune run before the embedder's seed is forked (so the seed inherits the fresh descriptors) and the rotation thread starts only after it (`activity.lane.embedder-forks-before-threads`, #6237); both after the `FICHERO_RUN_MODULE` hand-off. No env variable (a uvicorn dev engine, the tests) = no rotation. *Test:* `fichero-server/tests/unit/core/test_engine_log.py` (rotation, the 5 kept, a huge file cut to its tail, a live process writing through `print`/`sys.stderr`, a FORKED child holding the old fd loses no line), `fichero-server/tests/unit/db/test_embedder_forks_before_threads_6237.py::test_with_a_log_path_the_rotation_thread_starts_after_the_seed`. PARTIAL: the app's one-line env hand-over (`+Spawn.swift`, `FICHERO_ENGINE_LOG_PATH`) is written but unbuilt.
- `engine.logs-pruned-at-launch` — **[PARTIAL]** (owner 2026-10-30; under umbrella #3947, a dedicated issue is requested) at engine start, files in the current
  log's folder that are rotated beyond the 5 kept, and any `*.log`, `*.log.N` or `*.log.gz` there older than
  14 days, are deleted. Never the current log; never a directory, a symlink, or any file outside the folder
  the current log is in, and only when that folder is a REAL `Logs/Fichero` (neither it nor `Logs` is a
  symlink, and its resolved path ends `Logs/Fichero`: a link elsewhere, or any other folder named Fichero,
  deletes nothing). The engine is started by the app at every launch of a distribution build, so this
  is "at launch"; an app set to a remote host only never runs it (known edge). *Test:* same file. Engine side tested 2026-10-30; PARTIAL until the Lead's build proves the app passes `FICHERO_ENGINE_LOG_PATH` (one line in `+Spawn.swift`, written unbuilt).
- `engine.repeated-log-line-collapses` — **[OK]** (owner 2026-10-30) a log line that repeats (same
  message template and the same exception type when a `cause` is given, the arguments may differ) is written the first 5 times in a minute; the rest are held
  back and the next occurrence after the minute writes ONE line, "<template> — repeated K times in the
  last minute", then starts a new window. Applied first to `Failed to create embedding for %s: %s`
  (`db/__init__.py`). A repeat held back and never followed by another occurrence is not announced (the
  summary needs a next line to ride on); a different cause under the same template is its own line and is never
  hidden by a burst of another; `extra` reaches both the written line and the summary, so a site that `note`d the
  failure ledger keeps its `ledgered` flag and the ledger counts the cause once; `core/log_throttle.py`. *Test:*
  `fichero-server/tests/unit/core/test_log_throttle.py` (`test_a_different_cause_is_not_hidden_by_a_burst_of_another`),
  `fichero-server/tests/unit/core/test_failure_ledger.py::test_a_collapsed_ledgered_line_is_counted_once` (#6314).
- `engine.stale-engines-ended-at-launch` — **[PARTIAL]** (owner 2026-10-30; review 2026-10-30; umbrella #3947, a
  dedicated issue is requested; supersedes the environment-reading `terminateOrphanEngines` rule of #2079 only in how the
  process is identified) before the app starts its own engine it ends the engine processes an earlier run left
  behind. **Which processes count as stale**, all of: (1) the REAL executable, from `proc_pidpath` (never `ps`'s
  argv[0], which a process can set to anything), is `<Fichero*.app>/…/Fichero Server.app/Contents/MacOS/Fichero
  Server`: the helper INSIDE an outer bundle named `Fichero*.app`, so a helper in /tmp or a build folder is not
  ours; (2) it belongs to this user; (3) its parent is launchd (pid 1) or no longer running: an orphan; (4) its
  environment records `FICHERO_PARENT_PID` (set by every app spawn) and that names this app or a process that no
  longer exists. **A launchd-parented helper with NO recorded parent, or whose environment cannot be read, was not
  started by an app run (`open`, a kept-warm or shared engine, #5272): it is SPARED, as the #2079 rule did: when in
  doubt, spare.** (5) never pid 1 or below, never this app's own pid. **Never ended:** a uvicorn/python dev
  engine (a venv or system Python is not a bundle: the maintainer's external dev engine, #6244, is out of scope by
  construction); another user's process; any helper whose parent is alive (this app's own engine, the engine of a
  currently running other copy of the app, found as a live parent process in the table: two copies = two bundles,
  each live while its own app process runs; one a person started from a shell). **How:** SIGTERM, then
  `TerminationDeadlinePolicy.quit` (2 s grace, SIGKILL, half a second to observe), awaited before the app decides
  to spawn (`engine.orphan-sweep-precedes-spawn-decision` is unchanged). Immediately before EACH signal the pid
  is re-read (parent, owner, real path) and signalled only if still the process that was chosen (a pid is reused
  once its process dies). A killed orphan's socket file is a socket nobody listens on, which the engine's own
  claim reclaims (`uds_claim.claim_uds_path`); its port is free once it is gone. **Reported:** one line in the app
  log, once, naming the pids, and a one-line notice in the connection status ("Ended 1 leftover Fichero Server from
  an earlier run."); a later launch step that ends nothing leaves a notice already showing in place. The App Store
  build has no sweep (#3749), unchanged. The decision is a pure function of a process table
  (`StaleEngineSweep.pidsToEnd`). *Test:* `Tests/Unit/general/Services/StaleEngineSweepTests.swift` (orphan ended;
  helper of a live app kept; launchd-parented helper with no recorded parent kept; recorded app still running kept;
  dev uvicorn kept; other bundle with a live parent kept; helper outside a `Fichero*.app` kept; pid 1, other
  user's and own pid kept; a reused pid is not the chosen one; the `KERN_PROCARGS2` read), and
  `fichero-server/tests/unit/api/test_one_engine_per_socket.py` (a SIGKILLed engine's socket is reclaimed; run,
  14 passed). PARTIAL: written without building. `StaleEngineSweep.swift` and the libproc/sysctl reads were
  compiled and run standalone with `swiftc`; the Xcode build, `StaleEngineSweepTests` and the notice in the
  connection popover have not been built or run.

### H. Launch speed and health under load (owner 2026-11-06: #6371, #6372; built on #6370's signposts and #6375's finding)

The owner's timing log (Xcode, Dev build, load about 10; re-measured on a release build before any budget is final) read, in ms from process start: window first frame ~11,000; engine process launched 9,600; first health answer 26,900 (seven probes timed out at 1,001 ms); authenticated ready 27,900; first library initialised 28,300; second 31,900; all libraries ready 35,800. The same console showed `connect(...) Connection refused errno 61` on the app's socket from the health probe, AI defaults, chains, workflows, providers and the documents roots, each retried, and the security-scoped folder access for three projects refused outright (#6375). After launch the heartbeat logged `health N ms -> nil (transport error)` at about 189 s, 240 s and 706 s (fast failures of 33-216 ms, not timeouts) with the next probe green, and earlier `HTTPClientError.remoteConnectionClosed`; health normally answers in 16 ms but took 200-500 ms while libraries loaded (#6372). What the code says today: the engine sets no `timeout_keep_alive` in its uvicorn kwargs (`__main__.py:528-560`), so uvicorn's default of 5 s applies, and the heartbeat probes every 5 s (`AppState+Heartbeat.swift:15`) over AsyncHTTPClient's pooled connection, which is exactly the race the owner suspected; `/api/health` is answered on the event loop except for an open library's count (#5228, `main.py:2198`), and the heartbeat sends no library header; the readiness loop sleeps `min(attempt, 5)` s between probes with a 2 s per-probe timeout (`AppState+HealthCheck.swift:20-22`, `EngineReadinessProbe.healthTimeout`); the engine's own startup stamps exist (`_stamp("main() entry")` … `_stamp("serving on UDS — health can now answer")`, `__main__.py:239-565`) and the app's `LaunchProfile.milestone` lines and signposts exist (53 call sites), so the measuring instrument of #6370 is partly built and nothing reads it per run.

- `engine.launch.no-engine-call-before-ready` — **[PARTIAL]** (#6375, #6371) app. *Built (2026-11-29, #6371, Swift, not compiled or run here):* a library opened before the engine is ready is queued (`LibraryManager.loadAndRegister` → `openedBeforeReady`) and its folder grant and registry note run once when it is ready; the stopped-at-quit alert's check re-runs when the engine becomes ready (`StoppedAtQuitAlert.checkKey(libraryIds:engineReady:)`); the AI-defaults loads (`ModelChipToolbarItem`, the workflow bar) run in tasks keyed on `isBackendRunning` and return at once while it is false. Tests: `fichero/Tests/Unit/general/Models/NoEngineCallBeforeReadyTests.swift` (`testOpensWaitForTheEngineThenRunOnce`, `testTheLaunchAlertChecksAgainWhenTheEngineIsReady`). *Not built:* the stub-engine acceptance below (zero requests before the first health answer, the grant retried after a heartbeat), and the other launch callers (chains, workflows, providers, the documents roots). *Intent:* No caller dials the engine before the readiness probe has answered: every store, service and view that needs the engine at launch awaits ONE readiness gate (the controller's `probeBackendReadiness` → `isBackendRunning`), so the console of a launch whose engine takes 10 s shows the probe's own lines and no other `Connection refused`; the security-scoped folder grants (`SandboxAccessService.createSecurityScopedAccess`, from `FolderAccessManager`) are made after ready and, if one fails, retried once after the next green heartbeat, never dropped, so a project never opens without its access. Acceptance: with a stub engine that starts listening 3 s after spawn, the count of requests the stub sees before its first health answer is 0; the three projects' grant calls arrive after it; a grant that fails once is sent again after the next heartbeat and the project is not marked open until it lands. *Decided here:* one gate, the one that exists, rather than per-caller retries, because N retrying callers is what the console showed. What is built reads that one state (`isBackendRunning`) in three ways, all driven by its change and none polling: the open queue, the alert key and the AI-defaults tasks' `.task(id:)`.
- `engine.launch.health-answers-before-the-rest` — **[PARTIAL]** (#6371 finding 1; continues `engine.cold-start-defers-eager-imports`) engine. Built (2026-11-06): the app database opens, the built-in providers are seeded and Multi-user is gated in a background task the lifespan starts as it yields (health does not wait for it); `GET /api/health` carries `starting: ["app-db"]` until then and every other request waits for it (`_wait_for_the_app_database`), so the SF9 `loadProviders()` race stays closed by a gate, not by order (`fichero-server/tests/unit/api/test_provider_seed_after_yield.py`, which replaces the old pin that seed ran before the yield). Not built: `routes` and `models` in `starting` (the route modules import before the "serving on UDS" stamp, so health cannot answer ahead of them without a thin health-first app), the 1.5 s / 2 s budgets measured on a release build, and the Swift display of `starting`. The engine listens and answers `/api/health` before it does anything not needed for that answer: route modules beyond health and the registry, the app database open and its migrations, the Kraken, spaCy and model checks, the prewarm all run after `_stamp("serving on UDS — health can now answer")`, and health says what is still starting (`starting: ["app-db", "routes", "models"]`, emptied as each finishes) so the app can show real progress instead of a spinner; the readiness probe's second half (authenticated `GET /api/registry` 200, `engine.readiness-probe-proves-routes`) is unchanged and becomes true once the app database is open. Acceptance: on a release build with a warm disk, the stamp "serving on UDS" follows "main() entry" within 1.5 s and health answers within 2 s of spawn; the registry answers within 2 s more; `test_engine_cold_start_perf.py` (back in verify-all, #6370's second half) pins both with the budget. *Decided here:* health before the app database, because the probe only needs the process up; the registry is where the database is first needed.
- `engine.launch.budgets-per-step` — **[GAP]** (#6371, #6370) app and engine. Each launch step has a budget, measured by the signposts and stamps that exist and written as one per-run summary line (`LaunchProfile` "launch summary": each interval's ms against its budget, the slowest first), and a step over budget on a release build is a failing perf test, not a log line nobody reads; that test runs in the release-build gate only (the `scripts/gate perf` leg and `LaunchPerformanceUITests` on a release build), never in the builder's ladder, so a slow launch raises an issue or an alert and blocks no unrelated batch (manager's condition, 2026-11-06). Budgets (release build, warm disk, three libraries; owner to confirm after the first release-build measure): process start → window first frame 1,500 ms; → engine spawned 500 ms after first frame; spawn → first health 2,000 ms; first health → authenticated ready 1,000 ms; ready → front library ready 1,500 ms; → all libraries ready 3,000 ms; so the whole launch to "all libraries ready" is under 9 s against the 35.8 s measured. `AppState.init` starting at ~8,200 ms is measured first (debug dyld and symbolication, or real work) and gets its own budget once known. Acceptance: a launch's summary line names every interval with its ms and budget; `LaunchPerformanceUITests.swift` (exists, `fichero/Tests/UI/general/Launch/`) reads the summary and fails on any interval over budget on a release build, and only reports on a debug one. *Decided here:* the summary is the app's own log line, not Instruments, because the owner reads the console; Instruments gets the same signposts for free.
- `engine.launch.library-lists-load-on-demand` — **[GAP]** (#6371 finding 3) app. At launch a library loads only what the sidebar and the front pane show; its workflows list (~1-2 s), its comparisons (~1.6 s) and the other per-library lists load when a pane that shows them first appears, and stay loaded; the open libraries after the front one load in parallel (built, #5228) and a sidebar selection superseded during the load is cancelled, not awaited (the 3.1 s one). Acceptance: with three libraries and no Workflows or Compare pane open, the stub engine sees no workflows or comparisons list request during launch; opening a Workflows pane sends one; two selections in quick succession during launch make the first's load cancel (its request is not awaited and writes nothing).
- `engine.launch.window-asks-again-when-engine-ready` — **[PARTIAL]** (#7078) app. A window that began loading its library before the engine was ready asks for the load again once the engine is ready, when the library is neither loaded nor loading; the pane never stays on "Loading documents…" for good. The re-ask runs in its own task, so a slow or failing load does not delay the change stream, the activity store or the font loads. It never releases a sandbox-grant gate that is set (a grant may be in flight, #3986-A, #3773); a grant that throws clears its own gate, so the re-ask then loads and the load reports its own failure. Acceptance: with a gate set and the engine ready, the re-ask leaves the gate set and starts no load; after `grantDidFail` the gate is clear; the re-ask sits in its own `Task` ahead of `changeStream.start()` (`LaunchWindowLoadTests`, Swift, unrun: needs compile).
- `engine.launch.sidebar-built-once-and-no-focus-churn` — **[GAP]** (#6371 findings 4 and 5) app. `SidebarItemBuilder.buildLibraryGroup` runs at most once per library per change of its documents during launch (the prefetch's rebuilds coalesced to one per run of the main loop), so a two-library launch builds at most four times, not about 25; and the launch emits no "FocusedValue update tried to update multiple times per frame" (the publisher that writes a focused value more than once per frame is found by setting a symbolic breakpoint on the warning and writes once). Acceptance: a counting seam on the builder records ≤ 2 builds per library in a launch with 0, 1 then 2 items; the launch UI test's console capture has no line matching "FocusedValue update tried to update multiple times".
- `engine.health.probe-survives-a-closed-keep-alive` — **[PARTIAL]** (#6372) app and engine. Built (engine, 2026-11-06): the UDS, TCP and single-listener uvicorn configs carry `timeout_keep_alive=20` (`KEEP_ALIVE_SECONDS`), pinned by running `main()` for real and probing one connection across a 7 s idle (`fichero-server/tests/unit/api/test_engine_keep_alive_outlasts_the_probe.py`, fails at 5 s). Not built: the app's one retry on a closed connection (Swift, held). A health probe that fails with a closed or reset connection (`remoteConnectionClosed`, ECONNRESET) retries once at once on a fresh connection before the heartbeat declares `notResponding`, so a keep-alive the engine closed between two probes never flips the status; and the engine's uvicorn `timeout_keep_alive` is set to 20 s, four probe intervals, so the race stops happening rather than only being survived. A probe that fails twice, or times out, still fails closed as today. Acceptance: a stub server that closes idle connections after 1 s, probed every 2 s over one pooled client, produces zero `notResponding` over 60 s with the retry and several without it (the reproducing test); `uvicorn.Config` is built with `timeout_keep_alive=20` for the UDS and the TCP server (`test_engine_keep_alive_outlasts_the_probe.py`). *Decided here:* both halves, because the retry alone leaves a 5 s status flap on every other kind of closed connection and the keep-alive alone leaves the probe fail-closed on a single dropped frame. Built 2026-11-08 (app): the readiness probe retries once at once on a fresh connection when its error is a closed or reset connection (`EngineReadinessProbe.isClosedConnection`, `HeartbeatRetriesClosedConnectionTests`; Swift not compiled here); the stub-server reproduction over 60 s is not written.
- `engine.health.answers-fast-under-load` — **[PARTIAL]** (#6372) engine and app. Built (engine, before this step, #5228): a health call without a library header runs on the event loop, never on the thread pool and never asks `db_manager` (measured 2026-11-06: 200 probes beside sixteen busy threads, p99 well under 50 ms, 0 pool calls); no test is committed for it because it passes without any change. Not built: the heartbeat's probe-latency signpost and the over-100 ms log line (Swift, held), and the perf test's 1,000-page library opening. `GET /api/health` without a library header never waits on database work, a lock or the thread pool: it answers from memory on the event loop within 50 ms at the 99th percentile while two libraries load and a run is going; the library-scoped health (a document count) is a different call the heartbeat does not make; the heartbeat records each probe's latency as a signpost interval (#6370) and logs one line when a probe takes over 100 ms, naming the ms. Acceptance: a perf test runs 200 probes while a 1,000-page library opens and a workflow runs and asserts p99 ≤ 50 ms and no probe touching `db_manager` (a counting seam on the thread pool sees 0 health calls); the heartbeat's log in that run holds a line for any probe over 100 ms and none otherwise.
- `engine.launch.saved-libraries-probed-off-main` — **[PARTIAL]** (#7105) app. Built, not compiled or run (a worker does not build): restoring the saved libraries asks whether each path exists off the main thread, every path at once (`SavedLibraryProbe`), and the main thread waits 1 s (`SavedLibraryProbe.timeout`) for the answers; the libraries that answered open before the first frame as before (#4036). A path whose volume has not answered is not opened and not pruned: it stays in the saved list (`unansweredSavedLibraryPaths`, which `saveOpenLibraryPaths` writes back), and when its answer arrives it opens without becoming the current library, or is reported missing. The Global library's canonical-key comparison (it resolves symlinks) runs only for a path that answered. Measured before: one launch reached `connect() entry` at 110,819 ms with a saved library on a volume that did not answer. Acceptance: with a path whose probe blocks, `restoreSavedLibraries(probeTimeout: 0.2)` returns in under 2 s with the other library open and both paths still saved; releasing the probe opens the library and leaves `currentLibraryId` alone; a late answer of missing drops the path (`fichero/Tests/Unit/general/Models/SavedLibraryProbeTests.swift`, Swift, unrun: needs compile; the probe alone was compiled and run with swiftc).
- `engine.launch.mcp-tools-after-ready` — **[OK]** (#7105; continues `mcp.client.tools-survive-a-restart`) engine. The saved MCP servers' tools load after the warm-up task: the readiness signal, the idle wait and the tool stack's import in the executor. Started as the lifespan yielded, the load imported the tools package on the event loop and connected to every server during the launch (the loop was held 4.9 s on the owner's launch). One server has 5 s to connect and list its tools (`mcp.manager.CONNECT_TIMEOUT_SECONDS`); past it the load raises TimeoutError for that server and goes on to the next. Acceptance: in a lifespan, no sync before `_mark_first_registry_200`, one after the warm-up's "complete" stamp (`fichero-server/tests/unit/mcp/test_mcp_tools_load_at_start.py`); a server that hangs costs its timeout and the next server's tools still load (`fichero-server/tests/unit/mcp/test_mcp_manager.py`).
- `engine.launch.tool-stack-not-before-ready` — **[OK]** (#7105; continues `engine.cold-start-defers-eager-imports`) engine. Nothing imports the workflow tools package (langgraph, Quartz, defusedxml: 603 modules and 1.1 s of CPU on a worker machine) before the readiness signal and the idle wait. The Vision locale warm-up, whose import of `workflows.tools.vision_base` ran on the event loop before the lifespan yielded, runs in `_warm_workflow_stack`. A quit with no run tracked does not import the checkpointer to pause nothing. Acceptance, by module presence in a subprocess: one second after the lifespan yields with no readiness signal, `defusedxml` and `fichero_server.workflows.tools` are absent; after that lifespan exits, `langgraph` is absent (`fichero-server/tests/unit/api/test_lazy_engine_imports.py`).
- `engine.launch.app-import-module-budget` — **[OK]** (#7105, #3950) engine. Importing `fichero_server.api.main` loads at most 823 modules (`MODULE_BUDGET`); it was 829 and is 817 with `xml.sax` and `statistics` imported where an export or a run's timing first uses them. Acceptance: `test_module_count_budget_at_app_import` (`fichero-server/tests/unit/api/test_lazy_engine_imports.py`).
- `engine.launch.engine-health-budget` — **[PARTIAL]** (#7105) engine. Built: a perf test starts `main()` on a private socket with a scratch home and a scratch base that has one saved, enabled MCP server which never answers, twice, and asserts the first `/api/health` 200 within 8 s of the spawn and the engine's CPU at that answer under 1.6 times the CPU the same process had used when its app import ended (`HEALTH_CPU_BUDGET_APP_IMPORTS`; the lower of the two launches for each figure). The CPU budget is a ratio because CPU seconds read 2 to 3 times higher at a load average near 100: 4 s of CPU passed on the base on a quiet runner and failed on the fixed engine on a loaded worker. It prints both figures beside the load average and records both in the perf ratchet; the sweep's workload w1 runs it (`fichero-server/tests/perf/test_engine_launch_budget_perf.py`, `harness.toml`). Measured on a worker machine at load averages of 114 to 142, nine launches each: 1.73 to 2.08 before the three lines above (6.95 to 10.78 s of CPU), 1.36 to 1.47 after them (5.38 to 7.77 s). Not done: a green wall figure. On the same loaded machine the first health answer took 16 to 21 s after the fixes (red against 8 s) and 34 to 37 s before; no run on a quiet check runner has been read.
- `engine.launch.app-budgets-from-launch-profile` — **[PARTIAL]** (#7105; a first slice of `engine.launch.budgets-per-step`) app. Built: `perf_log_readers.launch_budgets` reads one launch's `LaunchProfile` lines and holds `LibraryWindow first onAppear` to 3,000 ms from process start and `connect() entry` to 1,000 ms after `applicationWillFinishLaunching`; a log missing a milestone is a red that names it; `scripts/perf_launch_check.py LOG` exits 1 unless both hold and prints the figures as a last `LAUNCH-RESULT` line (`fichero-builder/tests/test_launch_budgets.py`, which also holds the milestone names to the strings the app logs). Not built: the nightly step that launches a Dev Local build on the check runner with a scratch saved-libraries list and hands its log to the script, and the recorded baseline; both need a build and a GUI session on the runner.
- `engine.dev-local-starts-its-engine` — **[PARTIAL]** (#7104) app and script. Running the `Fichero (Dev Local)` scheme (Debug, `.debugExternal`) starts its own engine: when nothing answers on the socket within about 1 s, the app runs `scripts/start_dev_local_engine.sh` from the checkout it was built from (`Configs/DevLocal.xcconfig` sets `FICHERO_DEV_CHECKOUT` for Debug only; Info.plist `FicheroDevCheckout` carries it, empty in every other configuration), with `FICHERO_PARENT_PID` set to its own pid so the engine exits with the app, then waits up to 90 s for the authenticated readiness probe, saying "Starting the dev engine from <checkout>…" in the connection view; if it never answers, the failure names the log `~/code/fichero-worktrees/.devlogs/dev_engine.log`. A socket that answers starts nothing; one that cannot be probed (`unusable`) starts nothing. The script takes the first Python that runs: `FICHERO_PYTHON_BIN`, the python of the engine venv inside the checkout's `fichero-server` folder, then `../fichero-gate/venv/bin/python` beside the checkout or beside the main checkout a worktree belongs to; with none, it says to set `FICHERO_PYTHON_BIN`, on stderr and in the log. Release and Dev Embedded are unchanged (never `.debugExternal`). **The socket** (2026-11-28): the app dials the container `tmp/fichero.sock` the script binds (`EngineConfig.udsSocketPath(sandboxed:…)`); unsandboxed, `NSTemporaryDirectory()` is the user's `/var/folders/…/T/`, which the app had dialled and reached only through a hand-made symlink. Sandboxed builds dial the sandbox's `tmp`, the same place; the script makes that folder when no sandboxed build has run yet (test `EngineTransportModeTests.socketPathFollowsTheSandbox`). **Library roots** (owner's ruling, 2026-11-27): Dev Local opens the owner's real libraries, so the script's roots are `~/Fichero Dev Test`, `~/Fichero Test Corpus`, `~/Fichero Projects` and `~/Fichero`, plus any `FICHERO_LIBRARY_ALLOWED_ROOTS` the caller has (added, never replacing: the owner's `~/.zshenv` exports it as `$TMPDIR` in every zsh; a scheme or xcconfig value reaches the script because `FICHERO_LIBRARY_ALLOWED_ROOTS` is on the allowlist the app passes: only `PATH`, `HOME`, `TMPDIR`, `USER`, `FICHERO_PYTHON_BIN`, `FICHERO_LIBRARY_ALLOWED_ROOTS` and `FICHERO_PARENT_PID` reach the script, never Xcode's `DYLD_*`; test `DevLocalEngineLauncherTests.dyldIsNotForwarded`), plus each line of `~/Fichero Dev Test/allowed_library_roots`; the engine's own state stays the scratch `~/Fichero Dev Test/state` behind `real_data_guard`. The app, `dev_engine.sh` and a hand start all run this script, so all serve the same roots. A project the dev engine still refuses for its folder (`library_refusal`) answers 403 with the guard's own words and code `library_outside_dev_roots` (never the generic `library_outside_allowed_locations`, whose Grant Access… cannot lift it), and the No Access view shows those words with Allow “<folder>”, which adds the project's folder to that file, restarts the dev engine and loads again; outside a Dev Local build it offers Try Again. Built, unrun in the app until the owner's next ⌘R. Tests: `fichero/Tests/Unit/general/Services/DevLocalEngineLauncherTests.swift`, `fichero/Tests/Unit/general/Views/Components/LibraryAccessDeniedViewTests.swift` (`devRootsRefusalOffersAllowFolder`), `fichero-server/tests/unit/scripts/test_start_dev_local_engine.py`, `fichero-server/tests/unit/api/test_rejected_library_path_names_no_library_5965.py`.

### Acceptance (end to end, a release build on a warm disk with three saved libraries)

Audit 2026-12-03: this section and the Build order below put the behaviours above into the builder's format; no
behaviour's text changed.

1. A cold launch writes one launch summary line naming every interval with its ms and its budget, and reaches "all
   libraries ready" within the budgets of `engine.launch.budgets-per-step`; the console holds no `Connection refused`
   from any caller but the readiness probe.
2. Quitting the app ends the engine it spawned; the next launch finds no leftover `Fichero Server`, and one left by a
   killed earlier run is ended before the spawn and named once in the connection status.
3. With another Fichero engine answering on the socket, the window offers the choice and waits for it; the app never
   spawns a second engine over it and never adopts one whose contract is not its own.
4. Opening a second window starts no reconnect and changes no token; a library removed for any reason stops its
   security scope first.

## Fold record for the 13 issues (Pass 2 — executed 2026-09-19)

All by NUMBER. All 13 moved onto #318 (`gh api -X PATCH .../milestone=318`) — every issue on
this legacy milestone found a real home, the first time that has happened in this program.
**Milestone #110 ("Engine - Connection & Startup Bulletproofing") reached zero open issues and
was closed** (`gh api -X PATCH .../milestones/110 -f state=closed`, never deleted). No issue was
closed by this pass — every "already built" finding was posted as GitHub-comment evidence with
"Left OPEN; not closing myself," per the standing rule.

**Moved onto #318, each now backing a named behavior above:**
- #3928 → `engine.launch-path-never-blocks-main`. **Verify-close comment posted**, naming
  `StartupWorkGateTests` by test name; stays OPEN (tag PARTIAL, not OK, for exactly that reason).
- #3931 → `engine.error-detail-reaches-the-caller` (stays BROKEN; the 216-site recount is worse
  than the issue's own 182, no comment needed beyond what the spec already states).
- #3947 → `engine.owned-by-app-not-window`, `.ownership-is-a-pure-function`,
  `.dead-reuse-guard-not-removed`, `.auto-respawn-bounded-backoff`,
  `.port-conflict-is-a-user-decision`. **Verify-close comment posted**, covering all five pieces
  by test name (`StartupWorkGateTests`, `PortConflictDecisionTests`, `BackendDropAutoRestartTests`)
  and naming what's still NOT built (the reuse-guard's physical deletion, the three-way ownership
  split, the library-connection axis/#3989); stays OPEN.
- #3968 → `engine.embedded-uitest-carve-out-unified`. **Verify-close comment posted** — the fix
  matches the diagnosed cause exactly, but no dedicated unit test was found and the issue's own
  two UI tests weren't re-run end to end, so the comment says precisely that; stays OPEN
  (PARTIAL).
- #3979, #3980 → `engine.launch-profiler-hangs`
- #3982 → `engine.dmg-mas-byte-identical-guard`
- #3929 → `engine.bundle-trim-litellm`
- #3989 → `engine.library-load-not-transactional`
- #3993 → `engine.sandboxed-dev-embedded-footgun`
- #4037 → `engine.uds-default-at-rest`. **Ownership decision made, not left as two competing
  claims**: this spec owns the "should the engine's own at-rest listen socket default to UDS"
  decision (a startup-lifecycle question, not a client-dial question); `transport/transport-
  http-uds.md` (which owns WHICH transport a client dials) got a prose cross-reference added
  pointing here, rather than restating or contradicting this spec's GAP tag.

**Split, not a clean fit — comment posted on each, both stay OPEN:**
- #3403 → moved onto #318 for now (the more-built half); **split-territory comment posted**:
  the reconnect/heartbeat backend loop is this spec's and built (`engine.reconnect-heartbeat`);
  the UI-visible pause banner and per-store state belong to `harness/observable-data-layer.md`,
  not yet written — recommended re-splitting once that spec exists rather than treating this as
  resolved by either spec alone.
- #3362 → moved onto #318; **comment posted stating this is an INFERENCE, explicitly not a
  verify-close** — the app-scope move removes the MECHANISM this issue describes (only the
  controller writes `EngineSession`, windows only observe), but no test pins "open a second
  window, assert no reconnect," and the issue was not manually reproduced against HEAD. The
  comment says this in so many words: "do not read this comment as built and tested."

**Net effect:** #110 dropped from 13 open to 0 and is now CLOSED. #318
(engine-startup-lifecycle) holds all 15 of its open issues (the 13 folded in, plus #4874/#4875
filed during Pass 1) — none closed, none recommended for closure by this pass.

## Build order

### Stage 1 — Launch in seconds, measured by a check

#### Step 1.1 — launch: one readiness gate, health before the rest, budgets per step, lazy lists, no churn (#6371, #6375, #6370)
- Behaviours: `engine.launch.no-engine-call-before-ready`, `engine.launch.health-answers-before-the-rest`, `engine.launch.budgets-per-step`, `engine.launch.library-lists-load-on-demand`, `engine.launch.sidebar-built-once-and-no-focus-churn`
- Tests: fichero-server/tests/perf/test_engine_cold_start_perf.py, fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift, LaunchCallersWaitForReadyTests.swift (not yet written), SidebarBuildsOncePerChangeTests.swift (not yet written), test_engine_health_answers_before_the_rest.py (not yet written)
- Size: M

Order: measure first (the per-run summary line and the release-build numbers, so every budget is set against a real figure), then the engine's health-first start, then the app's one gate and the folder grants' retry, then the on-demand lists and the builder coalescing. Engine before app within the step. A budget failure never blocks another lane's batch: the perf test is in the release-build gate only and its failure files an issue (or raises the run-failure alert on the owner's Mac), while the ladder sees only the summary line (manager, 2026-11-06). The budget figures above are the spec's defaults and are confirmed or corrected by the owner after the first release-build measure (`QUESTION (owner)` folded into `engine.launch.budgets-per-step`).

- test (to write): `test_engine_health_answers_before_the_rest.py` in fichero-server/tests/unit/api/ (the stamp order; health 200 with `starting` non-empty before the app database opens; the registry after)
- test (to write): `LaunchCallersWaitForReadyTests.swift` in fichero/Tests/Unit/general/App/ (a late-listening stub engine sees 0 requests before health; grants after ready; one retry)
- test (to write): `SidebarBuildsOncePerChangeTests.swift` in fichero/Tests/Unit/general/App/ (≤ 2 builds per library for 0, 1, 2 items)

#### Step 1.2 — health: the probe survives a closed keep-alive, and answers fast under load (#6372, #6370)
- Behaviours: `engine.health.probe-survives-a-closed-keep-alive`, `engine.health.answers-fast-under-load`
- Tests: fichero/Tests/Unit/general/App/HeartbeatLowersAlarmTests.swift, HeartbeatRetriesClosedConnectionTests.swift, test_engine_keep_alive_outlasts_the_probe.py (not yet written), test_health_never_touches_the_database.py (not yet written)
- Depends on: 1.1
- Size: S

Order: the reproducing test for the stale connection first (red), then the one retry and the keep-alive setting (green); then the health-under-load perf test and the probe-latency signpost. Depends on 1.1 only for the signpost summary it writes into; the retry and the keep-alive can land alone.

- test (to write): `HeartbeatRetriesClosedConnectionTests.swift` in fichero/Tests/Unit/general/App/ (beside `HeartbeatLowersAlarmTests.swift`: a stub that closes idle connections; zero `notResponding` with the retry)
- test (to write): `test_engine_keep_alive_outlasts_the_probe.py` in fichero-server/tests/unit/ (both uvicorn configs carry `timeout_keep_alive=20`)
- test (to write): `test_health_never_touches_the_database.py` in fichero-server/tests/perf/ (200 probes under load: p99 ≤ 50 ms, 0 thread-pool health calls)

#### Step 1.3 — launch figures a check reads: the engine's first health, the app's milestones, the main-thread hangs (#7105, #3979, #3980)
- Behaviours: `engine.launch.engine-health-budget`, `engine.launch.app-budgets-from-launch-profile`, `engine.launch-profiler-hangs`
- Tests: fichero-server/tests/perf/test_engine_launch_budget_perf.py, fichero-builder/tests/test_launch_budgets.py, to write: the nightly step that launches a Dev Local build on the check runner and hands its log to scripts/perf_launch_check.py
- Depends on: 1.1
- Size: M

Order: a green wall figure for the engine's first health on a quiet runner first; then the nightly app launch and its
recorded baseline; then a fresh Time Profiler trace that says whether the two hangs and the atfork cost still fire.

#### Step 1.4 — the launch fixes written unbuilt are compiled and run (#7078, #7105, #3928, #3968)
- Behaviours: `engine.launch.window-asks-again-when-engine-ready`, `engine.launch.saved-libraries-probed-off-main`, `engine.launch-path-never-blocks-main`, `engine.embedded-uitest-carve-out-unified`
- Tests: fichero/Tests/Unit/general/Models/LaunchWindowLoadTests.swift, fichero/Tests/Unit/general/Models/SavedLibraryProbeTests.swift, fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift, to write: a unit test of suppressesBootSideEffectsForUITesting
- Size: S

#### Step 1.5 — the older launch issues: profiled to ready, asking only for the first window, adopting at once, a layout that settles (#4538, #5228, #5257, #4690, #5628)
- Behaviours: `engine.launch-to-authenticated-ready-profiled`, `engine.launch-asks-only-for-what-the-window-shows`, `engine.adopting-a-live-engine-is-instant`, `engine.cold-start-defers-eager-imports`, `engine.launch-layout-settles`
- Tests: fichero-server/tests/unit/api/test_health_while_a_library_opens_5257.py, fichero-server/tests/unit/api/test_lazy_engine_imports.py, fichero/Tests/UI/general/Launch/LaunchPerformanceUITests.swift
- Depends on: 1.3
- Size: M

These five are triaged backlog lines, not lines of the Behaviors section; they are placed here so each has a step.
`engine.launch-layout-settles` waits on the owner's repro (For the owner).

### Stage 2 — One engine, owned by the app; the old ones ended

#### Step 2.1 — ownership and the conflict choice, compiled and run (#3947, #4896, #5512)
- Behaviours: `engine.ownership-is-a-pure-function`, `engine.dead-reuse-guard-not-removed`, `engine.conflict-waits-for-the-choice`, `engine.orphan-sweep-precedes-spawn-decision`, `engine.mcp-never-spawns-a-second-engine`
- Tests: fichero/Tests/Unit/general/Services/PortConflictDecisionTests.swift, fichero/Tests/Unit/general/Services/EngineSocketConflictTests.swift, fichero/Tests/Unit/general/Services/StartupWorkGateTests.swift, fichero-server/tests/unit/seams/test_mcp_never_spawns_an_engine_5512.py
- Size: S

#### Step 2.2 — logs bounded and stale engines ended, with the app's half built (#3947)
- Behaviours: `engine.log-rotates-by-size`, `engine.logs-pruned-at-launch`, `engine.stale-engines-ended-at-launch`
- Tests: fichero-server/tests/unit/core/test_engine_log.py, fichero/Tests/Unit/general/Services/StaleEngineSweepTests.swift, fichero-server/tests/unit/api/test_one_engine_per_socket.py
- Size: S

#### Step 2.3 — the dev builds: Dev Local starts its engine, no sandboxed dev build of the App Store app (#7104, #3993)
- Behaviours: `engine.dev-local-starts-its-engine`, `engine.sandboxed-dev-embedded-footgun`
- Tests: fichero/Tests/Unit/general/Services/DevLocalEngineLauncherTests.swift, fichero-server/tests/unit/scripts/test_start_dev_local_engine.py, fichero-server/tests/unit/scripts/test_check_mac_app_store_target.py
- Size: S

#### Step 2.4 — a foreign engine: Use it checks the contract on the port too, respawn stops, no outage before the first connect (#6262, #4561, #4560)
- Behaviours: `engine.port-8765-use-it-checks-the-contract`, `engine.foreign-engine-stops-respawn`, `engine.startup-never-shows-outage-before-first-connect`
- Tests: fichero/Tests/Unit/general/App/BackendDropAutoRestartTests.swift, fichero/Tests/UI/general/Library/LibraryLoadingIsNotAnOutageUITests.swift, to write: resolvePortConflict with a stub holder whose health contract differs and one whose health cannot be read
- Depends on: 2.1
- Size: S

The second and third lines are triaged backlog lines that `transport/transport-http-uds.md` already holds as
`transport.foreign-engine-stops-respawn` and `transport.starting-is-not-unreachable`, both [OK] with the tests named
above; this step's work for them is retagging these copies, not new code.

### Stage 3 — A session and a library each keep one state

#### Step 3.1 — a new window keeps its session; live updates resume (#3362, #3403)
- Behaviours: `engine.new-window-does-not-reauthenticate`, `engine.live-updates-pause-ux`, `engine.provider-keys-pushed-every-connect`
- Tests: fichero/Tests/Unit/general/App/HeartbeatLowersAlarmTests.swift, to write: a second window opens with no reconnect and no token change
- Size: S

`engine.provider-keys-pushed-every-connect` is held by `ai/ai-settings.md` section K, which pins it; this step only
links it. The live-updates banner is `harness/observable-data-layer.md`'s.

#### Step 3.2 — one load state per library, and every removal stops its security scope (#3989, #4218)
- Behaviours: `engine.library-load-not-transactional`, `engine.library-scope-stopped-on-every-removal`
- Tests: to write: a library walks unopened, granting, loading, loaded or failed, closing, closed; to write: the paired-remote drop stops the dropped library's security scope
- Size: M

#### Step 3.3 — the engine's error detail reaches the caller; health says which routes are missing (#3931, #5094)
- Behaviours: `engine.error-detail-reaches-the-caller`, `engine.health-green-does-not-mean-every-route-works`
- Tests: fichero-server/tests/unit/api/test_every_operation_declares_its_refusals_5094.py, fichero-server/tests/unit/api/test_health_proves_routes_4874.py
- Size: M

### Stage 4 — A smaller engine at rest

#### Step 4.1 — the bundle trimmed, a socket at rest, a small idle footprint (#3929, #4037, #4999)
- Behaviours: `engine.bundle-trim-litellm`, `engine.uds-default-at-rest`, `engine.idle-footprint-ceiling`
- Tests: to write: no shipped path imports litellm for an LLM call; to write: an idle engine holds none of torch, spaCy or onnxruntime
- Size: M

#### Step 4.2 — start-up hygiene left over: the app database made once, the inference cycle (#6006, #4080)
- Behaviours: `engine.app-database-made-once-at-start`, `engine.llm-no-local-inference-mlx-cycle`
- Tests: fichero-server/tests/unit/db/test_get_app_db_once_across_threads.py, fichero-server/tests/unit/seams/test_llm_local_inference_no_mlx_cycle_to_spec.py
- Size: S

## Triaged from the backlog (2026-10-04)
- `engine.llm-no-local-inference-mlx-cycle` — **[PARTIAL]** (#4080) `llm/mlx_model_store.py` never imports `llm/local_inference.py` (which uses the store, one way), so the two are no longer a cycle. Still open: `local_inference.py` reaches the store through lazy in-function imports (one way); a constructor-injected store would remove them. The hardware gate (`check_local_model_hardware`, `get_local_inference_capabilities`, `LocalModelHardwareError`) and the catalog row shape (`LocalModelCatalogEntry`, `LocalModelSource`) are owned by the local-models side, a leaf module `llm/local_model_facts.py`; `llm/` asks it, never the reverse. Pinned: `fichero-server/tests/unit/seams/test_llm_local_inference_no_mlx_cycle_to_spec.py`.
- `engine.library-scope-stopped-on-every-removal` — **[GAP]** (#4218) every path that drops a LibraryReference from openLibraries stops its security scope first; paired-remote adoption (LibraryManager+Helpers.swift:274 removeAll) still does not.
- `engine.cold-start-defers-eager-imports` — **[PARTIAL]** (#4690) the engine's cold start defers route-module imports and pre-yield work and the prewarm waits for a quiet app (landed in 90413d77e, f3ea56d51, 36d323719, b85bb009d); app-side pre-spawn and readiness-probe time is not measured.
- `engine.launch-to-authenticated-ready-profiled` — **[GAP]** (#4538) Dev Local launch reaches first authenticated ready in a measured budget, with the time before LibraryManager init (about 19s) profiled and ratcheted.
- `engine.startup-never-shows-outage-before-first-connect` — **[GAP]** (#4560) the content pane shows a connecting state, not Cannot Reach the Server, until the first connection has actually failed.
- `engine.foreign-engine-stops-respawn` — **[GAP]** (#4561) after the first identityMismatch the spawn supervisor stops respawning and surfaces the foreign-engine decision once.
- `engine.readiness-probe-proves-routes` — **[OK]** (#4874) `GET /api/health` answers `unhealthy`, naming the routes in `error` (no new response field, so the OpenAPI schema and Swift client are untouched), when any of a small fixed list of route groups (documents, search, segments, projects) is not in the route table; otherwise it is unchanged. No database or library call: it matches paths against the route table already loaded. Pinned: `fichero-server/tests/unit/api/test_health_proves_routes_4874.py`. A route that is registered but fails inside its handler is still not caught (that is `engine.health-green-does-not-mean-every-route-works`).
- `engine.app-database-made-once-at-start` — **[PARTIAL]** (#6006) the app database is opened once per engine, however many start-up threads ask for it at the same moment (the warm-up thread and the lifespan both do), so its schema setup never runs on two connections at once and the engine does not fail to start with a catalog write-write conflict. *Built:* `db/app.py` `get_app_db` creates it under a lock. *Unrun in a full gate.* *Test:* `fichero-server/tests/unit/db/test_get_app_db_once_across_threads.py` (four threads at once, one instance).
- `engine.stays-warm-between-launches-opt-in` — **[GAP]** (#5272) an engine that outlives quit so launch dials it warm is an advanced-user option, off by default, allowed only under an idle memory ceiling (models unloaded when idle); the idle footprint is measured before any design.
- `engine.idle-footprint-ceiling` — **[GAP]** (#4999) an idle embedded engine unloads torch, spaCy and onnxruntime models and holds a small footprint (2.3 GB seen idle after launch).
- `engine.launch-asks-only-for-what-the-window-shows` **[GAP]** (#5228): a cold first launch reaches ready in a measured budget, and at launch the app asks the engine only for what the first window shows, not ~350 requests (58 document views, 32 artifacts, repeated registry reads), and builds no window before the engine is asked. (Front library first and the open-time fixes landed: e7d94b986, b11be645d, be3ec8783, ab0fae457 and others; warm launch 4.9 s to ready.)
- `engine.adopting-a-live-engine-is-instant` **[PARTIAL]** (#5257): when a Dev Local engine is already running, launch adopts it with no wait between 'engine spawn requested' and 'returned' (6.1 s measured), so the app is ready shortly after its first frame. Built 2026-12-01 (engine): the readiness probe's health call never opens the library it names, and a library's first open runs in the thread pool, so health answers while it is going (`fichero-server/tests/unit/api/test_missing_library_not_created.py`: `test_health_never_opens_a_library_it_names`; `fichero-server/tests/unit/api/test_health_while_a_library_opens_5257.py`: `test_health_answers_while_a_library_is_being_opened_for_the_first_time`, which fails at 5 s with the open back on the event loop). The adopt path (`adoptDebugExternalEngine`, `waitForBackend`) has no fixed wait: it probes every 100 ms, 250 ms after the first second. Not built: the launch re-measured with a Dev Local engine already up (needs a build and a launch).
- `engine.port-8765-use-it-checks-the-contract` — **[GAP]** (#6262; sibling of `engine.live-socket-is-a-user-decision`/#6244) choosing Use it on an engine holding TCP :8765 reads the holder's `/api/health` over the pinned HTTPS transport first; a contract that differs from the app's, or that cannot be read, is surfaced (not adopted), in both the App Store branch and the `.adopt` case of `resolvePortConflict`. Test: a Swift unit test drives `resolvePortConflict` with a stub holder whose health contract differs and one whose health cannot be read, and asserts the result is the surface decision, never `.adoptExisting`. Needs the owner's approval of this spec.
- `engine.launch-layout-settles` — **[GAP]** (#5628, needs-spec) a window never re-runs AppKit's Update Constraints pass without end while SwiftUI measures a move-transitioned AppKit control: the crash on macOS 27.0.1 (`_postWindowNeedsUpdateConstraints`, "more Update Constraints passes than views") does not recur on a launch. The cause is not yet found; the first step is the owner's repro and the control named in the issue's backtrace. Test: a UI test that cold-launches and lets the window settle for 15 s without a crash; not writable until the control is identified. Needs the owner.

## For the owner

- #5272 (keep the engine warm between launches): options are never, opt-in under an idle memory ceiling, or on by default; pick opt-in, off by default (`engine.stays-warm-between-launches-opt-in`), since the idle engine already holds 2.3 GB (#4999).
- #4037 (UDS at rest): this spec and `transport/transport-http-uds.md` both touch it; pick that the transport spec owns the behaviour and this spec keeps only the `portConflict` removal as its consequence.
- #3362 and #3403 (new window re-authenticates; live updates paused): the spec reads #3362 as fixed by the app-scoped controller (inference, no test); pick writing the one regression test first and closing it only when it passes; pick #3403 stays open until the reconnect-with-backoff test exists.
- #5628 (AppKit constraints crash, macOS 27.0.1): no Fichero frame in the stack and no repro; options are wait for a repro on the collaborator's Mac or ship a guard around the move-transitioned control; pick wait for the repro, and keep `needs-your-test`.
- #5094 (undeclared 4xx refusals): options are a shrink-only baseline of undeclared refusals or declare only the operations the app calls; pick the shrink-only baseline, since the 766 sites are too many to declare at once.
- #3929 (trim litellm and botocore, 84 MB): options are drop them from the bundle or keep them; pick drop, if the owner confirms no shipped path calls `litellm` for an LLM call.
