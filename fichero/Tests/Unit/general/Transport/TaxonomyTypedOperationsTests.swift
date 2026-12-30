//
//  TaxonomyTypedOperationsTests.swift
//  FicheroTests
//
//  spec: version-and-contract-integrity -- contract.taxonomy-service-uses-typed-operations.
//  The taxonomy service calls generated operations and returns the generated type; each write
//  route is round-tripped over a recording transport.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import XCTest

@MainActor
final class TaxonomyTypedOperationsTests: XCTestCase {
    private let taxonomyAnswer = #"{"entity_id":"e1","kinds":["person"],"memberships":[],"audit_id":"a1"}"#

    private func only(_ method: String, _ path: String) throws -> RecordedRequest {
        let matches = TypedOperationsURLProtocol.recorded().filter { $0.method == method && $0.path == path }
        XCTAssertEqual(matches.count, 1, "recorded: \(TypedOperationsURLProtocol.recorded().map(\.path))")
        return try XCTUnwrap(matches.first)
    }

    func testTheTreeReadsIntoIndentedRowsWithoutReencoding() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/taxonomy/trees/thing_category", body: """
            {"tree":"thing_category","categories":[
              {"key":"b","label":"B","parent_key":"a","retired":false,"own":1,"beneath":0,"proposed":0},
              {"key":"a","label":"A","parent_key":null,"retired":false,"own":0,"beneath":1,"proposed":2}]}
            """)
        ])
        let rows = try await service.taxonomyRows(tree: "thing_category")
        XCTAssertEqual(rows.map(\.key), ["a", "b"])
        XCTAssertEqual(rows.map(\.depth), [0, 1])
        XCTAssertEqual(rows[0].proposed, 2)
    }

    func testTheKindsAndStarterTreesReturnTheGeneratedLists() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/taxonomy/kinds", body: #"{"kinds":[{"kind":"person","stored_as":null}]}"#),
            TypedStub("/api/taxonomy/starter-trees", body: """
            {"trees":[{"id":"t1","tree":"thing_category","title":{"en":"Things"},"categories":3}]}
            """)
        ])
        let kinds = try await service.taxonomyKinds()
        XCTAssertEqual(kinds.kinds.map(\.kind), ["person"])
        let trees = try await service.starterTrees()
        XCTAssertEqual(trees.trees.map(\.id), ["t1"])
    }

    func testImportStarterTreePostsTheLanguageAndReturnsTheImport() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/taxonomy/starter-trees/t1/import", body: #"{"created":["a","b"],"audit_ids":["u1"]}"#)
        ])
        let imported = try await service.importStarterTree("t1", language: "es", undo: nil, steps: nil)
        XCTAssertEqual(imported.created, ["a", "b"])
        let sent = try only("POST", "/api/taxonomy/starter-trees/t1/import")
        XCTAssertTrue(sent.query.contains("lang=es"), sent.query)
    }

    func testProposeMembershipPostsTheCategoryAndReturnsTheTaxonomy() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/taxonomy/entities/e1/memberships", body: taxonomyAnswer)
        ])
        let result = try await service.proposeMembership(entityId: "e1", categoryKey: "k", undo: nil, steps: nil)
        XCTAssertEqual(result.auditId, "a1")
        let sent = try only("POST", "/api/taxonomy/entities/e1/memberships")
        XCTAssertEqual(sent.body?["category_key"] as? String, "k")
    }

    func testDecideMembershipPostsTheDecision() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/taxonomy/entities/e1/memberships/decision", body: taxonomyAnswer)
        ])
        let result = try await service.decideMembership(
            entityId: "e1", categoryKey: "k", accept: true, undo: nil, steps: nil)
        XCTAssertEqual(result.entityId, "e1")
        let sent = try only("POST", "/api/taxonomy/entities/e1/memberships/decision")
        XCTAssertEqual(sent.body?["category_key"] as? String, "k")
        XCTAssertEqual(sent.body?["accept"] as? Bool, true)
    }

    func testDecideCategoryPostsTheDecisionAndReturnsWhatWasDecided() async throws {
        let service = makeTypedOperationsService([
            TypedStub("/api/taxonomy/category-decision", body: #"{"decided":["x"],"audit_ids":["u1","u2"]}"#)
        ])
        let result = try await service.decideCategory("k", accept: false, undo: nil, steps: nil)
        XCTAssertEqual(result.decided, ["x"])
        let sent = try only("POST", "/api/taxonomy/category-decision")
        XCTAssertEqual(sent.body?["accept"] as? Bool, false)
    }

    func testSetKindsPutsTheKindsAndReturnsTheTaxonomy() async throws {
        let service = makeTypedOperationsService([TypedStub("/api/taxonomy/entities/e1/kinds", body: taxonomyAnswer)])
        let kinds = try JSONDecoder().decode(
            Components.Schemas.KindsBody.self, from: Data(#"{"kinds":["person","place"]}"#.utf8))
        let result = try await service.setKinds(entityId: "e1", kinds: kinds, undo: nil, steps: nil)
        XCTAssertEqual(result.auditId, "a1")
        let sent = try only("PUT", "/api/taxonomy/entities/e1/kinds")
        XCTAssertEqual(sent.body?["kinds"] as? [String], ["person", "place"])
    }

    func testARefusalThrowsRatherThanReturningAnEmptyTaxonomy() async {
        let service = makeTypedOperationsService([TypedStub("/api/taxonomy/entities/e1/kinds", status: 500)])
        let kinds = try? JSONDecoder().decode(Components.Schemas.KindsBody.self, from: Data(#"{"kinds":[]}"#.utf8))
        do {
            _ = try await service.setKinds(entityId: "e1", kinds: XCTUnwrap(kinds), undo: nil, steps: nil)
            XCTFail("a 500 must throw")
        } catch {
            XCTAssertNotNil(error)
        }
    }
}
