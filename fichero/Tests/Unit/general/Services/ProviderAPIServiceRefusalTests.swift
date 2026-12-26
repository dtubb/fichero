@testable import Fichero
import FicheroAPIClient
import XCTest

/// #3931: an undocumented status on the API-key route reaches the user with the engine's own words.
@MainActor
final class ProviderAPIServiceRefusalTests: XCTestCase {
    private final class RefusingURLProtocol: URLProtocol {
        // swiftlint:disable:next static_over_final_class
        override class func canInit(with request: URLRequest) -> Bool {
            request.url?.host == "127.0.0.1" && request.url?.path.hasPrefix("/api/") == true
        }

        // swiftlint:disable:next static_over_final_class
        override class func canonicalRequest(for request: URLRequest) -> URLRequest {
            request
        }

        override func startLoading() {
            let response = HTTPURLResponse(
                url: request.url!,
                statusCode: 500,
                httpVersion: "HTTP/1.1",
                headerFields: ["Content-Type": "application/json"]
            )!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: Data(#"{"detail":"The key store is locked."}"#.utf8))
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    func testSetAPIKeyUndocumentedStatusThrowsTheEngineRefusalDetail() async {
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [RefusingURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/ProviderAPIServiceRefusalTests.fichero",
            session: URLSession(configuration: configuration)
        )
        let service = ProviderAPIService(ficheroClient: client)
        service.storeProviderKey = { _, _ in true }

        do {
            try await service.setAPIKey(providerType: "openrouter", apiKey: "SENTINEL-NOT-A-KEY")
            XCTFail("a 500 from the engine must throw")
        } catch {
            XCTAssertEqual((error as? ProviderAPIServiceError)?.errorDescription, "The key store is locked.")
        }
    }
}
