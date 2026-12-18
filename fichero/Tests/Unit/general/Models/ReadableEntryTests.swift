@testable import Fichero
import Foundation
import Testing

/// #4852 — the engine's readable paragraph, drawn in the entity inspector with a citation per statement.
struct ReadableEntryTests {
    private let json = """
    {"entity_id":"e1","paragraph":"Ana sold the mine. She died in 1790.",
     "sentences":[
       {"text":"Ana sold the mine.","start":0,"end":18,"claim_ids":["aa11","bb22"],"role":"subject"},
       {"text":"She died in 1790.","start":19,"end":36,"claim_ids":["cc33"],"role":"subject"}
     ],"also_mentioned_in":[]}
    """

    private func decoded() throws -> ReadableEntry {
        try ReadableEntry.decode(Data(json.utf8))
    }

    @Test("decodes the engine's shape: sentences with their claim ids")
    func decodes() throws {
        let entry = try decoded()
        #expect(entry.entityId == "e1")
        #expect(entry.sentences.map(\.text) == ["Ana sold the mine.", "She died in 1790."])
        #expect(entry.citedClaimIds == ["aa11", "bb22", "cc33"])
    }

    @Test("every statement behind a sentence gets its own numbered citation, numbered across the paragraph")
    func citationsAreNumberedAcrossTheParagraph() throws {
        let text = String(try decoded().attributed.characters)
        #expect(text == "Ana sold the mine.[1][2] She died in 1790.[3]")
    }

    @Test("a citation links to its statement and nothing else is linked")
    func citationLinks() throws {
        let prose = try decoded().attributed
        let links = prose.runs.compactMap(\.link)
        #expect(links.compactMap(ReadableEntry.claimId(fromCitation:)) == ["aa11", "bb22", "cc33"])
        let linkedText = prose.runs.filter { $0.link != nil }.map { String(prose[$0.range].characters) }
        #expect(linkedText == ["[1]", "[2]", "[3]"])
    }

    @Test("a sentence with no statement behind it stays plain text")
    func sentenceWithoutStatementIsPlain() throws {
        let entry = ReadableEntry(
            entityId: "e1", paragraph: "Ana lived.", sentences: [.init(text: "Ana lived.", claimIds: [])]
        )
        #expect(String(entry.attributed.characters) == "Ana lived.")
        #expect(entry.attributed.runs.allSatisfy { $0.link == nil })
    }

    @Test("a link that is not a citation names no statement")
    func foreignLinkIsNotACitation() throws {
        let url = try #require(URL(string: "https://example.org/x"))
        #expect(ReadableEntry.claimId(fromCitation: url) == nil)
    }
}
