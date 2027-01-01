@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// spec: reader-view — `reader.graph.shows-this-documents-names`, `reader.graph.renders-for-a-fixture` (#9414, step 2).
///
/// The neighbourhood route answers for the whole library, so a name's neighbours can sit in other documents.
/// The Reader's Graph lens gives the simulation the document it is open on, and draws only the names and
/// statements that rest on that document.
struct ReaderGraphRenderTests {
    private func response(_ json: String) throws -> Components.Schemas.NeighborhoodResponse {
        try JSONDecoder().decode(Components.Schemas.NeighborhoodResponse.self, from: Data(json.utf8))
    }

    /// Ana is joined to Luis in doc-1 and to Rosa in doc-2.
    private let twoDocuments = """
    {
      "focus_entity_id": "ana",
      "focus_canonical_name": "Ana",
      "focus_entity_type": "person",
      "neighbors": [
        {"id": "luis", "canonical_name": "Luis", "entity_type": "person", "hop": 1},
        {"id": "rosa", "canonical_name": "Rosa", "entity_type": "person", "hop": 1}
      ],
      "edges": [
        {"source_id": "ana", "target_id": "luis", "target_label": "Luis", "target_is_entity": true,
         "predicate": "wrote to", "claim_id": "c1", "claim_text": "Ana wrote to Luis.", "source_document_id": "doc-1"},
        {"source_id": "ana", "target_id": "rosa", "target_label": "Rosa", "target_is_entity": true,
         "predicate": "visited", "claim_id": "c2", "claim_text": "Ana visited Rosa.", "source_document_id": "doc-2"}
      ],
      "truncated": false
    }
    """

    @Test func theLensOfOneDocumentDrawsOnlyItsOwnNamesAndStatements() throws {
        let sim = GraphSimulation()
        sim.rebuild(from: try response(twoDocuments), shownKinds: GraphKind.defaults, documentId: "doc-1")
        #expect(sim.nodes.map(\.id).sorted() == ["ana", "luis"])
        #expect(sim.edges.map(\.claimId) == ["c1"])
    }

    @Test func theOtherDocumentDrawsItsOwnSide() throws {
        let sim = GraphSimulation()
        sim.rebuild(from: try response(twoDocuments), shownKinds: GraphKind.defaults, documentId: "doc-2")
        #expect(sim.nodes.map(\.id).sorted() == ["ana", "rosa"])
        #expect(sim.edges.map(\.claimId) == ["c2"])
    }

    @Test func noDocumentDrawsTheWholeNeighbourhood() throws {
        let sim = GraphSimulation()
        sim.rebuild(from: try response(twoDocuments), shownKinds: GraphKind.defaults, documentId: nil)
        #expect(sim.nodes.map(\.id).sorted() == ["ana", "luis", "rosa"])
        #expect(sim.edges.count == 2)
    }

    @Test func theReaderPassesItsDocumentToTheLens() throws {
        let surface = try AppSource.text("Views/Reader/Knowledge/DocumentKGSurface.swift")
        #expect(surface.contains("documentId: documentId"))
        let lens = try AppSource.text("Views/Library/ViewModes/Graph/Ontology/ForceDirectedGraphView.swift")
        #expect(lens.contains("documentId: documentId"))
    }
}
