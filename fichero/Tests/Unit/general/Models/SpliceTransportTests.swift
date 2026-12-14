@testable import Fichero
import FicheroAPIClient
import Foundation

/// Mock transport shared by the change-event splice tests (#7235): answers a GET whose path contains `pathContains`
/// with `body`, and records every request so a test can assert the one `ids=` request a store made.
enum SpliceTransport {
    struct Stub {
        let pathContains: String
        let body: Data
    }

    final class StubProtocol: URLProtocol {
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
        override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

        override func startLoading() {
            let path = request.url?.path ?? ""
            Self.lock.lock()
            Self.requests.append(request)
            let stub = Self.stubs.first { !$0.pathContains.isEmpty && path.contains($0.pathContains) }
            Self.lock.unlock()
            let body = stub?.body ?? Data(#"{"items":[],"count":0}"#.utf8)
            guard let url = request.url,
                  let response = HTTPURLResponse(
                      url: url, statusCode: 200, httpVersion: "HTTP/1.1",
                      headerFields: ["Content-Type": "application/json"]
                  ) else {
                client?.urlProtocol(self, didFailWithError: URLError(.badURL))
                return
            }
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: body)
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    static func client() -> FicheroClient {
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [StubProtocol.self]
        return FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/SpliceTests.fichero",
            session: URLSession(configuration: configuration)
        )
    }

    /// A change event decoded from JSON, as the stream decodes it.
    static func event(_ type: String, _ fields: [String: Any] = [:]) throws -> ChangeEvent {
        var payload = fields
        payload["type"] = type
        payload["actor"] = "test"
        return try JSONDecoder().decode(ChangeEvent.self, from: JSONSerialization.data(withJSONObject: payload))
    }

    static func list(_ items: [[String: Any]]) -> Data {
        // swiftlint:disable:next force_try
        try! JSONSerialization.data(withJSONObject: ["items": items, "count": items.count])
    }

    /// Wait until `count` requests were recorded, then let the store finish splicing.
    static func settle(requests count: Int = 1) async throws {
        for _ in 0..<50 where StubProtocol.recorded().count < count { try await Task.sleep(for: .milliseconds(100)) }
        try await Task.sleep(for: .milliseconds(300))
    }
}
