@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// #7238 — `ActionStore` and `BackupStore` mutators change the one row the server answered
/// about and start no list re-fetch.
private final class SpliceMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var handler: ((URLRequest) -> (Int, Data))?
    nonisolated(unsafe) static var paths: [String] = []

    override static func canInit(with request: URLRequest) -> Bool { true }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        Self.paths.append("\(request.httpMethod ?? "") \(request.url?.path ?? "")")
        let (status, body) = Self.handler?(request) ?? (404, Data())
        let response = HTTPURLResponse(
            url: request.url!, statusCode: status, httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: body)
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

@MainActor
@Suite("Store mutators splice", .serialized)
struct StoreMutatorSpliceTests {

    private static func client() -> FicheroClient {
        SpliceMockURLProtocol.paths = []
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [SpliceMockURLProtocol.self]
        return FicheroClient(
            baseURL: URL(string: "https://test.fichero")!,
            libraryPath: "/tmp/test.fichero",
            session: URLSession(configuration: configuration)
        )
    }

    private static func json(_ object: [String: Any]) -> Data {
        (try? JSONSerialization.data(withJSONObject: object)) ?? Data()
    }

    private static func snapshot(_ id: String) -> [String: Any] {
        [
            "id": id, "library_path": "/tmp/test.fichero", "library_name": "test",
            "snapshot_path": "/tmp/s/\(id)", "duckdb_path": "/tmp/s/\(id)/d", "lance_path": "/tmp/s/\(id)/l"
        ]
    }

    private static func action(_ id: String) -> [String: Any] {
        [
            "id": id, "name": id, "description": "", "category": "custom", "tags": [String](),
            "icon": "", "node_template": [String: Any](), "nodes": [Any](), "edges": [Any](),
            "is_builtin": false, "is_composite": false, "author": "t", "use_count": 0,
            "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"
        ]
    }

    @Test("BackupStore.create inserts the new snapshot at the top and delete removes its row, with no list GET")
    func backupCreateAndDeleteSplice() async {
        defer { SpliceMockURLProtocol.handler = nil }
        let store = BackupStore(client: Self.client())
        SpliceMockURLProtocol.handler = { request in
            if request.httpMethod == "POST" { return (200, Self.json(Self.snapshot("s2"))) }
            if request.httpMethod == "DELETE" { return (200, Self.json(["deleted": true, "snapshot_id": "s2"])) }
            return (404, Data())
        }

        let created = await store.create(reason: "test")
        #expect(created)
        #expect(store.snapshots.map(\.id) == ["s2"])

        let deleted = await store.delete("s2")
        #expect(deleted)
        #expect(store.snapshots.isEmpty)
        #expect(!SpliceMockURLProtocol.paths.contains { $0.hasPrefix("GET") }, "no list re-fetch")
    }

    @Test("ActionStore.createAction appends and deleteAction removes its row, with no list GET")
    func actionCreateAndDeleteSplice() async throws {
        defer { SpliceMockURLProtocol.handler = nil }
        let store = ActionStore(service: ActionsService(client: Self.client()))
        SpliceMockURLProtocol.handler = { request in
            if request.httpMethod == "POST" { return (200, Self.json(Self.action("a1"))) }
            if request.httpMethod == "DELETE" { return (200, Self.json(["success": true])) }
            return (404, Data())
        }

        try await store.createAction(CreateActionRequest(name: "a1"))
        #expect(store.actions.map(\.id) == ["a1"])

        try await store.deleteAction(id: "a1")
        #expect(store.actions.isEmpty)
        #expect(!SpliceMockURLProtocol.paths.contains { $0.hasPrefix("GET") }, "no list re-fetch")
    }

    private static func workspace(_ id: String, title: String) -> [String: Any] {
        [
            "id": id, "title": title, "message_history_ref": "h-\(id)", "messages": [Any](),
            "members": [Any](), "scoped_document_ids": [String](),
            "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"
        ]
    }

    // #8808 — `importAction` and `WorkspaceStore.save` change one row and start no list request.

    @Test("ActionStore.importAction adds the imported row, or replaces it when its id is held, with no list request")
    func testImportActionSplicesOneRowWithNoListRequest() async throws {
        defer { SpliceMockURLProtocol.handler = nil }
        let store = ActionStore(service: ActionsService(client: Self.client()))
        SpliceMockURLProtocol.handler = { request in
            if request.httpMethod == "POST", request.url?.path == "/api/actions/import" {
                return (200, Self.json(Self.action("a1")))
            }
            return (404, Data())
        }

        try await store.importAction(json: "{}")
        #expect(store.actions.map(\.id) == ["a1"])

        try await store.importAction(json: "{}")
        #expect(store.actions.map(\.id) == ["a1"], "the same id replaces its row, not a second row")
        #expect(SpliceMockURLProtocol.paths == ["POST /api/actions/import", "POST /api/actions/import"],
                "only the import request: no list or derived-list read")
    }

    @Test("WorkspaceStore.save inserts the saved row at the top and replaces it when held, with no reload")
    func testWorkspaceSaveReplacesOrInsertsOneRowWithNoReload() async {
        defer { SpliceMockURLProtocol.handler = nil }
        let store = WorkspaceStore(chatService: ChatService(ficheroClient: Self.client()))
        nonisolated(unsafe) var next = ("w1", "first")
        SpliceMockURLProtocol.handler = { request in
            if request.httpMethod == "POST" { return (200, Self.json(Self.workspace(next.0, title: next.1))) }
            return (404, Data())
        }

        _ = await store.save(conversationId: "c1", title: "first")
        next = ("w2", "second")
        _ = await store.save(conversationId: "c2", title: "second")
        #expect(store.workspaces.map(\.id) == ["w2", "w1"], "a new row goes to the top")

        next = ("w1", "renamed")
        _ = await store.save(conversationId: "c1", title: "renamed")
        #expect(store.workspaces.map(\.id) == ["w1", "w2"], "a held id is replaced and moved to the top")
        #expect(store.workspaces.first?.title == "renamed")
        #expect(!SpliceMockURLProtocol.paths.contains { $0.hasPrefix("GET") }, "no reload")
        #expect(SpliceMockURLProtocol.paths.count == 3)
    }
}
