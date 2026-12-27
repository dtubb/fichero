@testable import Fichero
import FicheroAPIClient
import FicheroCore
import Foundation
import Testing

private final class CodeSearchURLProtocol: URLProtocol {
    nonisolated(unsafe) static var path = ""
    override static func canInit(with request: URLRequest) -> Bool {
        request.url?.path.hasPrefix("/api/recipes/scripts") == true
    }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        Self.path = request.url?.path ?? ""
        let response = HTTPURLResponse(
            url: request.url!, statusCode: 200, httpVersion: nil, headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(#"{"items":[{"code":"Syrc","name":"Syriac"}],"count":1}"#.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

/// #8401: the chooser asks the same engine search as Set Up, through `CodeSearch`, not a list of its own.
@MainActor
@Suite(.serialized)
struct CodeSearchTests {
    @Test("CodeSearch asks /api/recipes/scripts and keeps code and name")
    func scriptsSearch() async throws {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [CodeSearchURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://test.fichero")!, libraryPath: "/tmp/test.fichero",
            session: URLSession(configuration: configuration))

        let found = try await CodeSearch(client: client).scripts("syr")

        #expect(CodeSearchURLProtocol.path == "/api/recipes/scripts")
        #expect(found.map(\.code) == ["Syrc"])
        #expect(found.first?.name == "Syriac")
    }
}
