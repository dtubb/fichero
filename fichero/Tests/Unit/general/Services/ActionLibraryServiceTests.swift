@testable import Fichero
import FicheroAPIClient
import Foundation
import OpenAPIRuntime
import Testing

@Suite("ActionLibraryService bridges")
@MainActor
struct ActionLibraryServiceTests {

    private struct ActionPayload: Codable, Equatable {
        let name: String
        let enabled: Bool
        let count: Int
    }

    private static func client() -> FicheroClient {
        FicheroClient(baseURL: EngineConfig.host, transportMode: EngineConfig.transportMode)
    }

    @Test("a refused action call says the engine's words; a body without them stays the generic sentence (#3931)")
    func refusalSaysTheEngineWords() async {
        let body = UndocumentedPayload(body: HTTPBody(#"{"detail":"This action is used by 2 recipes."}"#))
        #expect(await ActionLibraryError.refused(body).errorDescription == "This action is used by 2 recipes.")
        #expect(await ActionLibraryError.refused(UndocumentedPayload()).errorDescription == "Server error")
    }

    @Test("decodeModel preserves typed values through the generated-client bridge")
    func decodeModel() throws {
        let service = ActionLibraryService(client: Self.client())
        let input = ActionPayload(name: "Summarise", enabled: true, count: 3)

        let decoded = try service.decodeModel(from: input, as: ActionPayload.self)

        #expect(decoded == input)
    }

    @Test("objectContainer preserves nested JSON payloads for action graph requests")
    func objectContainer() throws {
        let service = ActionLibraryService(client: Self.client())
        let container = try service.objectContainer(from: [
            "kind": "workflow",
            "enabled": true,
            "nodes": [["id": "node-1", "label": "Extract"]]
        ])

        let value = try #require(container.value)
        #expect(value["kind"] as? String == "workflow")
        #expect(value["enabled"] as? Bool == true)
        let nodes = try #require(value["nodes"] as? [[String: any Sendable]])
        #expect(nodes.first?["id"] as? String == "node-1")
        #expect(nodes.first?["label"] as? String == "Extract")
    }

    @Test("objectContainer rejects values that JSON cannot represent")
    func objectContainerRejectsNonJSONValue() {
        let service = ActionLibraryService(client: Self.client())

        #expect(throws: Error.self) {
            try service.objectContainer(from: ["date": Date()])
        }
    }
}
