import Foundation

#if os(macOS)
/// The Dev Local (Debug) build starts its own dev engine when none answers on the socket (#7104).
///
/// Debug never bundles the engine (#3042), so it used to require one started by hand with
/// `scripts/start_dev_local_engine.sh`. Now, when nothing answers within `answerWindow`, the app runs that
/// script from the checkout it was built from (`FicheroDevCheckout` in Info.plist, set only for Debug by
/// `Configs/DevLocal.xcconfig`), with `FICHERO_PARENT_PID` set to its own pid so the engine exits with it.
/// Release and Dev Embedded never reach this: they are not `.debugExternal`.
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

    /// What to run, or nil to start nothing: an engine answers, the socket cannot be probed ("I could not
    /// look" is not "nothing is there", #4400), or this build carries no checkout path.
    static func launch(
        liveness: UDSSocketProbe.Liveness,
        checkout: String?,
        parentPID: Int32,
        environment: [String: String]
    ) -> Launch? {
        guard liveness == .absent || liveness == .stale, let checkout, !checkout.isEmpty else { return nil }
        var environment = environment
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
        let checkout = Bundle.main.object(forInfoDictionaryKey: DevLocalEngineLauncher.checkoutInfoKey) as? String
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
