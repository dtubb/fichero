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
            if request.httpMethod == "DELETE" { return (200, Self.json(["deleted": true])) }
            return (404, Data())
        }

        try await store.createAction(CreateActionRequest(name: "a1"))
        #expect(store.actions.map(\.id) == ["a1"])

        try await store.deleteAction(id: "a1")
        #expect(store.actions.isEmpty)
        #expect(!SpliceMockURLProtocol.paths.contains { $0.hasPrefix("GET") }, "no list re-fetch")
    }
}
