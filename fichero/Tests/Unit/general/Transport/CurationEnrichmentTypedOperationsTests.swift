//
//  CurationEnrichmentTypedOperationsTests.swift
//
//  contract.curation-enrichment-use-typed-operations: the entity-curation and
//  enrichment services call generated operations and return the generated
//  types. One round trip per converted write route: the typed body reaches the
//  wire with the contract's field names, and the stubbed engine answer comes
//  back as the generated type, not as `Data`.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import XCTest

@MainActor
final class CurationEnrichmentTypedOperationsTests: XCTestCase {
    private struct Sent {
        let path: String
        let method: String
        let query: String
        let body: Data
    }

    private static let auditJSON = #"{"id":"audit-9","operation_type":"authority_link","source_entity_ids":[],"#
        + #""target_entity_id":"ent-1","alias_changes":{},"reversal_id":null,"created_by":"user","#
        + #""created_at":"2026-12-30T10:00:00Z"}"#

    private final class RecordingURLProtocol: URLProtocol {
        private static let lock = NSLock()
        nonisolated(unsafe) private static var answers: [String: String] = [:]
        nonisolated(unsafe) private static var seen: [Sent] = []

        static func reset(_ answers: [String: String]) {
            lock.lock()
            self.answers = answers
            seen = []
            lock.unlock()
        }

        static func last(_ fragment: String) -> Sent? {
            lock.lock()
            defer { lock.unlock() }
            return seen.last { $0.path.contains(fragment) }
        }

        // swiftlint:disable:next static_over_final_class
        override class func canInit(with request: URLRequest) -> Bool {
            request.url?.host == "127.0.0.1" && request.url?.path.hasPrefix("/api/") == true
        }

        // swiftlint:disable:next static_over_final_class
        override class func canonicalRequest(for request: URLRequest) -> URLRequest {
            request
        }

        override func startLoading() {
            var body = request.httpBody ?? Data()
            if body.isEmpty, let stream = request.httpBodyStream {
                stream.open()
                var buffer = [UInt8](repeating: 0, count: 4096)
                while stream.hasBytesAvailable {
                    let count = stream.read(&buffer, maxLength: buffer.count)
                    if count <= 0 { break }
                    body.append(buffer, count: count)
                }
                stream.close()
            }
            let path = request.url?.path ?? ""
            Self.lock.lock()
            Self.seen.append(Sent(
                path: path, method: request.httpMethod ?? "GET", query: request.url?.query ?? "", body: body
            ))
            let answer = Self.answers.first { path.contains($0.key) }?.value ?? "{}"
            Self.lock.unlock()
            let response = HTTPURLResponse(
                url: request.url!, statusCode: 200, httpVersion: "HTTP/1.1",
                headerFields: ["Content-Type": "application/json"]
            )!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: Data(answer.utf8))
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    override func setUp() async throws {
        try await super.setUp()
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        RecordingURLProtocol.reset([:])
    }

    private func makeService(_ answers: [String: String]) -> EntityService {
        RecordingURLProtocol.reset(answers)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [RecordingURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/curation-enrichment-typed.fichero",
            session: URLSession(configuration: configuration)
        )
        return EntityService(ficheroClient: client)
    }

    private func sentJSON(
        _ fragment: String, file: StaticString = #filePath, line: UInt = #line
    ) throws -> [String: Any] {
        let request = try XCTUnwrap(RecordingURLProtocol.last(fragment), file: file, line: line)
        XCTAssertEqual(request.method, "POST", file: file, line: line)
        return try XCTUnwrap(
            JSONSerialization.jsonObject(with: request.body) as? [String: Any], file: file, line: line
        )
    }

    func testAuthorityRefreshRoundTripsTheGeneratedEnvelope() async throws {
        let service = makeService([
            "/authority/refresh": #"{"items":[{"authority":"wikidata","authority_id":"Q42","label":"D"}],"count":1}"#
        ])
        let envelope: Components.Schemas.KGGraphListResponse = try await service.refreshAuthoritySnapshots(
            query: "Douglas Adams", limit: 5, authorities: ["wikidata", "viaf"]
        )
        XCTAssertEqual(envelope.count, 1)
        XCTAssertEqual(envelope.items.count, 1)
        let sent = try sentJSON("/authority/refresh")
        XCTAssertEqual(sent["query"] as? String, "Douglas Adams")
        XCTAssertEqual(sent["limit"] as? Int, 5)
        XCTAssertEqual(sent["authorities"] as? [String], ["wikidata", "viaf"])
    }

    func testAuthorityLinkRoundTripsTheGeneratedAuditRecord() async throws {
        let service = makeService([
            "/authority/link": Self.auditJSON
        ])
        let audit: Components.Schemas.EntityAuditResponse = try await service.linkAuthority(
            entityId: "ent-1", authority: "wikidata", authorityId: "Q42"
        )
        XCTAssertEqual(audit.id, "audit-9")
        XCTAssertEqual(audit.targetEntityId, "ent-1")
        let sent = try sentJSON("/authority/link")
        XCTAssertEqual(sent["entity_id"] as? String, "ent-1")
        XCTAssertEqual(sent["authority"] as? String, "wikidata")
        XCTAssertEqual(sent["authority_id"] as? String, "Q42")
    }

    func testAuthorityLinkRefusesAnUnknownAuthorityBeforeSending() async {
        let service = makeService([:])
        do {
            _ = try await service.linkAuthority(entityId: "ent-1", authority: "nowhere", authorityId: "X1")
            XCTFail("an authority outside the contract must throw")
        } catch {
            XCTAssertNil(RecordingURLProtocol.last("/authority/link"))
        }
    }

    func testEnrichPreviewRoundTripsTheGeneratedResponse() async throws {
        let service = makeService([
            "/enrich/preview": #"{"entity_id":"ent-1","qid":"Q42","endpoint":"wikidata","#
                + #""subject_label":"Douglas Adams","statements":[{"property_id":"P569","#
                + #""property_label":"date of birth","value_label":"1952","statement_id":"s1"}]}"#
        ])
        let preview: Components.Schemas.EnrichPreviewResponse = try await service.enrichPreview(
            entityId: "ent-1", qid: "Q42"
        )
        XCTAssertEqual(preview.subjectLabel, "Douglas Adams")
        XCTAssertEqual(preview.statements.map(\.statementId), ["s1"])
        let sent = try sentJSON("/enrich/preview")
        XCTAssertEqual(sent["entity_id"] as? String, "ent-1")
        XCTAssertEqual(sent["qid"] as? String, "Q42")
    }

    func testEnrichImportRoundTripsTheGeneratedResponse() async throws {
        let service = makeService([
            "/enrich/import": #"{"entity_id":"ent-1","imported":1,"claim_ids":["c1"]}"#
        ])
        let result: Components.Schemas.EnrichImportResponse = try await service.enrichImport(
            entityId: "ent-1", qid: "Q42",
            statements: [.init(propertyId: "P569", propertyLabel: "date of birth", valueLabel: "1952")]
        )
        XCTAssertEqual(result.imported, 1)
        XCTAssertEqual(result.claimIds, ["c1"])
        let sent = try sentJSON("/enrich/import")
        XCTAssertEqual(sent["qid"] as? String, "Q42")
        let statements = try XCTUnwrap(sent["statements"] as? [[String: Any]])
        XCTAssertEqual(statements.first?["property_id"] as? String, "P569")
    }

    func testCandidatePairsRoundTripTheGeneratedEnvelopeWithTheScopeOnTheWire() async throws {
        let service = makeService(["/entity-curation/candidates": #"{"items":[],"count":0}"#])
        let envelope: Components.Schemas.KGGraphListResponse = try await service.reconciliationCandidates(
            scope: "folder", folderId: "f1"
        )
        XCTAssertEqual(envelope.count, 0)
        let request = try XCTUnwrap(RecordingURLProtocol.last("/entity-curation/candidates"))
        XCTAssertEqual(request.method, "GET")
        XCTAssertTrue(request.query.contains("scope=folder"), request.query)
        XCTAssertTrue(request.query.contains("folder_id=f1"), request.query)
    }

    func testNeitherServiceFileHoldsAnApiPathLiteral() throws {
        for name in ["EntityService+EntityCuration.swift", "EntityService+Enrichment.swift"] {
            let url = URL(fileURLWithPath: #filePath)
                .deletingLastPathComponent().deletingLastPathComponent()
                .deletingLastPathComponent().deletingLastPathComponent()
                .appendingPathComponent("fichero/Services/\(name)")
            let source = try String(contentsOf: url, encoding: .utf8)
            XCTAssertFalse(source.contains("\"/api/"), "\(name) must call generated operations, not a path literal")
            XCTAssertFalse(source.contains("endpointData"), "\(name) must not use the raw Data path")
        }
    }
}
