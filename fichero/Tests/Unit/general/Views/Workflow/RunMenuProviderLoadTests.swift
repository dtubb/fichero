@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// The engine for these tests: only the transport is stubbed. `/api/providers` lists an on-device runtime the engine
/// does not store (its model route answers 404), a keyed cloud provider and a keyless one.
private final class RunMenuEngine: URLProtocol {
    override static func canInit(with request: URLRequest) -> Bool { request.url?.host == "run-menu.test" }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let path = request.url?.path ?? ""
        var status = 200
        let json: String
        func provider(_ id: String, _ type: String, key: Bool) -> String {
            #"{"id":"\#(id)","name":"\#(id)","provider_type":"\#(type)","api_base":null,"enabled":true,"sort_order":1,"# +
                #""has_api_key":\#(key),"created_at":"1970-01-01T00:00:00+00:00","place":"this_mac"}"#
        }
        switch path {
        case "/api/providers":
            json = #"{"items":["# + [provider("local-omlx", "omlx", key: true), provider("openai", "openai", key: true),
                                     provider("anthropic", "anthropic", key: false)].joined(separator: ",") + #"],"count":3}"#
        case "/api/providers/local-omlx/models":
            status = 404
            json = #"{"detail":"Provider not found"}"#
        case "/api/providers/openai/models":
            json = #"{"items":[{"id":"m1","provider_id":"openai","name":"GPT","model_id":"gpt-5.5","capabilities":["vision"],"# +
                #""is_default":true,"enabled":true,"input_cost":null,"output_cost":null}],"count":1}"#
        case "/api/providers/anthropic/models":
            json = #"{"items":[],"count":0}"#
        case "/api/local-models":
            json = #"{"models":["# +
                #"{"model_id":"mlx-installed","model_type":"omlx","display_name":"A","size_bytes":1,"is_downloaded":true,"# +
                #""expected_size_mb":1,"path":null,"metadata":{}},"# +
                #"{"model_id":"mlx-missing","model_type":"omlx","display_name":"B","size_bytes":0,"is_downloaded":false,"# +
                #""expected_size_mb":1,"path":null,"metadata":{}}]}"#
        default:
            status = 500
            json = "{}"
        }
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

/// #6955: the run menus' provider list loads on a stock install, where `/api/providers` lists on-device runtimes that
/// have no stored model list.
@MainActor
@Suite("Run-menu provider load (#6955)", .serialized)
struct RunMenuProviderLoadTests {
    @Test func aListedOnDeviceRuntimeDoesNotFailTheLoadAndListsItsInstalledModels() async throws {
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [RunMenuEngine.self]
        let client = FicheroClient(baseURL: URL(string: "https://run-menu.test")!, libraryPath: "/tmp/run-menu.fichero",
                                   session: URLSession(configuration: configuration))
        let providers = try await ProviderAPIService(ficheroClient: client).listConfiguredLLMProviders()

        #expect(providers.map(\.id) == ["local-omlx", "openai", "anthropic"])
        #expect(providers[0].models == ["mlx-installed"])
        #expect(providers[1].models == ["gpt-5.5"])
        #expect(providers[1].supportsVision)
        #expect(providers.map(\.available) == [true, true, false])
    }
}
