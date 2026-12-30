@testable import Fichero
import FicheroAPIClient
import XCTest

/// `ClaimStore.apply`, `ReferenceStore.apply` and `InterpretationStore.apply` read the rows an event names (`ids=`)
/// in one request and splice them; a `deleted` event removes its rows with no request (#8135,
/// `observable.kg-stores-splice-events`). `CitationStoreSpliceTests` holds the fourth store, and
/// `ClaimStoreGraphTests.testADeletedEventRemovesTheClaimFromEveryScope` the claim delete.
@MainActor
final class KGStoreEventSpliceTests: XCTestCase {
    private func claim(_ id: String, text: String) -> [String: Any] {
        ["id": id, "text": text, "source_document_id": "doc-1"]
    }

    func testAnUpdatedEventForOneClaimChangesOneRowAndMakesNoScopeFetch() async throws {
        let rows = [claim("c1", text: "one"), claim("c2", text: "two"), claim("c3", text: "three")]
        SpliceTransport.StubProtocol.reset([SpliceTransport.Stub(pathContains: "/api/claims", body: SpliceTransport.list(rows))])
        let client = SpliceTransport.client()
        let store = ClaimStore(
            entityService: EntityService(ficheroClient: client),
            kgCurationService: KGCurationService(ficheroClient: client),
            libraryPath: "/tmp/SpliceTests.fichero")
        await store.loadClaims(forDocument: "doc-1")
        XCTAssertEqual(store.claims.compactMap(\.id), ["c1", "c2", "c3"], "test setup must seed three claims")
        SpliceTransport.StubProtocol.reset([
            SpliceTransport.Stub(pathContains: "/api/claims", body: SpliceTransport.list([claim("c2", text: "changed elsewhere")]))
        ])

        store.apply(try SpliceTransport.event("claim.updated", ["claim_ids": ["c2"], "row_kind": "claim"]))
        try await SpliceTransport.settle()

        XCTAssertEqual(store.claims.compactMap(\.id), ["c1", "c2", "c3"], "the row keeps its place; none is added or removed")
        XCTAssertEqual(store.claims.map(\.text), ["one", "changed elsewhere", "three"])
        let requests = SpliceTransport.StubProtocol.recorded()
        XCTAssertEqual(requests.count, 1, "one request for the named claim")
        let query = requests.first?.url?.query ?? ""
        XCTAssertTrue(query.contains("ids=c2"), "the request names the claim: \(query)")
        XCTAssertFalse(query.contains("source_document_id"), "the document's scope is not read again: \(query)")
    }

    private func citations(_ references: [[String: Any]]) throws -> Data {
        try JSONSerialization.data(withJSONObject: ["self": ["id": "self-1"], "references": references, "links": []])
    }

    private func referenceStore() async throws -> ReferenceStore {
        SpliceTransport.StubProtocol.reset([
            SpliceTransport.Stub(pathContains: "/citations", body: try citations([["id": "r1", "title": "Old"]]))
        ])
        let store = ReferenceStore(entityService: EntityService(ficheroClient: SpliceTransport.client()))
        await store.setScope(documentId: "doc-1")
        XCTAssertEqual(store.references.compactMap(\.id), ["r1"], "test setup must seed one reference")
        return store
    }

    private func interpretation(_ id: String, text: String) -> [String: Any] {
        ["id": id, "framework_id": "fw-1", "document_id": "doc-1", "interpretation_text": text, "act": "reading"]
    }

    private func interpretationStore() async throws -> InterpretationStore {
        SpliceTransport.StubProtocol.reset([
            SpliceTransport.Stub(
                pathContains: "/hermeneutics/interpretations",
                body: SpliceTransport.list([interpretation("i1", text: "old")]))
        ])
        let store = InterpretationStore(entityService: EntityService(ficheroClient: SpliceTransport.client()))
        await store.setScope(documentId: "doc-1")
        XCTAssertEqual(store.items.compactMap(\.id), ["i1"], "test setup must seed one interpretation")
        return store
    }

    func testAnUpdatedEventSplicesTheNamedReferencesFromOneByIdsFetch() async throws {
        let store = try await referenceStore()
        SpliceTransport.StubProtocol.reset([
            SpliceTransport.Stub(
                pathContains: "/citations",
                body: try citations([["id": "r1", "title": "New"], ["id": "r2", "title": "Added"]]))
        ])

        store.apply(try SpliceTransport.event("reference.updated", ["reference_ids": ["r1", "r2"], "row_kind": "reference"]))
        try await SpliceTransport.settle()

        XCTAssertEqual(store.references.compactMap(\.id), ["r1", "r2"], "r1 keeps its place and r2 is added after it")
        XCTAssertEqual(store.references.map(\.title), ["New", "Added"])
        let requests = SpliceTransport.StubProtocol.recorded()
        XCTAssertEqual(requests.count, 1, "one ids request, no whole-bibliography re-read")
        let query = requests.first?.url?.query ?? ""
        XCTAssertTrue(query.contains("ids=r1") && query.contains("ids=r2"), "the request names both rows: \(query)")
    }

    func testADeletedEventRemovesTheNamedReferenceWithNoFetch() async throws {
        let store = try await referenceStore()
        SpliceTransport.StubProtocol.reset([])

        store.apply(try SpliceTransport.event("reference.deleted", ["reference_ids": ["r1"]]))
        try await Task.sleep(for: .milliseconds(500))

        XCTAssertTrue(store.references.isEmpty)
        XCTAssertEqual(SpliceTransport.StubProtocol.recorded().count, 0)
    }

    func testAnUpdatedEventSplicesTheNamedInterpretationsFromOneByIdsFetch() async throws {
        let store = try await interpretationStore()
        SpliceTransport.StubProtocol.reset([
            SpliceTransport.Stub(
                pathContains: "/hermeneutics/interpretations",
                body: SpliceTransport.list([interpretation("i1", text: "new"), interpretation("i2", text: "added")]))
        ])

        let payload: [String: Any] = ["interpretation_ids": ["i1", "i2"], "row_kind": "interpretation"]
        store.apply(try SpliceTransport.event("interpretation.updated", payload))
        try await SpliceTransport.settle()

        XCTAssertEqual(store.items.compactMap(\.id), ["i1", "i2"], "i1 keeps its place and i2 is added after it")
        XCTAssertEqual(store.items.map(\.interpretationText), ["new", "added"])
        let requests = SpliceTransport.StubProtocol.recorded()
        XCTAssertEqual(requests.count, 1, "one ids request, no whole-list re-read")
        let query = requests.first?.url?.query ?? ""
        XCTAssertTrue(query.contains("ids=i1") && query.contains("ids=i2"), "the request names both rows: \(query)")
    }

    func testADeletedEventRemovesTheNamedInterpretationWithNoFetch() async throws {
        let store = try await interpretationStore()
        SpliceTransport.StubProtocol.reset([])

        store.apply(try SpliceTransport.event("interpretation.deleted", ["interpretation_ids": ["i1"]]))
        try await Task.sleep(for: .milliseconds(500))

        XCTAssertTrue(store.items.isEmpty)
        XCTAssertEqual(SpliceTransport.StubProtocol.recorded().count, 0)
    }

    /// #8806: a curation rule is not a claim row. Its `claim.updated` event carries rule ids and no `claim_ids`, so the
    /// store bumps its token and neither changes a row nor makes a request (Decisions, 2026-12-27).
    func testACurationRuleEventBumpsTheTokenAndFetchesNothing() async throws {
        let rows = [claim("c1", text: "one"), claim("c2", text: "two")]
        SpliceTransport.StubProtocol.reset([SpliceTransport.Stub(pathContains: "/api/claims", body: SpliceTransport.list(rows))])
        let client = SpliceTransport.client()
        let store = ClaimStore(
            entityService: EntityService(ficheroClient: client),
            kgCurationService: KGCurationService(ficheroClient: client),
            libraryPath: "/tmp/SpliceTests.fichero")
        await store.loadClaims(forDocument: "doc-1")
        XCTAssertEqual(store.claims.compactMap(\.id), ["c1", "c2"], "test setup must seed two claims")
        SpliceTransport.StubProtocol.reset([SpliceTransport.Stub(pathContains: "/api/claims", body: SpliceTransport.list([]))])
        let token = store.changeToken

        store.apply(try SpliceTransport.event("claim.updated", ["target_ids": ["rule-1", "rule-2"], "row_kind": "claim"]))
        try await Task.sleep(for: .milliseconds(400))

        XCTAssertEqual(store.changeToken, token + 1, "the token moves so a pane can refresh")
        XCTAssertEqual(store.claims.compactMap(\.id), ["c1", "c2"], "no row changes")
        XCTAssertEqual(store.claims.map(\.text), ["one", "two"])
        XCTAssertEqual(SpliceTransport.StubProtocol.recorded().count, 0, "no request is made")
    }
}
