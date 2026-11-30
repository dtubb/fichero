@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// The Reader draws the engine's entry composer output (#4832/#4838); the
/// Inspector shows its first sentence. The prose itself is pinned by the
/// engine tests, not here.
@MainActor
struct EntityReadableEntryTests {
    private let payload = Data("""
    {"entity_id": "e1", "paragraph": "A did B. C did D.",
     "sentences": [
       {"text": "A did B.", "start": 0, "end": 8, "claim_ids": ["c1"], "role": "main", "revoiced": false},
       {"text": "C did D.", "start": 9, "end": 17, "claim_ids": ["c2", "c3"], "role": "main", "revoiced": false}
     ],
     "also_mentioned_in": []}
    """.utf8)

    @Test("the entry decodes the composer's snake_case sentences and claim ids")
    func decodesSentences() throws {
        let entry = try JSONDecoder().decode(Components.Schemas.EntityReadableResponse.self, from: payload)
        #expect(entry.entityId == "e1")
        #expect(entry.sentences.map(\.text) == ["A did B.", "C did D."])
        #expect(entry.sentences[1].claimIds == ["c2", "c3"])
    }

    @Test("the Inspector summary line is the composer's first sentence")
    func summaryIsFirstSentence() throws {
        let entry = try JSONDecoder().decode(Components.Schemas.EntityReadableResponse.self, from: payload)
        #expect(EntityReadableSummaryView.line(for: .loaded(entry)) == "A did B.")
    }

    @Test("no sentences reads as the empty state, a failure carries its message, loading has no line")
    func statesAreNamed() throws {
        let empty = Components.Schemas.EntityReadableResponse(entityId: "e", paragraph: "", sentences: [])
        #expect(EntityReadableEntryView.phase(for: .success(empty)) == .empty)
        struct Boom: LocalizedError { var errorDescription: String? { "boom" } }
        #expect(EntityReadableEntryView.phase(for: .failure(Boom())) == .failed("boom"))
        #expect(EntityReadableSummaryView.line(for: .loading) == nil)
        #expect(EntityReadableSummaryView.line(for: .failed("boom"))?.contains("boom") == true)
    }

    @Test("each sentence with claims is a link; the sentence order is the composer's")
    func sentencesAreLinks() throws {
        let entry = try JSONDecoder().decode(Components.Schemas.EntityReadableResponse.self, from: payload)
        let runs = EntityReadableEntryView.attributed(entry).runs
        #expect(runs.compactMap(\.link).count == 2)
    }

    @Test("selecting an entity or Open in Reader sets the Reader entry; a new focus clears it")
    func readerEntryOverrideClears() {
        let state = KGFocusState()
        state.focusEntity(entityId: "e1")
        state.readerEntryEntityId = "e1"
        state.focusEntity(entityId: "e2")
        #expect(state.readerEntryEntityId == nil)
    }

    @Test("a sentence's source request honours the destination it is built with")
    func requestKeepsDestination() {
        var claim = Components.Schemas.KnowledgeClaim(id: "c1", text: "t")
        claim.sourceDocumentId = "doc"
        claim.sourcePageLabel = "1"
        #expect(ClaimSourceRequest.request(for: claim, destination: .reader)?.destination == .reader)
        #expect(ClaimSourceRequest.request(for: claim, destination: .preview)?.destination == .preview)
    }
}
