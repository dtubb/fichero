import Foundation
import OSLog

#if os(macOS)
private let devLocalLogger = Logger(subsystem: "app.fichero.fichero", category: "DevLocalEngine")

/// The Dev Local (Debug) build starts its own dev engine when none answers on the socket (#7104).
///
/// Debug never bundles the engine (#3042), so it used to require one started by hand with
/// `scripts/start_dev_local_engine.sh`. Now, when nothing answers within `answerWindow`, the app runs that
/// script from the checkout it was built from (`FicheroDevCheckout` in Info.plist, set only for Debug by
/// `Configs/DevLocal.xcconfig`), with `FICHERO_PARENT_PID` set to its own pid so the engine exits with it.
/// Release and Dev Embedded never reach this: they are not `.debugExternal`.
///
/// Only a named allowlist of the app's environment goes to the script (`allowedEnvironment`: PATH, HOME, TMPDIR,
/// USER, FICHERO_PYTHON_BIN, FICHERO_LIBRARY_ALLOWED_ROOTS, plus FICHERO_PARENT_PID), so a
/// `FICHERO_LIBRARY_ALLOWED_ROOTS` set by the scheme or an xcconfig reaches it and Xcode's DYLD_* values do not;
/// the script adds those roots to its defaults and to `rootsFile` (#7104).
enum DevLocalEngineLauncher {
    struct Launch: Equatable {
        let executable: String
        let arguments: [String]
        let environment: [String: String]
    }

    /// The Info.plist key carrying the checkout path; empty in every configuration but Debug.
    static let checkoutInfoKey = "FicheroDevCheckout"
    /// Where `start_dev_local_engine.sh` writes the engine's output.
    static let logPath = "~/code/fichero-worktrees/.devlogs/dev_engine.log"
    /// How long an engine already running gets to answer before one is started.
    static let answerWindow: Duration = .seconds(1)
    /// The script waits up to 60 s for health itself; a cold Python start can take most of that.
    static let readinessTimeout: TimeInterval = 90

    /// The folders allowed from the app's No Access view, one per line; `start_dev_local_engine.sh` reads it on every
    /// start, so the app, dev_engine.sh and a hand start all serve the same roots.
    static let rootsFile = URL(fileURLWithPath: NSHomeDirectory()).appending(path: "Fichero Dev Test/allowed_library_roots")

    /// The checkout this Dev Local build was built from; nil in every other configuration.
    static var checkout: String? {
        guard let path = Bundle.main.object(forInfoDictionaryKey: checkoutInfoKey) as? String, !path.isEmpty else { return nil }
        return path
    }

    /// Add `folder` to the allowed roots, once.
    static func allow(folder: URL, rootsFile: URL = rootsFile) throws {
        let existing = (try? String(contentsOf: rootsFile, encoding: .utf8)) ?? ""
        let lines = existing.split(separator: "\n").map(String.init)
        guard !lines.contains(folder.path) else { return }
        try FileManager.default.createDirectory(at: rootsFile.deletingLastPathComponent(), withIntermediateDirectories: true)
        try (lines + [folder.path]).map { $0 + "\n" }.joined().write(to: rootsFile, atomically: true, encoding: .utf8)
    }

    /// Restart the dev engine so it reads the roots again; true when the script ended with the engine answering.
    static func restart() async -> Bool {
        guard let launch = launch(
            liveness: .absent,
            checkout: checkout,
            parentPID: ProcessInfo.processInfo.processIdentifier,
            environment: ProcessInfo.processInfo.environment
        ) else { return false }
        let script = Process()
        script.executableURL = URL(fileURLWithPath: launch.executable)
        script.arguments = launch.arguments
        script.environment = launch.environment
        script.standardOutput = FileHandle.nullDevice
        script.standardError = FileHandle.nullDevice
        return await withCheckedContinuation { done in
            script.terminationHandler = { done.resume(returning: $0.terminationStatus == 0) }
            do { try script.run() } catch { script.terminationHandler = nil; done.resume(returning: false) }
        }
    }

    /// Allow "<folder>" in the No Access view: add the project's folder to the roots, restart the dev engine, load
    /// again. Nil outside a Dev Local build, or with no project path.
    static func allowAction(for libraryURL: URL?, retry: @escaping @MainActor () -> Void) -> (@MainActor () async -> Void)? {
        guard let libraryURL, checkout != nil else { return nil }
        return {
            do {
                try allow(folder: libraryURL.deletingLastPathComponent())
                if await restart() { retry() }
            } catch {
                devLocalLogger.error("Allow failed for \(libraryURL.path, privacy: .public): \(error.localizedDescription)")
            }
        }
    }

    /// The only variables the script and the engine inherit from the app.
    static let allowedEnvironment: Set<String> = [
        "PATH", "HOME", "TMPDIR", "USER", "FICHERO_PYTHON_BIN", "FICHERO_LIBRARY_ALLOWED_ROOTS"
    ]

    /// What to run, or nil to start nothing: an engine answers, the socket cannot be probed ("I could not
    /// look" is not "nothing is there", #4400), or this build carries no checkout path.
    static func launch(
        liveness: UDSSocketProbe.Liveness,
        checkout: String?,
        parentPID: Int32,
        environment: [String: String]
    ) -> Launch? {
        guard liveness == .absent || liveness == .stale, let checkout, !checkout.isEmpty else { return nil }
        // A named allowlist: the app's whole environment carries Xcode's DYLD_* and __XPC_* values.
        var environment = environment.filter { allowedEnvironment.contains($0.key) }
        environment["FICHERO_PARENT_PID"] = String(parentPID)
        let script = URL(fileURLWithPath: checkout).appending(path: "scripts/start_dev_local_engine.sh").path
        return Launch(executable: "/bin/zsh", arguments: [script], environment: environment)
    }

    /// The socket's answer, given an engine that is starting up to `answerWindow` to bind it.
    static func liveness(atPath path: String) async -> UDSSocketProbe.Liveness {
        let clock = ContinuousClock()
        let deadline = clock.now.advanced(by: answerWindow)
        var liveness = UDSSocketProbe.liveness(atPath: path)
        while liveness != .listening, clock.now < deadline {
            try? await Task.sleep(for: .milliseconds(200))
            liveness = UDSSocketProbe.liveness(atPath: path)
        }
        return liveness
    }
}

extension EmbeddedBackendService {
    /// Dev Local: start the dev engine when none answers, then wait for it to pass the readiness probe (#7104).
    /// Throws `engineDidNotStart` naming the engine log when it never does.
    func startDevLocalEngineIfNoneAnswers() async throws {
        guard case let .uds(path) = EngineConfig.transportMode else { return }
        let checkout = DevLocalEngineLauncher.checkout
        guard let launch = DevLocalEngineLauncher.launch(
            liveness: await DevLocalEngineLauncher.liveness(atPath: path),
            checkout: checkout,
            parentPID: ProcessInfo.processInfo.processIdentifier,
            environment: ProcessInfo.processInfo.environment
        ) else { return }

        status = .starting
        devEngineNotice = "Starting the dev engine from \(checkout ?? "")…"
        defer { devEngineNotice = nil }
        let script = Process()
        script.executableURL = URL(fileURLWithPath: launch.executable)
        script.arguments = launch.arguments
        script.environment = launch.environment
        script.standardOutput = FileHandle.nullDevice
        script.standardError = FileHandle.nullDevice
        let failure = BackendError.engineDidNotStart(
            diagnosis: "The dev engine did not start. Its log: \(DevLocalEngineLauncher.logPath)"
        )
        do {
            try script.run()
            devEngineScript = script
            try await waitForBackend(timeout: DevLocalEngineLauncher.readinessTimeout)
        } catch is CancellationError {
            throw CancellationError()
        } catch {
            status = .failed
            errorMessage = failure.errorDescription
            throw failure
        }
    }
}
#endif

#if !os(macOS)
/// iOS never runs a local dev engine, so it has nothing to allow.
enum DevLocalEngineLauncher {
    static func allowAction(for libraryURL: URL?, retry: @escaping @MainActor () -> Void) -> (@MainActor () async -> Void)? { nil }
}
#endif
