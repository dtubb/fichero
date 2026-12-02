@testable import Fichero
import FicheroAPIClient
import XCTest

/// #4205: the sidebar catch-up after a burst of `document.*` events is ONE
/// `GET /api/documents?ids=…` naming every changed id, not one GET per document.
///
/// Mock transport copied locally (not shared), as in `ArtifactStoreTests`.
@MainActor
final class DocumentStoreCatchUpTests: XCTestCase {
    private final class RecordingURLProtocol: URLProtocol {
        private static let lock = NSLock()
        nonisolated(unsafe) private static var requests: [URLRequest] = []

        static func reset() {
            lock.lock()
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
            Self.lock.lock()
            Self.requests.append(request)
            Self.lock.unlock()
            guard let url = request.url,
                  let response = HTTPURLResponse(
                      url: url,
                      statusCode: 200,
                      httpVersion: "HTTP/1.1",
                      headerFields: ["Content-Type": "application/json"]
                  ) else {
                client?.urlProtocol(self, didFailWithError: URLError(.badURL))
                return
            }
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            // An empty list: the engine leaves out ids it no longer has.
            client?.urlProtocol(self, didLoad: Data(#"{"items":[],"count":0}"#.utf8))
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    override func setUp() {
        super.setUp()
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        RecordingURLProtocol.reset()
    }

    func testABurstOfChangedDocumentsIsFetchedInOneRequestNamingEveryId() async throws {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [RecordingURLProtocol.self]
        let client = FicheroClient(
            baseURL: try XCTUnwrap(URL(string: "https://127.0.0.1:8765")),
            libraryPath: "/tmp/DocumentStoreCatchUpTests.fichero",
            session: URLSession(configuration: configuration)
        )
        let store = DocumentStore(apiClient: APIClient(client: client))

        for id in ["a", "b", "c"] {
            store.apply(try makeEvent(type: "document.created", documentIds: [id]))
        }
        XCTAssertEqual(Set(store.pendingPatchIds), ["a", "b", "c"])

        // Past the debouncer's 300 ms trailing window and its 1 s cap.
        try await Task.sleep(for: .milliseconds(1500))

        let requests = RecordingURLProtocol.recorded()
        XCTAssertEqual(requests.count, 1, "one round-trip for the whole burst, not one per document")
        let url = try XCTUnwrap(requests.first?.url)
        XCTAssertEqual(url.path, "/api/documents")
        let ids = URLComponents(url: url, resolvingAgainstBaseURL: false)?
            .queryItems?.first { $0.name == "ids" }?.value
        XCTAssertEqual(Set((ids ?? "").split(separator: ",").map(String.init)), ["a", "b", "c"])
        XCTAssertTrue(store.pendingPatchIds.isEmpty, "the flush took the pending ids")
    }

    private func makeEvent(type: String, documentIds: [String]) throws -> ChangeEvent {
        let payload: [String: Any] = ["type": type, "document_ids": documentIds, "actor": "system"]
        let data = try JSONSerialization.data(withJSONObject: payload)
        return try JSONDecoder().decode(ChangeEvent.self, from: data)
    }
}
