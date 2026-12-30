import FicheroAPIClient
import Foundation
import Observation
import OSLog
import Security

private let logger = Logger(subsystem: "app.fichero.fichero", category: "EmbeddedBackend")

#if os(macOS)
/// Carries a configured, not-yet-started engine `Process` into the one off-main task that starts it
/// (#5228). `Process` is not Sendable; this one is handed over before `run()` and not touched on the
/// main actor again until the task has returned.
private struct UnstartedEngineProcess: @unchecked Sendable {
    let process: Process
}

/// The launch secret for one spawned engine and the pipe it travels on (#5797). The secret is never in the
/// environment or argv: the child gets a flag saying "read one line of stdin", and `deliver()` writes it once.
struct LaunchSecretHandover: @unchecked Sendable {
    let secret: String
    let pipe: Pipe

    /// Gives `process` a stdin pipe and the flag that tells the engine to read the secret from it.
    static func attach(to process: Process, secret: String) -> LaunchSecretHandover {
        let pipe = Pipe()
        process.standardInput = pipe
        process.environment?["FICHERO_LAUNCH_SECRET_STDIN"] = "1"
        return LaunchSecretHandover(secret: secret, pipe: pipe)
    }

    /// After `run()`: write the secret and a newline, then close both ends so the engine sees EOF.
    func deliver() {
        try? pipe.fileHandleForWriting.write(contentsOf: Data((secret + "\n").utf8))
        try? pipe.fileHandleForWriting.close()
        try? pipe.fileHandleForReading.close()
    }
}

/// The launch secret of the engine this app last spawned, for the one first-run call that needs it (#5797).
/// In memory only; an adopted external engine leaves it nil.
@MainActor
enum EngineLaunchSecretStore {
    static var current: String?
}

extension EmbeddedBackendService {
    /// The two places the nested engine can live, in the order we look (#3749).
    ///
    /// The channels genuinely diverge here and both must keep working from one
    /// binary's worth of source:
    ///   • Contents/Helpers  — the App Store build. TN2206 lists the designated
    ///     code locations (MacOS, Frameworks, Helpers, PlugIns, XPCServices,
    ///     Library); Resources is NOT one of them, and MAS ingestion validation
    ///     is stricter than notarization — an executable .app under Resources is
    ///     an invalid bundle structure. The sandbox spike (#3746) ran the engine
    ///     from Contents/Helpers, so this is demonstrated, not inferred.
    ///   • Contents/Resources — the Developer ID / DMG build, unchanged. It gets
    ///     away with Resources under notarization and is not worth the churn.
    ///
    /// Probing both (rather than an #if) keeps this one code path honest: the
    /// engine is wherever the build actually put it, and a mismatch surfaces as
    /// the existing backendAppNotFound error rather than a silent wrong guess.
    static let engineBundleSubpaths = [
        "Contents/Helpers/Fichero Server.app",
        "Contents/Resources/Fichero Server.app"
    ]

    // MARK: - Private Helpers

    // Promoted from `private` to internal: called by spawnAndAdoptEmbeddedEngine
    // in the Lifecycle extension file.
    func launchEmbeddedBackend() async throws {
        let executablePath = try resolveEngineExecutablePath()

        // Port pre-flight (orphan sweep by the DMG build; a loopback probe under
        // the sandbox) already ran in resolvePortConflict() before we got here —
        // including in DEBUG (#2863). By this point the port is ours to bind.

        let (accessMaterial, publicBaseURL) = try await prepareAccessMaterial(executablePath: executablePath)
        let process = try makeEngineProcess(
            executablePath: executablePath, accessMaterial: accessMaterial, publicBaseURL: publicBaseURL
        )

        // Launch the process
        process.environment?["FICHERO_SPAWNED_AT"] = String(Date().timeIntervalSince1970)
        try process.run()
        launchSecretHandover?.deliver()
        // The gap between "engine spawn requested" and this marker is everything
        // the app does BEFORE the engine gets to start: the port pre-flight and
        // the TLS material prep (#3936/#3928). That cost was invisible.
        LaunchProfile.milestone("engine process launched", detail: "pid \(process.processIdentifier)")
        recordLaunchedEngine(process)
    }

    /// Start the engine BEFORE the first window is built, when nothing stands in the way (#5228).
    ///
    /// Every step of the ordinary path (`resolvePortConflict` then `launchEmbeddedBackend`) awaits
    /// off-main work and resumes on the main actor, and the main actor is building the first window
    /// for ~2 s at launch: a 12 ms orphan sweep resumed after the window, and the engine, whose own
    /// cold start is ~4 s, began at 3.4 s instead of 0.8 s. Here everything that needs the main
    /// actor is done first, synchronously (the executable, the CACHED TLS material, the process with
    /// its environment and termination handler), and ONE off-main task runs the sweep, checks the
    /// socket and starts the process. The sweep still runs before our spawn and off the main actor
    /// (#3928, #4690).
    ///
    /// Returns false, having started nothing, whenever the ordinary path must decide: a pending
    /// port-conflict choice, a transport other than the container socket, sharing on without a valid
    /// address, no cached TLS material yet (the first launch of a version), or a live engine on the
    /// socket (somebody else's -- the conflict path handles it).
    func launchEngineAheadOfTheWindow() async throws -> Bool {
        guard pendingPortConflictResolution == nil,
              case .uds(let socketPath) = EngineConfig.transportMode else { return false }
        // The same material `prepareAccessMaterial` would pick, but only from its cache; none in local socket mode (#8258).
        let publicBaseURL: URL?
        let accessMaterial: RemoteAccessTLSMaterial?
        let executablePath = try resolveEngineExecutablePath()
        if Self.skipsTLSPreparation {
            publicBaseURL = nil
            accessMaterial = nil
        } else {
            guard let url = RemoteAccessConfig.publicBaseURL, RemoteAccessConfig.hostingEnabled else { return false }
            publicBaseURL = url
            let arguments = Self.remoteAccessTLSArguments(publicBaseURL: url)
            guard let cacheKey = Self.tlsCacheKey(executablePath: executablePath, arguments: arguments),
                  let cached = Self.cachedTLSMaterial(forKey: cacheKey) else { return false }
            accessMaterial = cached
            LaunchProfile.milestone("engine TLS material reused (no subprocess)")
        }
        let process = try makeEngineProcess(
            executablePath: executablePath, accessMaterial: accessMaterial, publicBaseURL: publicBaseURL
        )
        let unstarted = UnstartedEngineProcess(process: process)
        let handover = launchSecretHandover
        let started = try await Task.detached(priority: .userInitiated) { () throws -> Bool in
            Self.sweepOrphanEnginesIfAllowed()
            LaunchProfile.milestone("orphan engine sweep finished (off-main)")
            if EngineSocketConflict.isLive(socketPath: socketPath) { return false }
            unstarted.process.environment?["FICHERO_SPAWNED_AT"] = String(Date().timeIntervalSince1970)
            try unstarted.process.run()
            handover?.deliver()
            LaunchProfile.milestone("engine process launched", detail: "pid \(unstarted.process.processIdentifier)")
            return true
        }.value
        guard started else { return false }
        recordLaunchedEngine(process)
        return true
    }

    /// The engine executable inside the app bundle (#3749 locations).
    private func resolveEngineExecutablePath() throws -> String {
        let backendAppPath = try resolveBackendAppPath(bundlePath: Bundle.main.bundlePath)
        logger.info("Embedded engine: \(backendAppPath)")
        return "\(backendAppPath)/Contents/MacOS/Fichero Server"
    }

    /// The engine process, ready to run: arguments, environment, log, token file, termination
    /// handler. The one builder both launch paths use, so the engine they start is the same.
    private func makeEngineProcess(
        executablePath: String,
        accessMaterial: RemoteAccessTLSMaterial?,
        publicBaseURL: URL?
    ) throws -> Process {
        // Persist the SPKI pin for every host the engine binds to. The
        // remote-access cert is also served on loopback, so pins match (#2611).
        // No material in local socket mode: the engine serves no TLS then (#8258).
        if let accessMaterial { try persistSPKIPins(accessMaterial, publicBaseURL: publicBaseURL) }

        logger.info("Launching backend process: \(executablePath)")

        // Use Process for direct process control - much simpler than NSWorkspace
        let process = Process()
        process.executableURL = URL(fileURLWithPath: executablePath)
        // Mirror start_fichero_server.sh HTTPS args (#2603/#2604/#2611).
        process.arguments = accessMaterial.map { ["--ssl-certfile", $0.certificatePath, "--ssl-keyfile", $0.keyPath] } ?? []
        // Mint the bootstrap token and a launch nonce HERE, in the app, and
        // pass both to the spawn (#2862). The app is authoritative: it writes
        // the token file itself (below) instead of racing to read whatever the
        // engine mints, and it can issue an authenticated readiness probe the
        // instant the engine binds. The nonce lets readiness prove the engine
        // answering /api/health is the child we launched.
        let bootstrapToken = Self.generateSecret()
        let launchNonce = Self.generateSecret()
        expectedLaunchNonce = launchNonce

        try EngineConfig.prepareUDSDirectory()
        process.environment = buildChildEnvironment(
            bootstrapToken: bootstrapToken,
            launchNonce: launchNonce,
            accessMaterial: accessMaterial,
            publicBaseURL: publicBaseURL
        )

        // The first-run secret rides the stdin pipe, never the environment or argv (#5797).
        let handover = LaunchSecretHandover.attach(to: process, secret: Self.generateLaunchSecret())
        launchSecretHandover = handover
        EngineLaunchSecretStore.current = handover.secret

        // Diagnostic (#757): capture engine stdout/stderr to a tail-able file
        // in ~/Library/Logs/ so Release-build engine failures surface instead
        // of getting silently swallowed.
        let logHandle = try openEngineLogHandle()
        process.standardOutput = logHandle
        process.standardError = logHandle

        // Pre-write the token file ONLY when it is absent/empty (#2862/#2863,
        // narrowed 2026-08-04). The old unconditional write here clobbered a
        // LIVE engine's token: if this spawn never takes the port over (an
        // external/older engine still serving, or the child aborts), the file
        // is left holding a token that engine never adopted — the serving
        // engine 401s every file-reading client (CLI, MCP, curl) while the
        // app hums along on its in-memory token. The engine-side launcher
        // guards this exact race (`prepare_app_bootstrap_token_for_launch`);
        // this is the app-side half. When the child DOES start, it adopts
        // FICHERO_BOOTSTRAP_TOKEN and writes the file itself at startup
        // (`initialize_token`), so deferring loses nothing — the pre-write
        // only ever mattered for the blank-file 401 window, which the
        // absent/empty case still covers.
        if let tokenURL = AuthTokenMiddleware.bootstrapTokenFileURL(),
           Self.shouldPreWriteBootstrapTokenFile(at: tokenURL) {
            Self.writeBootstrapTokenFile(bootstrapToken, at: tokenURL)
        }

        // If the engine dies on its own (crash, import error, port lost), flip
        // to .failed with the tail of engine.log instead of leaving the UI
        // stuck on a spinner or a blank window (#2863). Skipped when WE asked
        // it to stop. terminationHandler runs off the main actor, so hop back.
        intentionalStop = false
        process.terminationHandler = makeTerminationHandler()
        spawnedWithLibraryGrants = process.environment?["FICHERO_LIBRARY_BOOKMARKS"] != nil
        return process
    }

    /// Track a started engine: its PID for stop, its `Process` so the termination handler lives.
    private func recordLaunchedEngine(_ process: Process) {
        let pid = process.processIdentifier
        logger.info("Backend process launched successfully (PID: \(pid))")
        backendPID = pid
        backendProcess = process
    }

    /// Locate the embedded engine bundle (#3749: Contents/Helpers for MAS,
    /// Contents/Resources for Developer ID/DMG). Throws `.backendAppNotFound`
    /// with the same diagnostic logging the inline check used to do.
    private func resolveBackendAppPath(bundlePath: String) throws -> String {
        // Bundle is named "Fichero Server.app" (briefcase formal_name =
        // "Fichero Server"), bundle ID app.fichero.fichero.engine.
        let candidates = Self.engineBundleSubpaths.map { "\(bundlePath)/\($0)" }
        guard let backendAppPath = candidates.first(where: {
            FileManager.default.fileExists(atPath: "\($0)/Contents/MacOS/Fichero Server")
        }) else {
            let executablePath = candidates[0] + "/Contents/MacOS/Fichero Server"
            logger.error("Backend executable not found at: \(executablePath)")
            // Debug builds skip the "Embed Fichero Server" phase (it only runs in
            // Release), so in a Debug ⌘R the engine is expected to be running
            // externally on :8765. If it isn't, that's this path.
            let message = "Debug: start Fichero Server first — fichero-server/scripts/start_fichero_server.sh. "
                + "Release: briefcase build macOS --app server (in fichero-server/), then rebuild."
            logger.error("\(message, privacy: .public)")
            throw BackendError.backendAppNotFound
        }
        return backendAppPath
    }

    /// Prepare the TLS material for either the loopback-only or hosted
    /// (remote-access) case, returning the material plus the public URL when
    /// hosting is enabled.
    private func prepareAccessMaterial(
        executablePath: String
    ) async throws -> (accessMaterial: RemoteAccessTLSMaterial?, publicBaseURL: URL?) {
        if Self.skipsTLSPreparation { return (nil, nil) }
        if RemoteAccessConfig.hostingEnabled {
            guard let url = RemoteAccessConfig.publicBaseURL else {
                throw BackendError.launchFailed(
                    NSError(
                        domain: "EmbeddedBackendService",
                        code: 1,
                        userInfo: [NSLocalizedDescriptionKey: "Remote access needs a reachable HTTPS URL."]
                    )
                )
            }
            let accessMaterial = try await prepareRemoteAccessTLSMaterial(
                executablePath: executablePath,
                publicBaseURL: url
            )
            return (accessMaterial, url)
        } else {
            let accessMaterial = try await prepareLocalAccessTLSMaterial(executablePath: executablePath)
            return (accessMaterial, nil)
        }
    }

    private func persistSPKIPins(_ accessMaterial: RemoteAccessTLSMaterial, publicBaseURL: URL?) throws {
        try RemoteCertificatePinning.persistHostedBackendSPKIPin(
            accessMaterial.spkiPin,
            hostString: EngineConfig.defaultHostString
        )
        // Only for an address WE terminate TLS on. Behind `tailscale serve` the
        // advertised `.ts.net` name answers with Tailscale's own Let's Encrypt
        // certificate, so filing the engine's self-signed pin under that host
        // records a key nothing there will ever present — and, because the
        // public-CA exemption in `shouldEnforcePinning` only holds while no pin
        // exists, that stale entry is what re-arms pinning and refuses every
        // Mac-to-Mac connection over Tailscale (#5041).
        if let publicBaseURL {
            if RemoteCertificatePinning.usesPublicCertificateAuthority(url: publicBaseURL) {
                RemoteCertificatePinning.clearAdvertisedSPKIPin(hostString: publicBaseURL.absoluteString)
                RemoteCertificatePinning.clearPersistedSPKIPin(hostString: publicBaseURL.absoluteString)
            } else {
                try RemoteCertificatePinning.persistHostedBackendSPKIPin(
                    accessMaterial.spkiPin,
                    hostString: publicBaseURL.absoluteString
                )
            }
        }
    }

    /// Build the child env from the app's environment with every inherited
    /// FICHERO_* stripped (#3933). The engine's security posture — auth on/off
    /// (FICHERO_DISABLE_AUTH), bind surface (FICHERO_LAN_HOST/FICHERO_BIND_HOST)
    /// — is decided ENTIRELY by the FICHERO_* keys set below, never by a stray
    /// one in the launching shell. `FICHERO_DISABLE_AUTH=1 open Fichero.app`
    /// must not spawn an auth-less engine. Non-FICHERO vars (PATH, HOME,
    /// locale, dyld/xpc, …) are inherited unchanged — the bundled interpreter
    /// needs them and none influence engine auth or bind. This fails closed
    /// for any FICHERO_* added later: unknown ones are dropped until
    /// explicitly set here.
    private func buildChildEnvironment(
        bootstrapToken: String,
        launchNonce: String,
        accessMaterial: RemoteAccessTLSMaterial?,
        publicBaseURL: URL?
    ) -> [String: String] {
        let inherited = ProcessInfo.processInfo.environment
        var environment = Self.childEnvironmentBase(inheriting: inherited)
            .merging(Self.allowedRootsPassThrough(inheriting: inherited)) { _, kept in kept }
        // Engine watches this PID and self-terminates if we die without a
        // chance to call .stop() (e.g., SIGKILL). Belt-and-braces with the
        // applicationWillTerminate path.
        environment["FICHERO_PARENT_PID"] = String(ProcessInfo.processInfo.processIdentifier)
        environment["FICHERO_BOOTSTRAP_TOKEN"] = bootstrapToken
        environment["FICHERO_LAUNCH_NONCE"] = launchNonce
        if let accessMaterial {
            environment["FICHERO_TLS_CERTFILE"] = accessMaterial.certificatePath
            environment["FICHERO_TLS_KEYFILE"] = accessMaterial.keyPath
            environment["FICHERO_TLS_SPKI_HASH"] = accessMaterial.spkiPin
            environment["FICHERO_BIND_HOST"] = accessMaterial.bindHost
        }
        // The engine binds the same private socket the app dials; only the
        // embedded spawn sets it. Sharing adds a TLS listener on the standard
        // port for the command-line tool, MCP clients, and paired devices; a
        // Bonjour address must also listen on the network interface.
        environment["FICHERO_UDS_PATH"] = EngineConfig.udsSocketPath
        // engine.log is the engine's captured stdout/stderr; the engine rotates and prunes it itself
        // (`engine.log-rotates-by-size`, 10 MB x 5, `engine.logs-pruned-at-launch`, 14 days).
        environment["FICHERO_ENGINE_LOG_PATH"] = Self.engineLogURL.path
        // The search embedder is a forked child (#5847); a fork after the Objective-C runtime is up crashes on macOS
        // unless this is set BEFORE the engine starts (setting it in the child is too late).
        environment["OBJC_DISABLE_INITIALIZE_FORK_SAFETY"] = "YES"
        if RemoteAccessConfig.hostingEnabled {
            environment["FICHERO_TCP_TLS_ALSO"] = "1"
            if let host = RemoteAccessConfig.lanListenerHost(publicHost: RemoteAccessConfig.publicBaseURL?.host) {
                environment["FICHERO_LAN_HOST"] = host
            }
        }
        if let publicBaseURL, let accessMaterial {
            // Reuse the same env contract as RemoteAccessConfig so the
            // remote-access launch path cannot drift from the helper (#2611).
            environment.merge(
                RemoteAccessConfig.launchEnvironment(
                    for: publicBaseURL,
                    material: accessMaterial,
                    bonjourEnabled: RemoteAccessConfig.bonjourEnabled
                ),
                uniquingKeysWith: { $1 }
            )
        }
        environment["FICHERO_FEATURE_TIER"] =
            FeatureManager.shared.activeBuildTier.environmentValue
        // No FICHERO_MULTIUSER: Multi-user is the engine's persisted choice, switched through its route (#5914), not an environment value.
        #if os(macOS)
        // Sandboxed (Mac App Store) engine: hand it the security-scoped bookmarks for
        // the user's libraries (#3747). A dynamic Powerbox grant does NOT inherit into
        // a child process, so without these the engine cannot open a library in
        // ~/Documents at all — a plain open() is denied and DuckDB fails with it.
        // Nil (so the var is absent) when there is nothing to send: every
        // non-sandboxed DMG run, where the engine already has filesystem access.
        if let bookmarks = FolderAccessManager.shared.engineBookmarkPayload() {
            environment["FICHERO_LIBRARY_BOOKMARKS"] = bookmarks
        }
        #endif
        return environment
    }

    private func openEngineLogHandle() throws -> FileHandle {
        // One owner for the path (`+Readiness.swift`): the writer and the
        // readers had resolved it independently, in two files.
        let logURL = Self.engineLogURL
        try? FileManager.default.createDirectory(
            at: logURL.deletingLastPathComponent(),
            withIntermediateDirectories: true
        )
        // APPEND, never truncate.
        //
        // `createFile(atPath:contents:nil)` on an existing file empties it, so
        // every spawn destroyed the previous engine's log — and the spawn that
        // matters most is the one that FOLLOWS a crash. Observed 2026-08-04: the
        // engine died mid-import (the app saw `remoteConnectionClosed`), the
        // supervisor restarted it (#4064), and by the time anyone looked the log
        // held only the new engine's healthy output. The evidence was deleted by
        // the recovery.
        //
        // Only create when absent; otherwise open and seek to the end. A run
        // marker goes in first so consecutive runs are separable in one file —
        // without it, appending would merge two engines' output into an
        // undifferentiated stream, which trades one unreadable log for another.
        if !FileManager.default.fileExists(atPath: logURL.path) {
            FileManager.default.createFile(atPath: logURL.path, contents: nil)
        }
        let handle = try FileHandle(forWritingTo: logURL)
        try handle.seekToEnd()
        let marker = "\n===== engine spawn \(Date().formatted(.iso8601)) =====\n"
        if let data = marker.data(using: .utf8) {
            try? handle.write(contentsOf: data)
        }
        return handle
    }

    private func makeTerminationHandler() -> @Sendable (Process) -> Void {
        { [weak self] proc in
            // Decode BOTH fields: for `.uncaughtSignal`, `terminationStatus` is
            // the SIGNAL NUMBER, not an exit code — reading only the status
            // reports a SIGPIPE (signal 13) as the false "exit code 13" (#dev).
            let status = proc.terminationStatus
            let reason = proc.terminationReason
            let description = Self.describeTermination(status: status, reason: reason)
            let wasSignal = reason == .uncaughtSignal
            let wasSigpipe = wasSignal && status == SIGPIPE
            Task { @MainActor [weak self] in
                guard let self, !self.intentionalStop else { return }

                // A SIGPIPE is the engine being told a client hung up mid-write
                // (a cancelled probe, a connection dropped after a 401) — NOT a
                // crash. The engine now ignores SIGPIPE (see engine __main__),
                // so this should not fire; if an older engine build still dies
                // this way, log it honestly and do NOT feed it to the crash
                // restart loop, whose "start already in flight" churn (#3108)
                // is the stuck-on-launch symptom. The readiness/heartbeat loop
                // re-drives the connection on its own.
                if wasSigpipe {
                    logger.notice(
                        "Engine received SIGPIPE (client closed mid-write); not a crash, not restarting"
                    )
                    return
                }

                logger.error("Engine terminated unexpectedly (\(description, privacy: .public))")
                LaunchProfile.milestone("engine exited", detail: description)

                let tail = Self.tailEngineLog(lines: 20)
                if Self.shouldSurfaceUnexpectedExitImmediately(status: self.status, isStarting: self.isStarting) {
                    self.status = .failed
                    self.errorMessage = Self.unexpectedExitDiagnosis(description: description, tail: tail)
                    return
                }

                // #18: auto-restart a crashed embedded engine so a transient
                // crash self-heals with no manual Retry — but stop if it keeps
                // dying, to avoid a hot restart loop.
                guard self.shouldAutoRestartAfterCrash() else {
                    self.status = .failed
                    // tailEngineLog always says something — the lines, or why
                    // there are none — so there is no empty case to skip.
                    self.errorMessage = "Fichero Server keeps crashing (\(description)) — "
                        + "stopped auto-restarting after \(EngineCrashLoopGuard.maxRestarts) restarts "
                        + "in \(Int(EngineCrashLoopGuard.window))s.\n\n\(tail)"
                    return
                }

                logger.info("Auto-restarting engine after unexpected termination (\(description, privacy: .public))")
                self.status = .starting
                do {
                    try await self.start()
                } catch {
                    let tail = Self.tailEngineLog(lines: 20)
                    self.status = .failed
                    self.errorMessage = "Fichero Server terminated (\(description)) and could not be "
                        + "restarted: \(error.localizedDescription)\n\n\(tail)"
                }
            }
        }
    }

    static func shouldSurfaceUnexpectedExitImmediately(status: BackendStatus, isStarting: Bool) -> Bool {
        if isStarting { return true }
        if case .starting = status { return true }
        return false
    }

    static func unexpectedExitDiagnosis(description: String, tail: String) -> String {
        "Fichero Server exited unexpectedly (\(description))."
            + (tail.isEmpty ? "" : "\n\n\(tail)")
    }

    /// Human-readable termination cause. For `.uncaughtSignal`, `status` is the
    /// signal number (e.g. 13 = SIGPIPE), NOT an exit code — decode it as a
    /// signal so logs and the failure banner never mislabel a signal as an exit
    /// code. For `.exit`, `status` is the real process exit code.
    nonisolated static func describeTermination(status: Int32, reason: Process.TerminationReason) -> String {
        switch reason {
        case .uncaughtSignal:
            let name = signalName(status)
            return name.map { "signal \(status) \($0)" } ?? "signal \(status)"
        case .exit:
            return "exit code \(status)"
        @unknown default:
            return "status \(status)"
        }
    }

    /// Best-effort symbolic name for a termination signal (e.g. 13 → "SIGPIPE").
    nonisolated private static func signalName(_ signalNumber: Int32) -> String? {
        guard let cName = strsignal(signalNumber) else { return nil }
        let text = String(cString: cName)
        // strsignal returns a human phrase ("Broken pipe"); prefer the SIGxxx
        // mnemonic for the ones we actually reason about, fall back to the phrase.
        switch signalNumber {
        case SIGPIPE: return "SIGPIPE"
        case SIGKILL: return "SIGKILL"
        case SIGTERM: return "SIGTERM"
        case SIGSEGV: return "SIGSEGV"
        case SIGABRT: return "SIGABRT"
        case SIGBUS: return "SIGBUS"
        case SIGILL: return "SIGILL"
        default: return text.isEmpty ? nil : text
        }
    }
}
#endif
