@testable import Fichero
import FicheroAPIClient
import XCTest

/// `kg.clear` (#8582) through `ClaimStore`: the preview counts, the clear's request and its change token.
@MainActor
final class ClaimStoreClearTests: XCTestCase {
    private final class MockTransportURLProtocol: URLProtocol {
        private static let lock = NSLock()
        nonisolated(unsafe) private static var responses: [String: (Int, Data)] = [:]
        nonisolated(unsafe) private static var seen: [String] = []

        static func reset(_ responses: [String: (Int, Data)]) {
            lock.lock()
            self.responses = responses
            seen = []
            lock.unlock()
        }

        static func requests() -> [String] {
            lock.lock()
            defer { lock.unlock() }
            return seen
        }

        // swiftlint:disable:next static_over_final_class
        override class func canInit(with request: URLRequest) -> Bool {
            request.url?.host == "127.0.0.1" && request.url?.path.hasPrefix("/api/") == true
        }

        // swiftlint:disable:next static_over_final_class
        override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

        override func startLoading() {
            let key = "\(request.httpMethod ?? "") \(request.url?.path ?? "")"
            Self.lock.lock()
            Self.seen.append(key)
            let answer = Self.responses[key] ?? (404, Data("{}".utf8))
            Self.lock.unlock()
            let response = HTTPURLResponse(
                url: request.url!, statusCode: answer.0, httpVersion: "HTTP/1.1",
                headerFields: ["Content-Type": "application/json"]
            )!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: answer.1)
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    override func setUp() {
        super.setUp()
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        MockTransportURLProtocol.reset([:])
    }

    private static func makeStore() -> (ClaimStore, ActionLibraryService) {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [MockTransportURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/ClaimStoreClearTests.fichero",
            session: URLSession(configuration: configuration)
        )
        let store = ClaimStore(
            entityService: EntityService(ficheroClient: client),
            kgCurationService: KGCurationService(ficheroClient: client),
            libraryPath: "/tmp/ClaimStoreClearTests.fichero"
        )
        return (store, ActionLibraryService(client: client))
    }

    func testClearPreviewReadsTheCountsWithoutClearing() async throws {
        MockTransportURLProtocol.reset([
            "GET /api/kg/clear/preview": (200, Data(#"{"claims": 3, "entities": 2}"#.utf8))
        ])
        let (store, _) = Self.makeStore()

        let counts = try await store.clearPreview(folderId: nil, includeEdits: false)

        XCTAssertEqual(counts.claims, 3)
        XCTAssertEqual(counts.entities, 2)
        XCTAssertEqual(MockTransportURLProtocol.requests(), ["GET /api/kg/clear/preview"])
        XCTAssertEqual(store.changeToken, 0)
    }

    func testClearGraphPostsTheClearAndBumpsTheChangeToken() async throws {
        MockTransportURLProtocol.reset([
            "POST /api/kg/clear": (
                200, Data(#"{"deleted_claims": 3, "deleted_entities": 2, "kept_claims": 1, "audit_id": "a1"}"#.utf8)
            )
        ])
        let (store, actions) = Self.makeStore()

        try await store.clearGraph(folderId: "f1", includeEdits: true, actions: actions, steps: nil)

        XCTAssertEqual(MockTransportURLProtocol.requests(), ["POST /api/kg/clear"])
        XCTAssertGreaterThan(store.changeToken, 0)
    }

    func testClearGraphFailureThrowsAndLeavesTheChangeToken() async {
        MockTransportURLProtocol.reset(["POST /api/kg/clear": (500, Data("{}".utf8))])
        let (store, actions) = Self.makeStore()

        do {
            try await store.clearGraph(folderId: nil, includeEdits: false, actions: actions, steps: nil)
            XCTFail("a failed clear must throw")
        } catch {
            XCTAssertEqual(store.changeToken, 0)
        }
    }
}
