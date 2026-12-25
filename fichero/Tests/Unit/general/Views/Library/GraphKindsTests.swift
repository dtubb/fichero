@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// spec: kg-rendering — `kg.render.graph-shows-chosen-kinds`,
/// `kg.render.first-focus-is-a-person` (#6774).
struct GraphKindsTests {
    private func entity(_ id: String, _ type: String, corroboration: Int) throws -> Components.Schemas.KnowledgeEntity {
        let json = """
        {"id": "\(id)", "canonical_name": "\(id)", "entity_type": "\(type)",
         "corroboration_count": \(corroboration),
         "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"}
        """
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(Components.Schemas.KnowledgeEntity.self, from: Data(json.utf8))
    }

    private func neighbourhood() throws -> Components.Schemas.NeighborhoodResponse {
        let json = """
        {"focus_entity_id": "a", "focus_canonical_name": "A", "focus_entity_type": "person",
         "neighbors": [
          {"id": "p", "canonical_name": "P", "entity_type": "person", "hop": 1},
          {"id": "e", "canonical_name": "E", "entity_type": "event", "hop": 1},
          {"id": "k", "canonical_name": "K", "entity_type": "concept", "hop": 1}],
         "edges": [], "truncated": false}
        """
        return try JSONDecoder().decode(Components.Schemas.NeighborhoodResponse.self, from: Data(json.utf8))
    }

    @Test func defaultsAreNamesNotEventsOrKeywords() {
        #expect(GraphKind.decode(nil) == [.people, .organisations, .places])
    }

    @Test func aChoiceRoundTripsAndNoneChosenIsEmpty() {
        let chosen: Set<GraphKind> = [.events, .keywords]
        #expect(GraphKind.decode(GraphKind.encode(chosen)) == chosen)
        #expect(GraphKind.decode("").isEmpty)
    }

    @Test func theGraphDrawsOnlyTheChosenKinds() throws {
        let sim = GraphSimulation()
        sim.rebuild(from: try neighbourhood(), shownKinds: GraphKind.defaults)
        #expect(sim.nodes.map(\.id).sorted() == ["a", "p"])
        sim.rebuild(from: try neighbourhood(), shownKinds: [.events, .keywords])
        #expect(sim.nodes.map(\.id).sorted() == ["a", "e", "k"])
    }

    @Test func firstFocusIsTheMostCorroboratedPersonNotTheFirstEntity() throws {
        let list = [
            try entity("paris", "location", corroboration: 9),
            try entity("minor", "person", corroboration: 1),
            try entity("major", "person", corroboration: 5),
        ]
        #expect(GraphKind.firstFocus(among: list, shown: GraphKind.defaults) == "major")
    }

    @Test func firstFocusFallsBackToTheMostConnectedShownName() throws {
        let list = [
            try entity("battle", "event", corroboration: 9),
            try entity("rome", "location", corroboration: 2),
            try entity("paris", "location", corroboration: 4),
        ]
        #expect(GraphKind.firstFocus(among: list, shown: GraphKind.defaults) == "paris")
    }
}
