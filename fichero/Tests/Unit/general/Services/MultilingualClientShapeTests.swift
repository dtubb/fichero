@testable import Fichero
import FicheroAPIClient
import Foundation
import XCTest

/// The multilingual calls in `EntityService+Claims.swift` send the query and body names the engine's
/// routes declare (#7819): `source_language` on claims, `entity_type`/`limit` on entity search (no
/// `languages`), `stemming` on normalize, and a `language` on transliterate.
@MainActor
final class MultilingualClientShapeTests: XCTestCase {
    private final class RecordingURLProtocol: URLProtocol {
        private static let lock = NSLock()
        nonisolated(unsafe) private static var requests: [(url: URL, body: Data)] = []

        static func reset() {
            lock.lock()
            requests = []
            lock.unlock()
        }

        static func last() -> (url: URL, body: Data)? {
            lock.lock()
            defer { lock.unlock() }
            return requests.last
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
            var body = request.httpBody ?? Data()
            if body.isEmpty, let stream = request.httpBodyStream {
                stream.open()
                var buffer = [UInt8](repeating: 0, count: 4096)
                while stream.hasBytesAvailable {
                    let count = stream.read(&buffer, maxLength: buffer.count)
                    if count <= 0 { break }
                    body.append(buffer, count: count)
                }
                stream.close()
            }
            Self.lock.lock()
            Self.requests.append((request.url!, body))
            Self.lock.unlock()
            let response = HTTPURLResponse(
                url: request.url!, statusCode: 200, httpVersion: "HTTP/1.1",
                headerFields: ["Content-Type": "application/json"]
            )!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: Data("{}".utf8))
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    override func setUp() async throws {
        try await super.setUp()
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        RecordingURLProtocol.reset()
    }

    private func makeService() -> EntityService {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [RecordingURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/multilingual-client-shape-test.fichero",
            session: URLSession(configuration: configuration)
        )
        return EntityService(ficheroClient: client)
    }

    private func lastBody() throws -> [String: Any] {
        let body = try XCTUnwrap(RecordingURLProtocol.last()?.body)
        return try XCTUnwrap(try JSONSerialization.jsonObject(with: body) as? [String: Any])
    }

    func testClaimsQueryUsesSourceLanguage() async throws {
        _ = try await makeService().multilingualClaims(language: "es", limit: 10)
        let url = try XCTUnwrap(RecordingURLProtocol.last()?.url)
        let items = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems ?? []
        XCTAssertEqual(items.first { $0.name == "source_language" }?.value, "es")
        XCTAssertNil(items.first { $0.name == "language" })
    }

    func testSearchBodyHasNoStaleLanguagesField() async throws {
        _ = try await makeService().searchMultilingualEntities(query: "Moscú", entityType: "place", limit: 5)
        let body = try lastBody()
        XCTAssertEqual(Set(body.keys), ["query", "entity_type", "limit"])
        XCTAssertEqual(body["entity_type"] as? String, "place")
    }

    func testNormalizeSendsStemming() async throws {
        _ = try await makeService().normalizeMultilingualText("casas", language: "es", stemming: true)
        let body = try lastBody()
        XCTAssertEqual(body["stemming"] as? Bool, true)
        XCTAssertEqual(body["language"] as? String, "es")
    }

    func testTransliterateSendsLanguage() async throws {
        _ = try await makeService().transliterateMultilingualText("Москва", language: "ru")
        let body = try lastBody()
        XCTAssertEqual(body["language"] as? String, "ru")
        XCTAssertEqual(body["text"] as? String, "Москва")
    }
}
