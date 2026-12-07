@testable import Fichero
import FicheroAPIClient
import XCTest

/// `ClaimStore`'s grouped document read (`loadDocumentGraph`) and how the store's
/// writes patch it in place (#3186). Own mock transport, as in `ClaimStoreTests`.
@MainActor
final class ClaimStoreGraphTests: XCTestCase {
    private struct Stub {
        let pathContains: String
        let method: String
        let status: Int
        let body: Data
    }

    private final class MockTransportURLProtocol: URLProtocol {
        private static let lock = NSLock()
        nonisolated(unsafe) private static var stubs: [Stub] = []
        nonisolated(unsafe) private static var requests: [URLRequest] = []

        static func reset(_ stubs: [Stub]) {
            lock.lock()
            self.stubs = stubs
            requests = []
            lock.unlock()
        }

        static func recordedCount() -> Int {
            lock.lock()
            defer { lock.unlock() }
            return requests.count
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
            let path = request.url?.path ?? ""
            let method = request.httpMethod ?? ""
            Self.lock.lock()
            Self.requests.append(request)
            let stub = Self.stubs.first {
                !$0.pathContains.isEmpty && path.contains($0.pathContains) && $0.method == method
            }
            Self.lock.unlock()

            let resolved = stub ?? Stub(pathContains: "", method: "", status: 200, body: Data("{}".utf8))
            let response = HTTPURLResponse(
                url: request.url!,
                statusCode: resolved.status,
                httpVersion: "HTTP/1.1",
                headerFields: ["Content-Type": "application/json"]
            )!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: resolved.body)
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    override func setUp() {
        super.setUp()
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        MockTransportURLProtocol.reset([])
    }

    private static func storeWithMockTransport() -> ClaimStore {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [MockTransportURLProtocol.self]
        let session = URLSession(configuration: configuration)
        let client = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/ClaimStoreGraphTests.fichero",
            session: session
        )
        return ClaimStore(
            entityService: EntityService(ficheroClient: client),
            kgCurationService: KGCurationService(ficheroClient: client),
            libraryPath: "/tmp/ClaimStoreGraphTests.fichero"
        )
    }

    private static func json(_ object: Any) throws -> Data {
        try JSONSerialization.data(withJSONObject: object)
    }

    private static func graphJSON(claimIds: [String]) throws -> Data {
        try json([
            "document_id": "doc-1",
            "include_children": false,
            "groups": [] as [Any],
            "claims": claimIds.map { ["id": $0, "text": "hello"] },
            "entity_count": 0,
            "claim_count": claimIds.count,
            "catalogue": [] as [Any]
        ] as [String: Any])
    }

    private static func storeWithGraph(_ ids: [String]) async throws -> ClaimStore {
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/knowledge-graph", method: "GET", status: 200, body: try graphJSON(claimIds: ids))
        ])
        let store = storeWithMockTransport()
        await store.loadDocumentGraph(documentId: "doc-1", includeDescendants: false)
        MockTransportURLProtocol.reset([])
        return store
    }

    func testLoadDocumentGraphHoldsTheGroupedRead() async throws {
        let store = try await Self.storeWithGraph(["c1", "c2"])

        XCTAssertEqual(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-1", includeChildren: false)).claims.compactMap(\.id), ["c1", "c2"])
        XCTAssertNil(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-1", includeChildren: false)).loadError)
        XCTAssertFalse(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-1", includeChildren: false)).isLoading)
    }

    func testLoadDocumentGraphFailureClearsTheGraphAndReportsTheError() async throws {
        let store = try await Self.storeWithGraph(["c1"])
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/knowledge-graph", method: "GET", status: 500, body: Data("{}".utf8))
        ])

        await store.loadDocumentGraph(documentId: "doc-1", includeDescendants: false)

        XCTAssertTrue(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-1", includeChildren: false)).claims.isEmpty)
        XCTAssertNotNil(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-1", includeChildren: false)).loadError)
    }

    func testTwoDocumentsKeepTheirOwnGraphs() async throws {
        let store = try await Self.storeWithGraph(["c1", "c2"])
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/knowledge-graph", method: "GET", status: 200, body: try Self.graphJSON(claimIds: ["d1"]))
        ])

        await store.loadDocumentGraph(documentId: "doc-2", includeDescendants: false)

        XCTAssertEqual(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-1", includeChildren: false)).claims.compactMap(\.id), ["c1", "c2"])
        XCTAssertEqual(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-2", includeChildren: false)).claims.compactMap(\.id), ["d1"])
    }

    func testDeleteRemovesTheRowFromEveryHeldGraph() async throws {
        let store = try await Self.storeWithGraph(["c1", "c2"])
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/knowledge-graph", method: "GET", status: 200, body: try Self.graphJSON(claimIds: ["c1", "d1"]))
        ])
        await store.loadDocumentGraph(documentId: "doc-2", includeDescendants: true)
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/claims/c1", method: "DELETE", status: 204, body: Data())
        ])

        try await store.delete(claimIds: ["c1"])

        XCTAssertEqual(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-1", includeChildren: false)).claims.compactMap(\.id), ["c2"])
        XCTAssertEqual(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-2", includeChildren: true)).claims.compactMap(\.id), ["d1"])
    }

    func testSetCurationPatchesTheGroupedReadInPlace() async throws {
        let store = try await Self.storeWithGraph(["c1", "c2"])
        MockTransportURLProtocol.reset([
            Stub(
                pathContains: "/api/kg/claims/batch-curation", method: "PATCH", status: 200,
                body: try Self.json(["updated": 1, "claim_ids": ["c1"]])
            )
        ])

        try await store.setCuration(claimIds: ["c1"], to: .shortlisted)

        XCTAssertEqual(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-1", includeChildren: false)).claims.first { $0.id == "c1" }?.curationState, .shortlisted)
        XCTAssertNotEqual(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-1", includeChildren: false)).claims.first { $0.id == "c2" }?.curationState, .shortlisted)
        XCTAssertEqual(MockTransportURLProtocol.recordedCount(), 1, "only the PATCH — no graph re-fetch")
    }

    func testDeleteRemovesTheRowFromTheGroupedReadInPlace() async throws {
        let store = try await Self.storeWithGraph(["c1", "c2"])
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/claims/c1", method: "DELETE", status: 204, body: Data())
        ])

        try await store.delete(claimIds: ["c1"])

        XCTAssertEqual(store.graphs.graph(for: ClaimGraphKey(documentId: "doc-1", includeChildren: false)).claims.compactMap(\.id), ["c2"])
        XCTAssertEqual(MockTransportURLProtocol.recordedCount(), 1, "only the DELETE — no graph re-fetch")
    }

    func testPruneTrivialClaimsBumpsTheChangeTokenWithoutARefetch() async throws {
        let store = try await Self.storeWithGraph(["c1"])
        MockTransportURLProtocol.reset([
            Stub(
                pathContains: "/api/kg/claims/prune-trivial", method: "POST", status: 200,
                body: try Self.json([
                    "scope_type": "library", "identified_count": 2, "suppressed_count": 2, "rules_written": 0
                ] as [String: Any])
            )
        ])
        let before = store.changeToken

        let response = try await store.pruneTrivialClaims(scope: .libraryWide)

        XCTAssertEqual(response.suppressedCount, 2)
        XCTAssertEqual(store.changeToken, before + 1)
        XCTAssertEqual(MockTransportURLProtocol.recordedCount(), 1, "only the POST")
    }
}
