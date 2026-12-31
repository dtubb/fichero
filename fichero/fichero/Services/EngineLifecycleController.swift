#if canImport(AppKit)
import FicheroCore
import Foundation
import OSLog
import SwiftUI

/// Owns the engine's lifecycle at APP scope, not window scope (#3945).
///
/// Before this, the engine was started from a `WindowGroup`'s `.task`
/// (`FicheroApp.swift`), so "who owns the engine" was really "whichever window
/// happened to open first" — and the reuse guard (`shouldReuseExistingConnection`)
/// existed only to stop every subsequent window/tab re-running connect+auth.
/// Opening a window is not an engine event.
///
/// This controller is created and held by `FicheroAppDelegate`, started from
/// `applicationDidFinishLaunching` and stopped from `applicationWillTerminate` —
/// symmetric, app-scoped, and impossible to lose by closing a window. It owns
/// the two halves that already existed in embryo:
///   • `EmbeddedBackendService` — spawn / watch / stop (the process, macOS-only).
///   • `AppState` — readiness probe, auth warm-up, heartbeat (the connection).
/// `EngineSession` (inside `AppState`) stays the single phase writer the window's
/// `BackendRootGate` observes; windows observe, they never trigger.
///
/// This is the PROCESS axis of the app-owns-engine design (#3947). The CONNECTION
/// axis — a per-library set of connections, each to the local process or a remote
/// engine — layers on in a later slice; today the controller holds exactly one
/// local engine plus `LibraryManager`'s existing per-library hosts.
@MainActor
@Observable
final class EngineLifecycleController {
    // internal (not private) so the same-type extension in
    // EngineLifecycleController+ProviderKeys.swift can log to the same
    // category — one connect trail, not two (#4534).
    let logger = Logger(subsystem: "app.fichero.fichero", category: "EngineLifecycle")

    /// The process half — spawn/watch/stop of the embedded (or adopted external)
    /// engine. One per app.
    let backendService = EmbeddedBackendService()

    /// What `restart(reason:whileStopped:)` stops and starts. The app's engine process; a test swaps in a counting fake.
    var restartProcess: any EngineProcessControl

    /// What runs after the engine answers health: keys, grants, libraries. Nil runs `handOffToReadyEngine()`; a test
    /// swaps in a recorder, because the real one reads the keychain and the open libraries.
    @ObservationIgnored var handOff: (() async -> Void)?

    /// What `connect(restart:)` runs. Nil runs the real sequence; a test swaps in a recorder, because the real one
    /// spawns an engine (#8043).
    @ObservationIgnored var connectSequence: ((_ restart: Bool) async -> Void)?

    /// Whether a supervised drop may respawn here. Nil asks `EngineConfig`; a test says yes (the XCTest host is inert).
    @ObservationIgnored var spawnsEngineForSupervisedDrop: (() -> Bool)?

    /// The connection half — readiness probe, auth, heartbeat, and the observable
    /// `EngineSession` phase the window gate renders.
    let appState = AppState()

    /// The open-library manager (shared singleton). Its ready side-effects fire
    /// through `refreshAfterBackendBecameReady()` once the engine authenticates.
    let libraryManager = LibraryManager.shared

    /// Guards against overlapping connect sequences (e.g. a Retry fired while the
    /// launch connect is still in flight). Replaces the role the per-window
    /// `shouldReuseExistingConnection` guard played when the trigger was a
    /// window `.task` — now the trigger is a single app-scoped `start()`.
    private var isConnecting = false

    init() {
        restartProcess = backendService
        // Fetch the readiness probe through the app-wide generated client so it
        // rides the same transport (UDS / in-memory / HTTPS) and auth middleware
        // the app uses — a UDS-only engine never answered the old raw-URLSession
        // probe. Both properties are this controller's own, so wiring them here
        // keeps the process and connection halves pointed at one client.
        backendService.readinessClient = appState.ficheroClient
        // #4064: route a mid-session supervised-engine drop back here so the
        // supervisor can auto-restart the embedded backend (bounded retries +
        // backoff) before ever surfacing a manual-CLI diagnosis. The heartbeat
        // detects the drop; this controller owns the only spawn path (#2611),
        // so the hook is the seam between "I lost the backend" and "respawn it".
        // `[weak self]` so the controller's lifetime stays app-scoped, not
        // retained by AppState through the closure.
        appState.onSupervisedBackendDropped = { [weak self] in
            await self?.handleSupervisedBackendDropped()
        }
        appState.enginePID = { [weak self] in self?.backendService.backendPID }
    }

    /// Kick the engine once at app launch. Called from
    /// `applicationDidFinishLaunching`, never from a window.
    func start() async {
        await connect(restart: false)
    }

    /// Re-run the connect sequence — respawns a wedged embedded engine (#3108).
    /// Backs the connection view's Retry button, so Retry never re-implements
    /// `start()`.
    /// Only a person calls this (Retry, Restart Server): not a crash, so the crash-loop count is forgotten (#8043). The supervised
    /// auto-restart loop calls `connect(restart: true)` itself, so its attempts keep adding up.
    func retry() async {
        backendService.crashLoopGuard.cleanRestart()
        await connect(restart: true)
    }

    /// The one restart (`engine.one-restart-path`, #7244): stop the engine, run `whileStopped`, start it, end with one
    /// running engine when a start already in flight was waited for and our stop killed it (#5909), read health and
    /// point the generated clients at the host. Every screen that restarts the engine calls this and no other
    /// `backendService.stop()` / `start()` exists outside this file and the service. `reason` is logged. Throws what
    /// `start()` throws; the caller words the failure.
    func restart(reason: String, whileStopped: () -> Void = {}) async throws {
        logger.info("Engine restart asked: \(reason, privacy: .public)")
        restartProcess.stopForRestart(askedBy: reason)
        whileStopped()
        try await restartProcess.start()
        if EmbeddedBackendService.needsAnotherStart(status: restartProcess.status) { try await restartProcess.start() }
        await appState.checkBackendHealth()
        appState.reconfigureGeneratedClientsForCurrentHost()
        libraryManager.reconfigureGeneratedClientsForCurrentHost()
        await runHandOff()
    }

    /// Auto-restart the supervised embedded backend after a mid-session drop
    /// (#4064), REUSING the existing spawn supervisor (#2611) — never a new
    /// spawn mechanism. Bounded retries with backoff; only when they run out
    /// (or the crash-loop budget is spent) does the Retry/Quit modal surface
    /// over the live main GUI. The release/embedded build never shows a manual
    /// CLI: a drop here means "respawn it", not "run it by hand". Re-entrant
    /// guard so a second drop detected while a restart is already in flight is
    /// a no-op (the heartbeat can't re-fire the hook through `markStarting`).
    private var isHandlingSupervisedDrop = false
    static let supervisedAutoRestartAttempts = 5

    func handleSupervisedBackendDropped() async {
        // Only the spawning strategy can auto-restart. A debugExternal /
        // configuredRemote / iosCompanion drop has no local process to respawn
        // — those surface their existing diagnosis and the user retries by
        // hand. The heartbeat's `supervisedDropOutcome` already gates this, but
        // double-check here so a mis-routed call can't spawn in the wrong build.
        guard spawnsEngineForSupervisedDrop?() ?? EngineConfig.engineProvisioningStrategy().spawnsBundledEngine else {
            logger.info("Supervised backend drop: strategy doesn't spawn — skipping auto-restart (#4064)")
            return
        }
        guard !isHandlingSupervisedDrop else {
            logger.info("Supervised backend drop: already handling — ignoring re-entrant call (#4064)")
            return
        }
        isHandlingSupervisedDrop = true
        defer { isHandlingSupervisedDrop = false }

        let maxAttempts = Self.supervisedAutoRestartAttempts
        var attemptsUsed = 0
        for attempt in 1...maxAttempts {
            // Crash-loop guard (#18): stop restarting a hot-crashing engine.
            let budgetRemaining = backendService.shouldAutoRestartAfterCrash()
            attemptsUsed = attempt
            guard budgetRemaining else {
                logger.error(
                    "Supervised backend drop: crash-loop budget exhausted before attempt \(attempt) — surfacing Retry/Quit modal (#4064)"
                )
                // The engine is still down (we crashed) and the spawn supervisor
                // refused another restart — surface the modal; prefer-raise over
                // silent fallback (#4064).
                if !appState.isBackendRunning {
                    appState.showBackendDropModal = true
                }
                return
            }
            logger.warning("Supervised backend dropped — auto-restart attempt \(attempt)/\(maxAttempts) (#4064)")
            // `.starting` so the toolbar popover shows the booting splash
            // instead of the dead-engine diagnosis while we respawn; the
            // heartbeat's next `.ready` flips it back the moment the engine
            // answers.
            appState.engine.markStarting()
            await connect(restart: true) // reuses the single connect sequence (#3108); not `retry()`, which forgets the crash count
            if appState.isBackendRunning {
                logger.info("Supervised backend drop: auto-restart recovered on attempt \(attempt) (#4064)")
                return // recovered — no modal
            }
            // #4561: another engine holds the socket, so every further spawn dies the same way. The
            // connect sequence has already put up the conflict choice or the "Another engine is already
            // serving on this socket" diagnosis; the next attempt is the person's (Retry / Stop it / Use it).
            if Self.foreignEngineEndsAutoRestart(
                awaitsAChoice: appState.engine.awaitsAChoice, lastReadiness: backendService.lastReadiness
            ) {
                logger.error(
                    "Supervised backend drop: another engine serves this socket — not restarting again (attempt \(attempt), #4561)"
                )
                return
            }
            // Backoff before the next attempt: 10 s doubling, capped at 5 minutes (#6176).
            if attempt < maxAttempts {
                let backoffSeconds = EngineRestartPolicy.backoffSeconds(afterAttempt: attempt)
                logger.info("Supervised backend drop: backing off for \(backoffSeconds)s before retry (#4064)")
                try? await Task.sleep(for: .seconds(backoffSeconds))
            }
        }
        logger.error(
            "Supervised backend drop: auto-restart exhausted after \(attemptsUsed) attempts — surfacing Retry/Quit modal (#4064)"
        )
        appState.showBackendDropModal = true
    }

    /// Pure: after a failed restart attempt, is another one futile because an engine the app did not
    /// launch serves the socket (#4561)? True when the pre-flight raised the conflict (`awaitsAChoice`)
    /// or the spawned child's readiness wait read a foreign launch id (`.identityMismatch`).
    static func foreignEngineEndsAutoRestart(awaitsAChoice: Bool, lastReadiness: EngineReadiness?) -> Bool {
        if awaitsAChoice { return true }
        if case .identityMismatch = lastReadiness { return true }
        return false
    }

    /// Pure: should the Retry/Quit modal be shown after a supervised
    /// auto-restart attempt (#4064)? True only when the engine is STILL not
    /// ready AND either the crash-loop budget is spent OR the bounded retry
    /// count is exhausted. Pure so the modal-gating decision is unit-testable
    /// without spawning a real engine.
    static func shouldShowBackendDropModal(
        isReady: Bool,
        crashBudgetExhausted: Bool,
        attemptsUsed: Int,
        maxAttempts: Int = supervisedAutoRestartAttempts
    ) -> Bool {
        if isReady { return false }
        return crashBudgetExhausted || attemptsUsed >= maxAttempts
    }

    /// Stop the engine synchronously. The backstop for `applicationWillTerminate`
    /// — by then `applicationShouldTerminate`'s bounded async teardown has
    /// normally already reaped the child, so this is a no-op (`beginStop` returns
    /// nil once the pid is cleared). Prefer `stopAndAwaitExit()` (#4291).
    func stop(askedBy caller: String = #fileID) {
        backendService.stop(askedBy: caller)
    }

    /// Stop the engine without blocking the main thread, bounded by
    /// `TerminationDeadlineTests`-pinned `TerminationDeadlinePolicy` (#4291).
    /// This is what the quit path awaits before replying to
    /// `applicationShouldTerminate`.
    func stopAndAwaitExit(askedBy caller: String = #fileID) async {
        await backendService.stopAndAwaitExit(askedBy: caller)
    }

    /// The single connect sequence shared by launch and Retry (#3108). Moved
    /// verbatim from `FicheroApp.connectBackend` when engine ownership left the
    /// window (#3945) — the only change is that `backendService`/`appState`/
    /// `libraryManager` are now this controller's own properties. Split into
    /// per-phase helpers below (spawn / probe / finish / failure) so the
    /// sequence stays readable; each helper preserves the original ordering
    /// and side effects exactly.
    private func connect(restart: Bool) async {
        if let connectSequence {
            await connectSequence(restart)
            return
        }
        // A single app-scoped controller means the old per-window reuse guard is
        // gone (#3394/#3407 can't occur — no window triggers connect). Keep only a
        // narrow overlap guard so a Retry fired mid-connect is a no-op.
        guard !isConnecting else {
            logger.info("connect: already connecting — ignoring re-entrant call")
            return
        }
        isConnecting = true
        defer { isConnecting = false }
        LaunchProfile.milestone("connect() entry — main actor reached")

        // Consume the single provisioning decision (#3109) instead of re-deriving
        // the mode here. `connectsToRemoteHost` is the old
        // `requiresExternalBackendConnection` branch.
        let strategy = EngineConfig.engineProvisioningStrategy()
        let usesExternal = strategy.connectsToRemoteHost
        logger.info("Launch provisioning strategy: \(String(describing: strategy), privacy: .public) (#3109)")
        // Back to `.starting` so the connection view shows the booting splash (and
        // clears any prior failure diagnosis) while we probe.
        appState.engine.markStarting()
        backendService.status = .starting
        backendService.errorMessage = nil

        let backendStart = Date()
        do {
            if !usesExternal {
                try await spawnEmbeddedEngine(restart: restart, backendStart: backendStart)
            }

            guard await probeBackendReadiness() else {
                // Keep re-probing in the background so we recover to the workspace
                // the moment the engine answers — never park forever on a healthy
                // engine (#3162). The heartbeat's own guard makes this idempotent.
                appState.startBackendHeartbeat()
                return
            }

            await finishSuccessfulConnect(backendStart: backendStart)
        } catch BackendError.portConflict(let pid) {
            handlePortConflict(pid: pid)
        } catch BackendError.portHeldByOtherContract(let pid, let version, let owner) {
            logger.info("Port 8765 held by an engine on another contract — portConflict phase")
            appState.engine.markPortOtherContract(pid: pid, version: version, owner: owner)
            backendService.status = .failed
            appState.startBackendHeartbeat()
        } catch BackendError.socketInUse(_, let pid, let version, let owner, let contractDiffers) {
            logger.info("Another engine answers on the container socket — portConflict phase (socket)")
            appState.engine.markSocketConflict(pid: pid, version: version, owner: owner, contractDiffers: contractDiffers)
            backendService.status = .failed
            appState.startBackendHeartbeat()
        } catch {
            handleConnectFailure(error)
        }
    }

    /// Respawn (on retry) and start the embedded engine process. The port
    /// pre-flight / orphan sweep lives in `start()`.
    private func spawnEmbeddedEngine(restart: Bool, backendStart: Date) async throws {
        // Respawn a stuck engine on an explicit retry; a fresh launch just
        // starts. Awaited, not blocking: the respawn still needs the port
        // released first, but Retry must not beachball the window (#4291).
        if restart {
            await backendService.stopAndAwaitExit(policy: .restart)
        }
        LaunchProfile.milestone("engine spawn requested")
        try await backendService.start()
        let backendMs = Date().timeIntervalSince(backendStart) * 1000
        LaunchProfile.milestone("engine spawn returned")
        logger.info("⏱ backendService.start: \(backendMs, format: .fixed(precision: 1))ms")
    }

    /// Health probe after the engine is up — re-probing with backoff before
    /// parking, so a transient miss while the engine finishes startup (it's
    /// often serving 200s a beat later) doesn't wall a healthy engine (#3162).
    /// #3975: hand over the readiness the spawn ALREADY proved (health + nonce
    /// + authenticated /api/registry 200). When it's `.ready`, the connection
    /// layer skips the redundant re-probe + second health GET and goes straight
    /// to warm-up — removing ~3-4 serial round-trips between serving and ready.
    /// A nil/non-ready value (remote host, or a retry before start) falls
    /// through to the full probe, so the #3162 backoff is untouched there.
    /// Returns whether the backend is reachable; on failure it records the
    /// failed status/error itself so callers only need to react to `false`.
    private func probeBackendReadiness() async -> Bool {
        await appState.checkBackendHealthUntilReady(provenReadiness: backendService.lastReadiness)
        guard appState.isBackendRunning else {
            backendService.status = .failed
            backendService.errorMessage = appState.backendError
            logger.error(
                "Backend not reachable at \(EngineConfig.host.absoluteString, privacy: .public)"
            )
            return false
        }
        return true
    }

    /// The shared post-ready side effects: mark running, start the heartbeat,
    /// renew the device token, and restore libraries.
    private func finishSuccessfulConnect(backendStart: Date) async {
        let readyMs = Date().timeIntervalSince(backendStart) * 1000
        LaunchProfile.milestone("first authenticated ready")
        logger.info("⏱ engine authenticated and ready: \(readyMs, format: .fixed(precision: 1))ms")

        backendService.status = .running
        backendService.errorMessage = nil
        // The heartbeat is the single ongoing poller once ready (#3108); its own
        // guard makes repeated calls idempotent.
        appState.startBackendHeartbeat()
        // Proactively renew the device token if near expiry (#3096), before it
        // can lapse into a 401. A Mac can pair as a remote client too, so this
        // belongs on the macOS connect path as well as iOS — no-op for the
        // embedded/local host (loopback has no stored expiry); a failed renew
        // keeps the old token (the expired → re-pair path is the safety net).
        await DeviceTokenRenewal.renewIfNeeded(host: EngineConfig.host)
        LaunchProfile.milestone("device token checked")
        await runHandOff()
    }

    private func runHandOff() async {
        if let handOff { await handOff() } else { await handOffToReadyEngine() }
    }

    /// The post-health handoff every connect and every restart runs (`engine.one-restart-path`): a respawned engine
    /// holds no provider keys, no folder grants and no loaded libraries, so each is supplied again.
    private func handOffToReadyEngine() async {
        // #4534: push the app-owned provider keys to the engine, EVERY connect.
        //
        // This sits here rather than at a user action on purpose. The engine
        // holds supplied keys in memory for its process lifetime only, so a
        // respawn — including the #4064 supervised auto-restart, which reaches
        // this same choke point via `connect(restart:)` — starts with none. A
        // respawned engine silently holding no keys would be a brand-new
        // silent failure of exactly the kind this program removed today.
        //
        // Every connect path funnels through here (start, retry, auto-restart),
        // which is why it is the hook: reusing the existing supervisor rather
        // than adding a second mechanism that would have to be remembered.
        // #4690: provider keys are independent of grants/restore — they gate
        // nothing the library restore below needs — so they run concurrently
        // with the grants-then-restore chain instead of serially before it.
        // Grants must still precede restore (a sandboxed library open needs
        // its bookmark re-sent first), so that ordering is unchanged.
        async let keysSupplied: Void = supplyProviderKeysToEngine()
        async let mcpSecretsSupplied: Void = supplyMCPSecretsToEngine()
        #if os(macOS)
        // Re-send every persisted security-scoped bookmark NOW that the
        // engine is authenticated (2026-08-08): the launch-time grant
        // attempts fire before auth completes and the engine refuses them
        // all — without this sweep, every library outside the container
        // stayed unreachable for the whole session. Before the library
        // restoration below, so restored libraries open first try. Same
        // every-connect rationale as the provider keys above: a respawned
        // engine starts with zero grants.
        //
        // Except for an engine WE spawned (#5228): it was handed the library grants in its
        // environment and holds them before it serves (inherited sandbox scope, logged per library
        // at its start), so the re-send runs beside the library loads instead of in front of them.
        // Any other engine -- adopted, external -- gets them first, as before.
        let grantsAlreadyHeld = backendService.spawnedWithLibraryGrants
            && backendService.lastPortResolution == .spawnOurs
        let grantsResent = Task {
            await FolderAccessManager.shared.resendAllGrantsToEngine()
            LaunchProfile.milestone("folder grants resent")
        }
        if grantsAlreadyHeld {
            libraryManager.engineHoldsLibraryGrants()
        } else {
            await grantsResent.value
        }
        #endif
        // The one shared post-ready side-effect block (#3113); adopt is a no-op
        // on an embedded/local host, so no `usesExternal` branch here.
        let restorationStart = Date()
        await libraryManager.refreshAfterBackendBecameReady()
        let restorationMs = Date().timeIntervalSince(restorationStart) * 1000
        logger.info("⏱ post-ready library restoration: \(restorationMs, format: .fixed(precision: 1))ms")
        #if os(macOS)
        await grantsResent.value
        #endif
        await keysSupplied
        await mcpSecretsSupplied
    }

    /// A process we didn't spawn holds :8765 → surface the in-window decision
    /// (#3111): Stop it / Use it / Quit. Never a pre-window NSAlert, never
    /// self-terminate (#3042).
    private func handlePortConflict(pid: Int?) {
        logger.info("Port 8765 held by PID \(pid.map(String.init) ?? "unknown") — portConflict phase")
        appState.engine.markPortConflict(pid: pid)
        backendService.status = .failed
        // #4296: keep probing so the alarm LOWERS by itself once the port is
        // usable again — a failure phase must never require a manual Retry
        // while the backend is demonstrably answering.
        appState.startBackendHeartbeat()
    }

    /// An adopted squatter that answers health but rejects our token is
    /// authRejected, not a generic failure — the authenticated probe is the
    /// gate (#2864/#3111).
    private func handleConnectFailure(_ error: Error) {
        if backendService.lastReadiness == .authRejected {
            appState.engine.markAuthRejected(
                "Fichero Server already on port 8765 rejected this app's credentials."
            )
            backendService.status = .failed
            // #4296: a later passing probe (token fixed / correct engine came
            // up) must clear this by itself — start the recovery poller.
            appState.startBackendHeartbeat()
        } else {
            logger.error("Failed to start backend: \(error.localizedDescription)")
            showBackendError(error)
        }
    }

    /// Surface a start failure through the window gate — never terminate the app
    /// (#3042). `BackendRootGate` renders `BackendConnectionView` (diagnosis +
    /// Retry) for any non-usable backend state.
    private func showBackendError(_ error: Error) {
        logger.error("Backend failed to start: \(error.localizedDescription, privacy: .public)")
        // The single phase owner drives the gate (#3107); service status is kept in
        // sync as secondary lifecycle bookkeeping.
        appState.engine.markFailed(error.localizedDescription)
        backendService.status = .failed
        backendService.errorMessage = error.localizedDescription
        // #4296: the stuck-alarm bug. A transient start failure parked the
        // session in `.failed` with NO poller running — the engine could come
        // up moments later (auto-restart, adopted external engine), the app
        // would happily serve data, and the status island wore the connection
        // error until a manual Retry. The heartbeat's ready-probe is the one
        // path that LOWERS the alarm (`markReady` on a passing probe), so
        // every failure phase must leave it running. Idempotent by its guard.
        appState.startBackendHeartbeat()
    }
}

extension EngineLifecycleController {

    /// Hand the engine the MCP env and header values the Keychain holds (#8071), at every connect: the
    /// engine keeps them in memory only. Values an older engine row still held are taken into the
    /// Keychain first, so they move out of the database once the app supplies them.
    ///
    /// Not for a remote engine, for the reason `supplyProviderKeysToEngine` gives. A failure for one
    /// server never blocks the others or the connect.
    func supplyMCPSecretsToEngine() async {
        guard !EngineConfig.engineProvisioningStrategy().connectsToRemoteHost else { return }
        let service = appState.mcpService
        do {
            let migrated = try await service.takeMigratedSecrets()
            let adopted = await Task.detached(priority: .userInitiated) { MCPSecretStore.adopt(migrated: migrated) }.value
            logger.info("Took \(adopted.count) MCP server's values from the engine into the Keychain (#8071)")
        } catch {
            logger.error("Could not take migrated MCP values: \(error.localizedDescription, privacy: .public)")
        }
        do {
            for server in try await service.listServers() { try await supply(server.id, service) }
        } catch {
            logger.error("Could not list MCP servers to supply values: \(error.localizedDescription, privacy: .public)")
        }
    }

    private func supply(_ id: String, _ service: MCPService) async throws {
        let held = await Task.detached(priority: .userInitiated) { MCPSecretStore.values(for: id) }.value
        guard let held else { return }
        try await service.supplySecrets(id, values: held)
    }
}
#endif
