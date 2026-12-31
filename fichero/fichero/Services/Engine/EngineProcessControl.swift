/// The stop and start `EngineLifecycleController.restart` makes of the engine process.
@MainActor
protocol EngineProcessControl: AnyObject {
    var status: EmbeddedBackendService.BackendStatus { get }
    func stopForRestart(askedBy caller: String)
    func start() async throws
}

extension EmbeddedBackendService: EngineProcessControl {
    /// A restart the person, an update or the menu asked for is not a crash: forget the count (#8043). The supervised
    /// auto-restart stops through `stopAndAwaitExit`, never here, so its crashes keep adding up.
    func stopForRestart(askedBy caller: String) {
        crashLoopGuard.cleanRestart()
        stop(askedBy: caller)
    }

    /// The awaited form for the Retry and Restart Server the person asks for (`EngineLifecycleController.retry()`): also not a
    /// crash, so it forgets the count too (#8043).
    func stopAndAwaitExitForRestart(askedBy caller: String) async {
        crashLoopGuard.cleanRestart()
        await stopAndAwaitExit(policy: .restart, askedBy: caller)
    }
}
