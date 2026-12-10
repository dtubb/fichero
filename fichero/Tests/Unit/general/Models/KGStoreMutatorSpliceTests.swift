@testable import Fichero
import FicheroAPIClient
import XCTest

/// #7237 — `CitationStore.associate` and the `ReferenceStore` mutators update the rows
/// the server returned and start no list re-fetch.
@MainActor
final class KGStoreMutatorSpliceTests: XCTestCase {

    // MARK: - Mock transport (copied, not shared)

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

        static func recorded() -> [URLRequest] {
            lock.lock()
            defer { lock.unlock() }
            return requests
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

    private static func session() -> FicheroClient {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [MockTransportURLProtocol.self]
        return FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/KGStoreMutatorSpliceTests.fichero",
            session: URLSession(configuration: configuration)
        )
    }

    func testAssociateAppendsTheReturnedCitationWithoutRefetching() async throws {
        let store = CitationStore(entityService: EntityService(ficheroClient: Self.session()))
        MockTransportURLProtocol.reset([])
        await store.setScope(documentId: "doc-1")
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/citations/graph/citations/c1", method: "PATCH", status: 200,
                 body: try! JSONSerialization.data(withJSONObject: [
                     "id": "c1", "source_document_id": "doc-2", "target_document_id": "doc-1",
                     "target_citation_text": "Ada 1843"
                 ] as [String: Any]))
        ])

        await store.associate(citationIds: ["c1"], with: "doc-1")

        XCTAssertEqual(store.inbound.map(\.id), ["c1"])
        XCTAssertEqual(MockTransportURLProtocol.recorded().count, 1, "only the PATCH — no graph re-fetch")
    }

    func testPatchReferenceStartsNoListRefetch() async throws {
        let store = ReferenceStore(entityService: EntityService(ficheroClient: Self.session()))
        MockTransportURLProtocol.reset([
            Stub(pathContains: "/api/references/r1", method: "PATCH", status: 200,
                 body: try! JSONSerialization.data(withJSONObject: ["id": "r1", "title": "New"] as [String: Any]))
        ])

        try await store.patchReference("r1", patch: ["title": "New"])

        XCTAssertEqual(MockTransportURLProtocol.recorded().count, 1, "only the PATCH")
    }
}
