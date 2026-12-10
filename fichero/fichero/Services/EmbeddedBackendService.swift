import FicheroAPIClient
import Foundation
import Observation
import OSLog
import Security

private let logger = Logger(subsystem: "app.fichero.fichero", category: "EmbeddedBackend")

/// True when this process is hosting an XCTest bundle. Detected via the XCTest
/// runtime class, which is loaded into the host the moment the test bundle is
/// injected (before `main`), so it's reliable regardless of how the host was
/// launched — unlike the `XCTest*` env vars, which don't always propagate.
///
/// Used to neutralize app-boot side effects during tests: the host must not
/// launch a backend (it would race / fatally terminate via showBackendError)
/// or open the user's real libraries. The integration harness (EngineHarness)
/// owns engine lifecycle and seeds its own disposable library.
func isRunningXCTests() -> Bool {
    if NSClassFromString("XCTestCase") != nil { return true }
    let env = ProcessInfo.processInfo.environment
    return env["XCTestConfigurationFilePath"] != nil || env["XCTestBundlePath"] != nil
}

// `isUITesting()` / `uiTestSupportDirectory()` live in UITestSupport.swift (#1230).

/// Manages the embedded Python backend lifecycle.
///
/// The class body here holds only stored state, nested types, and `deinit`;
/// the methods live in same-directory `EmbeddedBackendService+<Concern>.swift`
/// extension files (Lifecycle, Spawn, TLS, Readiness, Tokens, Ports).
@MainActor
@Observable
final class EmbeddedBackendService {
    var status: BackendStatus = .stopped
    var errorMessage: String?
    /// One line saying the launch ended leftover engines from an earlier run (`engine.stale-engines-ended-at-launch`),
    /// shown in the connection status; nil when none were ended.
    var staleEngineNotice: String?
    /// One line saying the Dev Local build is starting its dev engine (#7104); nil otherwise.
    var devEngineNotice: String?
    #if os(macOS)
    /// The `start_dev_local_engine.sh` run the Dev Local build started (#7104), held so it is not released mid-run.
    @ObservationIgnored var devEngineScript: Process?
    #endif

    // Plumbing, not observed UI state — exclude from @Observable tracking, and
    // `nonisolated(unsafe)` so the nonisolated Swift-6 `deinit` can read it
    // (only mutated on the main actor; set only on the embedded-spawn path).
    // Promoted from `private` to internal: read/written by stop()/deinit/launch
    // across the Lifecycle and Spawn extension files.
    @ObservationIgnored nonisolated(unsafe) var backendPID: pid_t?
    // Ownership inputs captured at start; `isExternalBackend` is derived by
    // `EmbeddedBackendService.engineOwnership(...)` in Ports.swift (#4057), not
    // hand-set at each lifecycle branch.
    @ObservationIgnored var lastTransportMode: TransportMode?
    @ObservationIgnored var lastPortResolution: PortResolution?
    var currentEngineOwnership: EngineOwnership {
        guard let lastProvisioningStrategy, let lastTransportMode else { return .ownedEmbedded }
        return Self.engineOwnership(
            strategy: lastProvisioningStrategy,
            transportMode: lastTransportMode,
            portResolution: lastPortResolution
        )
    }
    var isExternalBackend: Bool { currentEngineOwnership.isExternalBackend }
    var isUsingExternalBackend: Bool { isExternalBackend }
    /// The FICHERO_LAUNCH_NONCE we passed to the engine we spawned (#2862).
    /// Readiness verifies /api/health echoes this exact value, proving the
    /// responder is the child we launched — not a stale process on the port.
    /// nil when we adopted an external engine (we didn't spawn it, so there's
    /// no nonce to match).
    /// Setter widened from `private(set)` to internal: set by the Lifecycle / Spawn extensions.
    var expectedLaunchNonce: String?
    #if os(macOS)
    /// The launch secret and stdin pipe of the engine we last built (#5797). Nil for an adopted external engine.
    /// macOS only: iOS never spawns an engine, and `LaunchSecretHandover` lives in the macOS-only Spawn extension.
    var launchSecretHandover: LaunchSecretHandover?
    #endif
    // Promoted from `private` to internal: read by probeReadiness in the Readiness extension.
    var backendURL: URL {
        // Own-engine traffic stays on loopback, never the advertised public URL (#2604).
        EngineConfig.host
    }

    enum BackendStatus {
        case stopped
        case starting
        case running
        case failed
    }

    /// Outcome of an authenticated readiness probe (#2862) — now the shared
    /// `EngineReadiness` (#3106), verified by the one `EngineReadinessProbe`.
    typealias ReadinessResult = EngineReadiness

    /// The most recent readiness outcome, for #2864's diagnosis UI.
    /// Setter widened from `private(set)` to internal: set by the Readiness extension.
    var lastReadiness: ReadinessResult?

    /// The generated client the readiness probe fetches through, so the probe
    /// rides the app's active transport (UDS / in-memory / HTTPS) and its auth
    /// middleware — a UDS-only engine never answered the old raw-URLSession probe.
    /// Injected by `EngineLifecycleController` from `AppState.ficheroClient`; the
    /// iOS / Settings construction paths that don't set it fall back to a fresh
    /// loopback HTTPS client in `probeReadiness()`.
    @ObservationIgnored var readinessClient: FicheroClient?

    /// Set true when WE initiate a stop (stop()), so the process
    /// terminationHandler doesn't misread an intentional shutdown as a crash
    /// and flip status to .failed (#2863).
    /// Promoted from `private` to internal: set by stop()/launch in the Lifecycle / Spawn extensions.
    var intentionalStop = false

    /// True while a start()/respawn is in flight. Guards against a second
    /// `retry()` spawning a duplicate engine or racing the first probe (#3108):
    /// a retry while starting is a no-op. Because `start()` is @MainActor, the
    /// guard+set at the top run without interleaving up to the first `await`,
    /// so concurrent retries deterministically see this true and bounce.
    /// Setter widened from `private(set)` to internal: set by start() in the Lifecycle extension.
    var isStarting = false

    /// How many `start()` calls passed the re-entrancy guard — the spawn-attempt
    /// counter the concurrency-stress test asserts stays at 1 under N rapid
    /// retries (#3108).
    /// Setter widened from `private(set)` to internal: set by start() in the Lifecycle extension.
    var startAttemptsPassedGuard = 0

    /// The spawned engine's `Process`, held for its lifetime (#5269). Its `terminationHandler` is
    /// what tells a starting launch the engine died; a `Process` only local to the spawn could be
    /// released with that handler, and a launch whose engine exited at once then polled a dead
    /// socket for minutes instead of showing why.
    #if os(macOS)
    var backendProcess: Process?
    #endif

    /// The engine we spawned was handed the library grants in its environment (#5228): it holds
    /// them before it serves, so re-sending them need not delay the first library load.
    var spawnedWithLibraryGrants = false

    /// Timestamps of recent unexpected engine exits — used to auto-restart a
    /// crashed embedded engine while bailing out of a hot crash loop (#18). A
    /// transient crash self-heals without a manual Retry; one that keeps dying
    /// stops and surfaces `.failed` instead of restarting forever.
    @ObservationIgnored private var recentEngineCrashes: [Date] = []
    /// Auto-restart at most this many crashes within `crashLoopWindow` seconds.
    static let crashLoopMaxRestarts = 5
    static let crashLoopWindow: TimeInterval = 60

    /// Record a crash and report whether an auto-restart is still within budget.
    /// Prunes crashes older than the window, then admits the new one.
    @MainActor
    func shouldAutoRestartAfterCrash(now: Date = Date()) -> Bool {
        recentEngineCrashes = recentEngineCrashes.filter {
            now.timeIntervalSince($0) < Self.crashLoopWindow
        }
        recentEngineCrashes.append(now)
        return recentEngineCrashes.count <= Self.crashLoopMaxRestarts
    }

    /// The user's in-window decision for a foreign :8765 holder (#3111): Stop it
    /// (SIGTERM + respawn) or Use it (adopt, still gated on the authenticated
    /// probe). Quit is a pure UI action (user-chosen terminate), so it isn't
    /// modelled here. Set by the connection view's buttons before a retry;
    /// `resolvePortConflict` consumes it exactly once. nil → surface the
    /// portConflict phase instead of a pre-window NSAlert.
    enum PortConflictResolution { case stopIt, useIt }
    var pendingPortConflictResolution: PortConflictResolution?

    /// The provisioning strategy the most recent `start()` acted on (#3109),
    /// so the mode is inspectable rather than re-derived. nil before first start.
    /// Setter widened from `private(set)` to internal: set by start() in the Lifecycle extension.
    var lastProvisioningStrategy: EngineConfig.EngineProvisioningStrategy?

    deinit {
        // Clean up backend on service deallocation (shouldn't happen in normal app lifecycle).
        // `backendPID` is set only on the embedded-spawn path and stays nil for every
        // external-backend branch, so a non-nil pid already implies an embedded backend —
        // the former `!isExternalBackend` guard was redundant. Dropping that read keeps
        // `isExternalBackend` fully @Observable-tracked for the Settings views while letting
        // this nonisolated deinit compile (it no longer touches a main-actor-isolated prop).
        if let pid = backendPID {
            logger.warning("EmbeddedBackendService deinit - terminating backend (PID: \(pid))")
            logger.warning("This shouldn't happen in normal app lifecycle - backend should be stopped via stop()")
            kill(pid, SIGTERM)
        }
    }
}

// MARK: - Errors

enum BackendError: LocalizedError {
    case notRunning
    case backendAppNotFound
    case launchFailed(Error)
    case timeout
    /// The engine we SPAWNED never served: it exited, or stayed alive without
    /// ever binding until the insanity cap (#3930). `diagnosis` carries the
    /// engine.log tail, so a launch failure explains itself instead of reporting
    /// a bare timeout the user can do nothing with.
    case engineDidNotStart(diagnosis: String)
    /// A process we didn't spawn holds port 8765 (#3111). Carries the holder's
    /// PID (when known) so the in-window portConflict phase can name it. Handled
    /// by the launch orchestrator (→ `markPortConflict`), never shown as a raw
    /// error string.
    case portConflict(pid: Int?)
    /// Another Fichero engine already ANSWERS on the container socket (`EngineSocketConflict`): the app
    /// never spawns a second over it. Handled like `portConflict` (→ `markSocketConflict`), naming the
    /// other engine's version and pid when it says them.
    case socketInUse(path: String, pid: Int?, version: String?, owner: String?, contractDiffers: Bool = false)
    /// The holder of port 8765 speaks another API contract, or its health cannot be read (#6262): Use it is
    /// refused and the in-window conflict stays up (→ `markPortOtherContract`).
    case portHeldByOtherContract(pid: Int?, version: String?, owner: String?)
    /// The engine IS reachable and answering, but rejected our credentials
    /// (health 401/403). Distinct from `.backendAppNotFound` — the engine is NOT
    /// missing; the app's token doesn't match the engine's (an auth/.api-key
    /// mismatch). Surfacing this instead of "isn't running" stops the false
    /// "start the engine" chase when the engine is right there.
    case authenticationRequired

    var errorDescription: String? {
        switch self {
        case .notRunning:
            return "Backend is not running"
        case .portConflict(let pid):
            let who = pid.map(String.init) ?? "unknown"
            return "Port 8765 is held by another process (PID \(who))."
        case .portHeldByOtherContract(let pid, let version, let owner):
            return EngineSession.Conflict.port8765OtherContract(pid: pid, version: version, owner: owner).sentence
        case .socketInUse(_, let pid, let version, let owner, let contractDiffers):
            return EngineSession.Conflict.socket(
                pid: pid, version: version, owner: owner, contractDiffers: contractDiffers).sentence
        case .backendAppNotFound:
            // Debug builds don't embed the engine (the embed phase is Release-only),
            // so the usual cause in a Debug ⌘R is simply no engine running on :8765.
            #if DEBUG
            return "The Fichero Server isn't running. In a Debug build the Fichero Server is "
                + "not bundled — start it first with fichero-server/scripts/start_fichero_server.sh "
                + "(or briefcase dev), then Retry."
            #else
            return "Backend app not found in bundle. Build Fichero Server with: "
                + "briefcase build macOS --app server (in fichero-server/), then rebuild Fichero in Xcode."
            #endif
        case .launchFailed(let error):
            return "Failed to launch backend app: \(error.localizedDescription)"
        case .timeout:
            return "Backend failed to start within timeout"
        case .engineDidNotStart(let diagnosis):
            return diagnosis
        case .authenticationRequired:
            return "Fichero Server is running but rejected the app's credentials (401). "
                + "The app's token doesn't match Fichero Server's — an auth/.api-key "
                + "mismatch, not a missing engine. Restart Fichero Server, or clear the "
                + "app's stale .api-key so it re-reads the current one."
        }
    }
}
