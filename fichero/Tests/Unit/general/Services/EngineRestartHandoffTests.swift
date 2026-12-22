import Foundation
import Testing

@testable import Fichero

/// `restart(reason:)` ends with the same post-health handoff as the first connect (#8261): a respawned engine holds
/// no provider keys, no folder grants and no loaded libraries. Read from source because no engine runs in a unit test.
struct EngineRestartHandoffTests {
    private func source() throws -> String {
        try String(
            contentsOf: AppSource.root().appendingPathComponent("Services/EngineLifecycleController.swift"),
            encoding: .utf8
        )
    }

    private func body(of signature: String, in text: String) throws -> Substring {
        let start = try #require(text.range(of: signature))
        let rest = text[start.upperBound...]
        let end = rest.range(of: "\n    }\n")?.lowerBound ?? rest.endIndex
        return rest[..<end]
    }

    @Test func restartRunsTheHandoff() throws {
        let text = try source()
        #expect(try body(of: "func restart(reason: String", in: text).contains("await handOffToReadyEngine()"))
    }

    @Test func firstConnectRunsTheSameHandoff() throws {
        let text = try source()
        #expect(try body(of: "func finishSuccessfulConnect(", in: text).contains("await handOffToReadyEngine()"))
    }

    @Test func theHandoffSuppliesKeysGrantsAndLibraries() throws {
        let text = try source()
        let handoff = try body(of: "func handOffToReadyEngine()", in: text)
        #expect(handoff.contains("supplyProviderKeysToEngine()"))
        #expect(handoff.contains("resendAllGrantsToEngine()"))
        #expect(handoff.contains("refreshAfterBackendBecameReady()"))
    }
}
