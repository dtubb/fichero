@testable import Fichero
import Foundation
import Testing

@Suite("DocumentSource")
struct DocumentSourceTests {

    @Test("source identity and relevance survive a Codable round trip")
    func codingRoundTrip() throws {
        let source = DocumentSource(
            id: "source-1",
            documentId: "document-1",
            documentName: "Letter.pdf",
            excerpt: "A relevant passage.",
            relevanceScore: 0.92
        )

        let decoded = try JSONDecoder().decode(DocumentSource.self, from: JSONEncoder().encode(source))

        #expect(decoded == source)
        #expect(decoded.id == "source-1")
        #expect(decoded.documentId == "document-1")
        #expect(decoded.relevanceScore == 0.92)
    }
}

@Suite("DocumentSource citation request")
struct DocumentSourceRequestTests {

    @Test("a statement source builds the request a claim row builds")
    func statementMatchesClaimRow() throws {
        let source = DocumentSource(
            id: "claim-1", documentId: "doc-1", documentName: "Ledger", excerpt: "Ada served.",
            relevanceScore: 0.9, kind: "statement", claimId: "claim-1", pageLabel: "iv", charStart: 4, charEnd: 20
        )
        let fromSource = try #require(ClaimSourceRequest.request(for: source))
        let fromRow = try #require(ClaimSourceRequest.request(
            claimId: "claim-1", claimText: "Ada served.", sourceDocumentId: "doc-1",
            pageLabel: "iv", charStart: 4, charEnd: 20, destination: .reader
        ))
        #expect(fromSource == fromRow)
    }

    @Test("a page source opens its page and span without a claim id")
    func pageSourceHasNoClaim() throws {
        let source = DocumentSource(
            id: "doc-1", documentId: "doc-1", documentName: "Ledger", excerpt: "x",
            relevanceScore: 0.5, kind: "page", pageLabel: "2", charStart: 0, charEnd: 9
        )
        let request = try #require(ClaimSourceRequest.request(for: source))
        #expect(request.claimId == nil)
        #expect(request.pageLabel == "2")
        #expect(request.charEnd == 9)
    }
}
