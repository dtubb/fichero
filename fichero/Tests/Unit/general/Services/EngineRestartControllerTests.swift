@testable import Fichero
import Foundation
import Testing

/// The engine controller half of `EngineRestartPolicyTests` (which runs host-less in FicheroCore): these name
/// `EngineLifecycleController`, `EngineProcessControl` and `EmbeddedBackendService`, which live in the app target,
/// so they run hosted (#8548).
struct EngineRestartControllerTests {
    @Test func theSupervisorTriesFiveTimesBeforeTheRetryQuitModal() {
        #expect(EngineLifecycleController.supervisedAutoRestartAttempts == 5)
    }

    // engine.one-restart-path (#7244): a restart through the controller stops and starts the engine process once each,
    // and a second time only when a start already in flight was killed by the stop (#5909).
    @MainActor
    private final class CountingProcess: EngineProcessControl {
        var status: EmbeddedBackendService.BackendStatus
        var events: [String] = []
        let statusAfterFirstStart: EmbeddedBackendService.BackendStatus
        init(statusAfterFirstStart: EmbeddedBackendService.BackendStatus) {
            status = .running
            self.statusAfterFirstStart = statusAfterFirstStart
        }
        func stopForRestart(askedBy caller: String) { events.append("stop:\(caller)") }
        func start() async throws {
            events.append("start")
            status = events.filter { $0 == "start" }.count == 1 ? statusAfterFirstStart : .running
        }
    }

    @MainActor
    @Test func aRestartStopsOnceRunsWhileStoppedThenStartsOnce() async throws {
        let controller = EngineLifecycleController()
        let process = CountingProcess(statusAfterFirstStart: .running)
        controller.restartProcess = process
        controller.handOff = { process.events.append("handOff") }
        try await controller.restart(reason: "test") { process.events.append("whileStopped") }
        #expect(process.events == ["stop:test", "whileStopped", "start", "handOff"])
    }

    @MainActor
    @Test func aRestartStartsAgainWhenTheFirstStartWasKilledByTheStop() async throws {
        let controller = EngineLifecycleController()
        let process = CountingProcess(statusAfterFirstStart: .stopped)
        controller.restartProcess = process
        controller.handOff = { process.events.append("handOff") }
        try await controller.restart(reason: "test")
        #expect(process.events == ["stop:test", "start", "start", "handOff"])
    }

    // #8261: a respawned engine holds no keys, grants or loaded libraries, so a restart ends with the same handoff
    // the first connect runs, once, after the engine is started.
    @MainActor
    @Test func aRestartRunsThePostHealthHandoffOnceAfterTheStart() async throws {
        let controller = EngineLifecycleController()
        let process = CountingProcess(statusAfterFirstStart: .running)
        controller.restartProcess = process
        var handOffs = 0
        controller.handOff = {
            handOffs += 1
            process.events.append("handOff")
        }
        try await controller.restart(reason: "test")
        #expect(handOffs == 1)
        #expect(process.events.last == "handOff")
    }
}
