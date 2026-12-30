@testable import Fichero
import FicheroAPIClient
import XCTest

/// `ActionStore.apply` fetches the actions an event names (`ids=`) and splices them; a deleted event removes the
/// named rows and never reads the action list (#7236). The two derived lists (categories, recent) are read apart.
@MainActor
final class ActionStoreSpliceTests: XCTestCase {
    private func store() -> ActionStore {
        SpliceTransport.StubProtocol.reset([])
        return ActionStore(service: ActionsService(client: SpliceTransport.client()))
    }

    private func action(_ id: String, name: String) -> [String: Any] {
        [
            "id": id, "name": name, "description": "", "category": "custom", "tags": [String](),
            "icon": "", "node_template": [String: Any](), "nodes": [Any](), "edges": [Any](),
            "is_builtin": false, "is_composite": false, "author": "t", "use_count": 0, "last_used_at": NSNull(),
            "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"
        ]
    }

    /// The derived lists' paths also contain `/api/actions`, so their stubs come first.
    private func stubs(_ rows: [[String: Any]]) -> [SpliceTransport.Stub] {
        [
            SpliceTransport.Stub(pathContains: "/categories", body: Data(#"{"categories":[]}"#.utf8)),
            SpliceTransport.Stub(pathContains: "/recent", body: SpliceTransport.list([])),
            SpliceTransport.Stub(pathContains: "/api/actions", body: SpliceTransport.list(rows))
        ]
    }

    private func actionListRequests() -> [URLRequest] {
        SpliceTransport.StubProtocol.recorded().filter { $0.url?.path.hasSuffix("/api/actions") == true }
    }

    func testACreatedThenAnUpdatedEventFetchTheNamedActionByIdAndSpliceIt() async throws {
        let store = store()
        SpliceTransport.StubProtocol.reset(stubs([action("a1", name: "old")]))

        store.apply(try SpliceTransport.event("action.created", ["action_ids": ["a1"]]))
        try await SpliceTransport.settle(requests: 2)

        XCTAssertEqual(store.actions.map(\.id), ["a1"])
        XCTAssertEqual(actionListRequests().count, 1, "one ids request, no whole-list re-read")
        XCTAssertTrue(actionListRequests().allSatisfy { $0.url?.query?.contains("ids=a1") == true })

        SpliceTransport.StubProtocol.reset(stubs([action("a1", name: "new")]))
        store.apply(try SpliceTransport.event("action.updated", ["action_ids": ["a1"]]))
        try await SpliceTransport.settle(requests: 2)

        XCTAssertEqual(store.actions.map(\.name), ["new"], "the held row is replaced where it is, not added again")
        XCTAssertEqual(actionListRequests().count, 1)
        XCTAssertTrue(actionListRequests().allSatisfy { $0.url?.query?.contains("ids=a1") == true })
    }

    func testADeletedEventRemovesTheNamedActionWithNoActionListFetch() async throws {
        let store = store()
        SpliceTransport.StubProtocol.reset(stubs([action("a1", name: "a"), action("a2", name: "b")]))
        store.apply(try SpliceTransport.event("action.created", ["action_ids": ["a1", "a2"]]))
        try await SpliceTransport.settle(requests: 2)
        XCTAssertEqual(store.actions.map(\.id), ["a1", "a2"])
        SpliceTransport.StubProtocol.reset(stubs([]))

        store.apply(try SpliceTransport.event("action.deleted", ["action_ids": ["a1"]]))
        XCTAssertEqual(store.actions.map(\.id), ["a2"], "removed before any request can answer")
        try await SpliceTransport.settle(requests: 2)

        XCTAssertEqual(store.actions.map(\.id), ["a2"])
        XCTAssertEqual(actionListRequests().count, 0, "the list is not read; both rows shared a category that stays")
    }

    /// #8807: a row in a category already held, never used and not in the recent list changes neither derived list.
    func testASplicedActionEventMakesNoCategoriesOrRecentActionsRequestWhenTheyCannotChange() async throws {
        let store = store()
        SpliceTransport.StubProtocol.reset([
            SpliceTransport.Stub(pathContains: "/categories", body: Data(#"{"categories":["custom"]}"#.utf8)),
            SpliceTransport.Stub(pathContains: "/recent", body: SpliceTransport.list([])),
            SpliceTransport.Stub(pathContains: "/api/actions", body: SpliceTransport.list([]))
        ])
        await store.loadCategories()
        XCTAssertEqual(store.categories, ["custom"], "test setup must hold the category")
        SpliceTransport.StubProtocol.reset(stubs([action("a1", name: "one")]))

        store.apply(try SpliceTransport.event("action.created", ["action_ids": ["a1"]]))
        try await SpliceTransport.settle(requests: 1)

        XCTAssertEqual(store.actions.map(\.id), ["a1"])
        let paths = SpliceTransport.StubProtocol.recorded().compactMap { $0.url?.path }
        XCTAssertEqual(paths.count, 1, "only the ids request: \(paths)")
        XCTAssertFalse(paths.contains { $0.contains("/categories") || $0.contains("/recent") }, "\(paths)")
    }
}
