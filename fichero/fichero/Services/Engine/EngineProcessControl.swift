/// The stop and start `EngineLifecycleController.restart` makes of the engine process.
@MainActor
protocol EngineProcessControl: AnyObject {
    var status: EmbeddedBackendService.BackendStatus { get }
    func stopForRestart(askedBy caller: String)
    func start() async throws
}

extension EmbeddedBackendService: EngineProcessControl {
    func stopForRestart(askedBy caller: String) { stop(askedBy: caller) }
}
