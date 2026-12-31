//
//  TypedOperationsSupportTests.swift
//  FicheroTests
//
//  A recording transport for the "service calls generated operations" tests
//  (ClaimsTypedOperationsTests, TaxonomyTypedOperationsTests, BibliographyTypedOperationsTests):
//  it answers by path, and keeps each request's method, path, query and body so a test can
//  assert what went over the wire.
//

@testable import Fichero
import FicheroAPIClient
import Foundation

struct RecordedRequest {
    let method: String
    let path: String
    let query: String
    let body: [String: Any]?
}

struct TypedStub {
    let pathContains: String
    var method: String?
    let status: Int
    let body: String
    let contentType: String

    init(
        _ pathContains: String, method: String? = nil, status: Int = 200, body: String = "{}",
        contentType: String = "application/json"
    ) {
        self.contentType = contentType
        self.pathContains = pathContains
        self.method = method
        self.status = status
        self.body = body
    }
}

final class TypedOperationsURLProtocol: URLProtocol {
    private static let lock = NSLock()
    nonisolated(unsafe) private static var stubs: [TypedStub] = []
    nonisolated(unsafe) private static var requests: [RecordedRequest] = []

    static func reset(_ stubs: [TypedStub]) {
        lock.lock()
        self.stubs = stubs
        requests = []
        lock.unlock()
    }

    static func recorded() -> [RecordedRequest] {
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
        let url = request.url!
        let method = request.httpMethod ?? "GET"
        var bodyData = request.httpBody
        if bodyData == nil, let stream = request.httpBodyStream {
            stream.open()
            var collected = Data()
            var buffer = [UInt8](repeating: 0, count: 4096)
            while stream.hasBytesAvailable {
                let count = stream.read(&buffer, maxLength: buffer.count)
                if count <= 0 { break }
                collected.append(buffer, count: count)
            }
            stream.close()
            bodyData = collected
        }
        let body = bodyData.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
        Self.lock.lock()
        Self.requests.append(RecordedRequest(method: method, path: url.path, query: url.query ?? "", body: body))
        let stub = Self.stubs.first {
            url.path.contains($0.pathContains) && ($0.method == nil || $0.method == method)
        }
        Self.lock.unlock()

        let resolved = stub ?? TypedStub("", status: 200, body: "{}")
        let response = HTTPURLResponse(
            url: url, statusCode: resolved.status, httpVersion: "HTTP/1.1",
            headerFields: ["Content-Type": resolved.contentType]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(resolved.body.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

@MainActor
func makeTypedOperationsService(_ stubs: [TypedStub]) -> EntityService {
    setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
    TypedOperationsURLProtocol.reset(stubs)
    let configuration = URLSessionConfiguration.ephemeral
    configuration.protocolClasses = [TypedOperationsURLProtocol.self]
    let client = FicheroClient(
        baseURL: URL(string: "https://127.0.0.1:8765")!,
        libraryPath: "/tmp/typed-operations-test.fichero",
        session: URLSession(configuration: configuration)
    )
    return EntityService(ficheroClient: client)
}
