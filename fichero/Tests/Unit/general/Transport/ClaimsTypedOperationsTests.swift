//
//  ClaimsTypedOperationsTests.swift
//  FicheroTests
//
//  spec: version-and-contract-integrity -- contract.claims-service-uses-typed-operations.
//  The claims service's first 18 routes go through generated operations and return the generated
//  type; each write route is round-tripped over a recording transport.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import XCTest

@MainActor
final class ClaimsTypedOperationsTests: XCTestCase {
    private func only(_ method: String, _ path: String) throws -> RecordedRequest {
        let matches = TypedOperationsURLProtocol.recorded().filter { $0.method == method && $0.path == path }
        XCTAssertEqual(matches.count, 1, "recorded: \(TypedOperationsURLProtocol.recorded().map(\.path))")
        return try XCTUnwrap(matches.first)
    }

    func testUpdateClaimLinkPatchesTheRequestAndReturnsTheLink() async throws {
        let service = makeTypedOperationsService([
            TypedStub(
                "/api/claim-links/l1",
                body: #"{"claim_id":"c1","related_claim_id":"c2","relation_type":"supports"}"#
            )
        ])
        let link = try await service.updateClaimLink("l1", patch: .init(relationType: .contradicts, evidence: "p. 4"))
        XCTAssertEqual(link.claimId, "c1")
        let sent = try only("PATCH", "/api/claim-links/l1")
        XCTAssertEqual(sent.body?["relation_type"] as? String, "contradicts")
        XCTAssertEqual(sent.body?["evidence"] as? String, "p. 4")
    }

    func testDeleteClaimLinkReturnsTheDeletedResponse() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/claim-links/l1", body: #"{"success":true,"link_id":"l1","operation":"delete"}"#)
        ])
        let deleted = try await service.deleteClaimLink("l1")
        XCTAssertEqual(deleted.linkId, "l1")
        _ = try only("DELETE", "/api/claim-links/l1")
    }

    func testAssignClaimTimePeriodPostsTheRequestAndReturnsTheCounts() async throws {
        let service = makeTypedOperationsService([
            TypedStub(
                "/api/claims/assign-time-period",
                body: #"{"matched_count":3,"updated_count":2,"skipped_existing_count":1}"#
            )
        ])
        let result = try await service.assignClaimTimePeriod(.init(sourceDocumentId: "d1", timeStart: "1702"))
        XCTAssertEqual(result.updatedCount, 2)
        let sent = try only("POST", "/api/claims/assign-time-period")
        XCTAssertEqual(sent.body?["source_document_id"] as? String, "d1")
        XCTAssertEqual(sent.body?["time_start"] as? String, "1702")
    }

    func testResolveClaimSourcePostsTheClaimIdAndReturnsTheSource() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/claims/resolve-source", body: #"{"claim_id":"c1","source_document_id":"d9"}"#)
        ])
        let source = try await service.resolveClaimSource(claimId: "c1")
        XCTAssertEqual(source.sourceDocumentId, "d9")
        XCTAssertEqual(try only("POST", "/api/claims/resolve-source").body?["claim_id"] as? String, "c1")
    }

    func testCreateClassificationPostsTheRequestAndReturnsTheValue() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/classifications", method: "POST",
                      body: #"{"dimension":"claim_type","key":"k","label":"L"}"#)
        ])
        let value = try await service.createClassification(.init(dimension: .claimType, key: "k", label: "L"))
        XCTAssertEqual(value.key, "k")
        let sent = try only("POST", "/api/classifications")
        XCTAssertEqual(sent.body?["dimension"] as? String, "claim_type")
        XCTAssertEqual(sent.body?["label"] as? String, "L")
    }

    func testPatchClassificationPatchesTheRequestAndReturnsTheValue() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/classifications/v1", body: #"{"dimension":"claim_type","key":"k","label":"New"}"#)
        ])
        let value = try await service.patchClassification("v1", patch: .init(label: "New"))
        XCTAssertEqual(value.label, "New")
        XCTAssertEqual(try only("PATCH", "/api/classifications/v1").body?["label"] as? String, "New")
    }

    func testDeleteClassificationSendsADelete() async throws {
        let service = makeTypedOperationsService([TypedStub("/api/classifications/v1", status: 204, body: "")])
        try await service.deleteClassification("v1")
        _ = try only("DELETE", "/api/classifications/v1")
    }

    func testAQueueReadsLimitAndOffsetAndReturnsTheQueue() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/claims/queues/curated",
                      body: #"{"queue":"curated","claims":[],"total":0,"limit":20,"offset":40}"#)
        ])
        let queue = try await service.curatedClaimsQueue(limit: 20, offset: 40)
        XCTAssertEqual(queue.offset, 40)
        let sent = try only("GET", "/api/claims/queues/curated")
        XCTAssertTrue(sent.query.contains("limit=20") && sent.query.contains("offset=40"), sent.query)
    }

    func testAServerRefusalThrowsRatherThanReturningAnEmptyValue() async {
        let service = makeTypedOperationsService([TypedStub("/api/claim-links/l1", status: 500)])
        do {
            _ = try await service.getClaimLink("l1")
            XCTFail("a 500 must throw")
        } catch {
            XCTAssertNotNil(error)
        }
    }
}
