#if os(macOS)
import FicheroAPIClient
import Foundation
import OpenAPIRuntime
import Testing

@testable import Fichero

/// Tests for the AppleScript bridge helpers and async execution wrapper.
@Suite("AppleScript bridge")
struct AppleScriptBridgeTests {

    @Test("runAsyncWithoutBlocking returns an async value on the main thread")
    @MainActor
    func runAsyncWithoutBlockingReturnsValue() throws {
        let result = try runAsyncWithoutBlocking {
            await "hello"
        }
        #expect(result == "hello")
    }

    @Test("the AppleScript import refuses a mode other than link, copy or move before any request (#3288)")
    @MainActor
    func importRefusesAnUnknownMode() async {
        for mode in ["bogus", "index", ""] {
            await #expect(throws: AppleScriptBridgeError.self) {
                try await AppleScriptBridge.shared.importFile(filePath: "/Drop/a.txt", folderPath: nil, mode: mode)
            }
        }
    }

    @Test("a refused AppleScript command says the engine's words; without them it names the status (#3931)")
    func refusalSaysTheEngineWords() async {
        let body = UndocumentedPayload(body: HTTPBody(#"{"detail":"This chain has no steps."}"#))
        let refused: Error = await AppleScriptBridgeError.refused(409, body)
        #expect(refused.localizedDescription == "This chain has no steps.")

        let bare: Error = await AppleScriptBridgeError.refused(503, UndocumentedPayload())
        #expect(bare.localizedDescription == "Unexpected response: HTTP 503")
        let invalid: Error = AppleScriptBridgeError.validationError("limit must be positive")
        #expect(invalid.localizedDescription == "limit must be positive")
    }

    @Test("AppleScript inputs round-trip through OpenAPI object container")
    func inputsContainerRoundTrip() throws {
        let inputs: [String: any Sendable] = [
            "query": "find pdf",
            "limit": 5,
            "enabled": true
        ]
        let container = try OpenAPIObjectContainer(
            unvalidatedValue: inputs.mapValues { $0 as (any Sendable)? }
        )
        #expect(container.value["query"] as? String == "find pdf")
        #expect(container.value["limit"] as? Int == 5)
        #expect(container.value["enabled"] as? Bool == true)
    }
}
#endif
