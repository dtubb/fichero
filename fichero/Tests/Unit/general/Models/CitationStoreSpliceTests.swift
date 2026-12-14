@testable import Fichero
import FicheroAPIClient
import XCTest

/// `CitationStore.apply` fetches the citations an event names (`ids=`) from the three lists and splices them (#7235).
@MainActor
final class CitationStoreSpliceTests: XCTestCase {
    private func store() async -> CitationStore {
        SpliceTransport.StubProtocol.reset([])
        let store = CitationStore(entityService: EntityService(ficheroClient: SpliceTransport.client()))
        await store.setScope(documentId: "doc-1", force: true)
        SpliceTransport.StubProtocol.reset([])
        return store
    }

    private func citation(_ id: String, source: String, target: String) -> [String: Any] {
        ["id": id, "source_document_id": source, "target_document_id": target, "target_citation_text": "x"]
    }

    func testACreatedEventFetchesTheNamedCitationsByIdAndSplicesThem() async throws {
        let store = await store()
        SpliceTransport.StubProtocol.reset([
            SpliceTransport.Stub(pathContains: "/inbound", body: SpliceTransport.list([citation("c1", source: "other", target: "doc-1")])),
            SpliceTransport.Stub(pathContains: "/outbound", body: SpliceTransport.list([]))
        ])

        let payload: [String: Any] = ["citation_ids": ["c1"], "document_ids": ["doc-1"], "row_kind": "citation"]
        store.apply(try SpliceTransport.event("citation.created", payload))
        try await SpliceTransport.settle(requests: 3)

        XCTAssertEqual(store.inbound.compactMap(\.id), ["c1"])
        let requests = SpliceTransport.StubProtocol.recorded()
        XCTAssertEqual(requests.count, 3, "one ids request per list, no whole-list re-read")
        XCTAssertTrue(requests.allSatisfy { $0.url?.query?.contains("ids=c1") == true })
    }

    func testADeletedEventRemovesTheNamedCitationWithNoFetch() async throws {
        let store = await store()
        SpliceTransport.StubProtocol.reset([
            SpliceTransport.Stub(pathContains: "/inbound", body: SpliceTransport.list([citation("c1", source: "other", target: "doc-1")]))
        ])
        store.apply(try SpliceTransport.event("citation.created", ["citation_ids": ["c1"], "document_ids": ["doc-1"]]))
        try await SpliceTransport.settle(requests: 3)
        SpliceTransport.StubProtocol.reset([])

        store.apply(try SpliceTransport.event("citation.deleted", ["citation_ids": ["c1"]]))
        try await Task.sleep(for: .seconds(1))

        XCTAssertTrue(store.inbound.isEmpty)
        XCTAssertEqual(SpliceTransport.StubProtocol.recorded().count, 0)
    }
}
