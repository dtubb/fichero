//
//  BibliographyTypedOperationsTests.swift
//  FicheroTests
//
//  spec: version-and-contract-integrity -- contract.bibliography-service-uses-typed-operations.
//  The bibliography service calls generated operations and returns the generated type (or the
//  engine's plain text for a .bib export); each write route is round-tripped over a recording
//  transport.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import XCTest

@MainActor
final class BibliographyTypedOperationsTests: XCTestCase {
    private let sourceAnswer = """
    {"id":"s1","title":"T","file_path":"/a.pdf","document_type":"source","metadata":{}}
    """

    private func only(_ method: String, _ path: String) throws -> RecordedRequest {
        let matches = TypedOperationsURLProtocol.recorded().filter { $0.method == method && $0.path == path }
        XCTAssertEqual(matches.count, 1, "recorded: \(TypedOperationsURLProtocol.recorded().map(\.path))")
        return try XCTUnwrap(matches.first)
    }

    func testExportBibliographyBibPostsTheIdsAndReturnsTheText() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/bibliography/export.bib", body: "@book{a}", contentType: "text/plain")
        ])
        let bib = try await service.exportBibliographyBib(documentIds: ["d1", "d2"])
        XCTAssertEqual(bib, "@book{a}")
        let sent = try only("POST", "/api/bibliography/export.bib")
        XCTAssertEqual(sent.body?["document_ids"] as? [String], ["d1", "d2"])
    }

    func testImportBibliographyPostsTheTextAndReturnsTheEntries() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/bibliography/import", body: #"{"count":1,"entries":[{"title":"T"}]}"#)
        ])
        let result = try await service.importBibliography(text: "@book{a}", format: "bibtex")
        XCTAssertEqual(result.count, 1)
        let sent = try only("POST", "/api/bibliography/import")
        XCTAssertEqual(sent.body?["text"] as? String, "@book{a}")
        XCTAssertEqual(sent.body?["format"] as? String, "bibtex")
    }

    func testResolveBibliographyPostsTheIdentifiersAndTheDocumentQuery() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/bibliography/resolve", body: #"{"document_id":"d1","metadata":{}}"#)
        ])
        let result = try await service.resolveBibliography(doi: "10.1/x", isbn: nil, documentId: "d1")
        XCTAssertEqual(result.documentId, "d1")
        let sent = try only("POST", "/api/bibliography/resolve")
        XCTAssertEqual(sent.body?["doi"] as? String, "10.1/x")
        XCTAssertTrue(sent.query.contains("document_id=d1"), sent.query)
    }

    func testPatchReferenceSendsThePatchAndReturnsTheReference() async throws {
        let service = makeTypedOperationsService([TypedStub("/api/references/r1", body: #"{"id":"r1","title":"New"}"#)])
        let updated = try await service.patchReference("r1", patch: .init(title: "New", year: 1843))
        XCTAssertEqual(updated.title, "New")
        let sent = try only("PATCH", "/api/references/r1")
        XCTAssertEqual(sent.body?["title"] as? String, "New")
        XCTAssertEqual(sent.body?["year"] as? Int, 1843)
    }

    func testDeleteReferenceSendsADeleteAndReturnsTheStatus() async throws {
        let service = makeTypedOperationsService([TypedStub("/api/references/r1", body: #"{"status":"deleted"}"#)])
        let deleted = try await service.deleteReference("r1")
        XCTAssertEqual(deleted.status, "deleted")
        _ = try only("DELETE", "/api/references/r1")
    }

    func testUpsertSourcePostsTheRequestAndReturnsTheSource() async throws {
        let service = makeTypedOperationsService([TypedStub("/api/sources", method: "POST", body: sourceAnswer)])
        let source = try await service.upsertSource(.init(title: "T", filePath: "/a.pdf"))
        XCTAssertEqual(source.id, "s1")
        let sent = try only("POST", "/api/sources")
        XCTAssertEqual(sent.body?["file_path"] as? String, "/a.pdf")
    }

    func testUpdateSourcePutsTheRequestAndReturnsTheSource() async throws {
        let service = makeTypedOperationsService([TypedStub("/api/sources/s1", body: sourceAnswer)])
        let source = try await service.updateSource("s1", .init(title: "T2", filePath: "/b.pdf"))
        XCTAssertEqual(source.title, "T")
        let sent = try only("PUT", "/api/sources/s1")
        XCTAssertEqual(sent.body?["title"] as? String, "T2")
    }

    func testDeleteSourceSendsADelete() async throws {
        let service = makeTypedOperationsService([TypedStub("/api/sources/s1", status: 204, body: "")])
        try await service.deleteSource("s1")
        _ = try only("DELETE", "/api/sources/s1")
    }

    func testTheReadsReturnTheGeneratedTypes() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/references/r1", body: #"{"reference":{"id":"r1"},"provenance":[]}"#),
            TypedStub("/api/references", body: #"{"items":[{"id":"r1"}],"count":1}"#),
            TypedStub("/api/sources", body: #"{"items":[],"count":0}"#),
            TypedStub("/api/citations/document/d1.bib", body: "@book{a}", contentType: "text/plain"),
            TypedStub("/api/citations/document/d1", body: #"{"style":"bibtex","text":"x"}"#),
            TypedStub("/api/citations/export", body: "@book{a}", contentType: "text/plain")
        ])
        let one = try await service.getReference("r1")
        XCTAssertEqual(one.reference.id, "r1")
        let list = try await service.listReferences(limit: 5, offset: 10)
        XCTAssertEqual(list.count, 1)
        let sources = try await service.listSources()
        XCTAssertEqual(sources.count, 0)
        let rendered = try await service.renderDocumentCitation(documentId: "d1")
        XCTAssertEqual(rendered.text, "x")
        let bib = try await service.documentBibtexCitation(documentId: "d1")
        XCTAssertEqual(bib, "@book{a}")
        let exported = try await service.exportCitationsBibtex(documentIds: ["d1", "d2"])
        XCTAssertEqual(exported, "@book{a}")
    }

    func testARefusalThrowsRatherThanReturningAnEmptyReference() async {
        let service = makeTypedOperationsService([TypedStub("/api/references/r1", status: 500)])
        do {
            _ = try await service.patchReference("r1", patch: .init(title: "x"))
            XCTFail("a 500 must throw")
        } catch {
            XCTAssertNotNil(error)
        }
    }
}
