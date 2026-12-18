@testable import Fichero
import FicheroAPIClient
import XCTest

/// `ResearchStore.apply` fetches the rows an event names (`ids=`) from the list its `row_kind` selects and splices
/// them; a deleted event removes the named rows with no request (#7236).
@MainActor
final class ResearchStoreSpliceTests: XCTestCase {
    private func store() async -> ResearchStore {
        SpliceTransport.StubProtocol.reset([])
        let store = ResearchStore(researchService: ResearchService(ficheroClient: SpliceTransport.client()))
        await store.load(forProject: "p1")
        SpliceTransport.StubProtocol.reset([])
        return store
    }

    private func note(_ id: String, content: String) -> [String: Any] {
        [
            "id": id, "project_id": "p1", "note_type": "observation", "content": content,
            "tags": [String](), "created_at": "2026-01-01T00:00:00Z"
        ]
    }

    private func noteStub(_ rows: [[String: Any]]) -> [SpliceTransport.Stub] {
        [SpliceTransport.Stub(pathContains: "/notes", body: SpliceTransport.list(rows))]
    }

    func testACreatedThenAnUpdatedEventFetchTheNamedNoteByIdAndSpliceIt() async throws {
        let store = await store()
        SpliceTransport.StubProtocol.reset(noteStub([note("n1", content: "old")]))

        store.apply(try SpliceTransport.event("research.created", ["research_ids": ["n1"], "row_kind": "note"]))
        try await SpliceTransport.settle()

        XCTAssertEqual(store.notes.map(\.id), ["n1"])
        var requests = SpliceTransport.StubProtocol.recorded()
        XCTAssertEqual(requests.count, 1, "one ids request to the notes list, no project re-read")
        XCTAssertTrue(requests.allSatisfy { $0.url?.path.contains("/notes") == true && $0.url?.query?.contains("ids=n1") == true })

        SpliceTransport.StubProtocol.reset(noteStub([note("n1", content: "new")]))
        store.apply(try SpliceTransport.event("research.updated", ["research_ids": ["n1"], "row_kind": "note"]))
        try await SpliceTransport.settle()

        XCTAssertEqual(store.notes.map(\.content), ["new"], "the held row is replaced where it is, not added again")
        requests = SpliceTransport.StubProtocol.recorded()
        XCTAssertEqual(requests.count, 1)
        XCTAssertTrue(requests.allSatisfy { $0.url?.query?.contains("ids=n1") == true })
    }

    func testADeletedEventRemovesTheNamedNoteWithNoFetch() async throws {
        let store = await store()
        SpliceTransport.StubProtocol.reset(noteStub([note("n1", content: "a"), note("n2", content: "b")]))
        store.apply(try SpliceTransport.event("research.created", ["research_ids": ["n1", "n2"], "row_kind": "note"]))
        try await SpliceTransport.settle()
        XCTAssertEqual(store.notes.map(\.id), ["n1", "n2"])
        SpliceTransport.StubProtocol.reset([])

        store.apply(try SpliceTransport.event("research.deleted", ["research_ids": ["n1"], "row_kind": "note"]))
        try await Task.sleep(for: .seconds(1))

        XCTAssertEqual(store.notes.map(\.id), ["n2"])
        XCTAssertEqual(SpliceTransport.StubProtocol.recorded().count, 0)
    }
}
