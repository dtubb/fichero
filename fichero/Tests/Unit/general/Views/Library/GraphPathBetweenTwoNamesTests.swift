@testable import Fichero
import Foundation
import Testing

struct GraphPathBetweenTwoNamesTests {

    @Test("the path request names the engine's own query parameters")
    func queryNamesMatchTheRoute() throws {
        let client = try String(
            contentsOf: AppSource.root().appendingPathComponent("Services/EntityService+KnowledgeGraph.swift"),
            encoding: .utf8)
        let body = try #require(client.components(separatedBy: "func kgGraphPath").last?
            .components(separatedBy: "func kgGraphSimilar").first)
        #expect(body.contains("URLQueryItem(name: \"source\""))
        #expect(body.contains("URLQueryItem(name: \"target\""))
        #expect(!body.contains("source_entity_id"))
    }
}
