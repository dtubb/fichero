import FicheroAPIClient
import Foundation

/// Another Fichero engine already answering on the container socket (2026-09-28).
///
/// Every build that runs an engine on this Mac -- the installed app, Dev Embedded, a Dev Local engine
/// started from the shell -- uses ONE socket path in the app container and ONE `.api-key` beside it.
/// A second engine spawned over a live one rebinds the path and rewrites the key under it, and the
/// app then gets 401 on some requests and 200 on others (found when the installed /Applications
/// build started alongside a dev build). So before spawning, a live socket is a CONFLICT, surfaced in
/// the window like a held port -- Use it or Quit (Stop it when the holder's pid is known) -- never a
/// second engine. Pure: the rules live where a test can reach them.
enum EngineSocketConflict {
    enum Decision: Equatable {
        /// Nothing answers on the socket: spawn our engine.
        case spawnOurs
        /// The person chose Use it: adopt the engine that answers (still gated on the authenticated probe).
        case adoptExisting
        /// The person chose Stop it and the holder's pid is known: stop it, then spawn.
        case stopThenSpawn(pid: Int)
        /// No decision yet (or Stop it with no pid to stop): show the conflict in the window.
        case surface
    }

    /// `contractDiffers`: the live engine speaks another API contract than this app (#6244), so Use it is
    /// never taken -- the conflict stays up and the window offers only Stop it / Quit.
    static func decision(
        socketLive: Bool, holderPID: Int?, pendingChoice: EmbeddedBackendService.PortConflictResolution?,
        contractDiffers: Bool = false
    ) -> Decision {
        guard socketLive else { return .spawnOurs }
        switch pendingChoice {
        case .useIt: return contractDiffers ? .surface : .adoptExisting
        case .stopIt: return holderPID.map { .stopThenSpawn(pid: $0) } ?? .surface
        case nil: return .surface
        }
    }

    /// Whether an engine ANSWERS on `socketPath`: a connect succeeds. A socket file with nothing
    /// listening behind it (an engine that died) is not live -- the spawn clears it as before.
    nonisolated static func isLive(socketPath: String) -> Bool {
        // The probe can end in adopting this engine, so a fallback socket in a directory we do not own is not live.
        guard EngineConfig.udsDirectoryTrusted(socketPath: socketPath) else { return false }
        let descriptor = socket(AF_UNIX, SOCK_STREAM, 0)
        guard descriptor >= 0 else { return false }
        defer { close(descriptor) }
        var address = sockaddr_un()
        address.sun_family = sa_family_t(AF_UNIX)
        let pathBytes = Array(socketPath.utf8)
        guard pathBytes.count < MemoryLayout.size(ofValue: address.sun_path) else { return false }
        withUnsafeMutableBytes(of: &address.sun_path) { raw in
            raw.copyBytes(from: pathBytes)
            raw[pathBytes.count] = 0
        }
        let length = socklen_t(MemoryLayout<sockaddr_un>.size)
        return withUnsafePointer(to: &address) { pointer in
            pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) { connect(descriptor, $0, length) == 0 }
        }
    }

    /// What the live engine says of itself on its unauthenticated `/api/health`, to name it in the window.
    struct LiveEngine: Equatable {
        var version: String?
        var pid: Int?
        /// The app the engine runs from (`engine_owner`): a bundle path such as "/Applications/Fichero.app",
        /// or "dev external" for a script-started engine (7c00a47ed).
        var owner: String?
        /// Its `contract` is not this app's (`ContractCompatibility`), or it did not say one (#6244).
        var contractDiffers = false

        /// Its health did not answer or did not decode: nothing named, and never adopted.
        static let unreadable = LiveEngine(contractDiffers: true)
    }

    /// The live engine's version, pid and owning app (`engine_pid`, `engine_owner`); each nil when unsaid. An engine
    /// whose health cannot be read (an old schema, a timeout, not a 200) is taken for another contract (#6244): Use it
    /// is never offered for an engine nothing is known of.
    @MainActor static func liveEngine(socketPath: String) async -> LiveEngine {
        await liveEngine(over: .uds(path: socketPath))
    }

    /// The same read for the holder of port 8765, over the pinned HTTPS client (#6262).
    @MainActor static func liveEngine(over transportMode: TransportMode) async -> LiveEngine {
        let client = FicheroClient(baseURL: EngineConfig.host, transportMode: transportMode)
        guard let response = try? await client.api.healthCheckApiHealthGet(.init()),
              case .ok(let okResponse) = response, let health = try? okResponse.body.json else { return .unreadable }
        return LiveEngine(version: health.backendVersion, pid: health.enginePid, owner: health.engineOwner,
                          contractDiffers: ContractCompatibility.mismatch(engine: health.contract) != nil)
    }
}

/// What holds things up in `.portConflict`: port 8765, or another engine on the container socket.
/// Nonisolated: `BackendError.errorDescription` words it too.
nonisolated enum EngineConflict: Equatable, Sendable {
    case port8765
    case socket(pid: Int?, version: String?, owner: String? = nil, contractDiffers: Bool = false)
    /// Port 8765 is held by an engine on another API contract, or one whose health cannot be read (#6262).
    case port8765OtherContract(pid: Int?, version: String?, owner: String? = nil)

    /// One sentence naming the other engine as far as it is known -- never an invented version or pid.
    /// Use it is offered only for an engine this app can talk to (#6244).
    var offersUseIt: Bool {
        if case .socket(_, _, _, true) = self { return false }
        if case .port8765OtherContract = self { return false }
        return true
    }

    var sentence: String {
        switch self {
        case .port8765:
            return "Another process is already using port 8765."
        case .port8765OtherContract(let pid, let version, let owner):
            return Self.otherContractSentence(pid: pid, version: version, owner: owner)
        case .socket(let pid, let version, let owner, let contractDiffers):
            if contractDiffers { return Self.otherContractSentence(pid: pid, version: version, owner: owner) }
            var named = "Another Fichero Server"
            if let version { named += " (version \(version))" }
            if let pid { named += ", PID \(pid)," }
            if let from = Self.ownerPhrase(owner) { named += " " + from }
            return named + " is already running on this Mac. Fichero will not start a second one over it: "
                + "use that one, or quit the other Fichero first."
        }
    }

    private static func otherContractSentence(pid: Int?, version: String?, owner: String?) -> String {
        var named = "Another Fichero Server"
        if let version { named += " (version \(version))" }
        if let pid { named += ", PID \(pid)," }
        if let from = ownerPhrase(owner) { named += " " + from }
        return named + " is already running on this Mac, built for a different version of Fichero than this "
            + "app, so Fichero can't use it or start a second one over it: quit the other Fichero first."
    }

    /// Where the other engine runs from, in words: the app bundle's name ("from Fichero.app in
    /// /Applications"), or "started from a script" for "dev external". Nil when it did not say.
    static func ownerPhrase(_ owner: String?) -> String? {
        guard let owner, !owner.isEmpty else { return nil }
        if owner == "dev external" { return "started from a script" }
        let url = URL(fileURLWithPath: owner)
        return "from \(url.lastPathComponent) in \(url.deletingLastPathComponent().path)"
    }
}
