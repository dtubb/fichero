@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// The engine for these tests: one added provider, OpenRouter (`p1`), with the models it was given. Only the transport is
/// stubbed; the service and the generated client are the real ones.
private final class ChosenModelsEngine: URLProtocol {
    private static let lock = NSLock()
    nonisolated(unsafe) private static var seen: [String] = []
    nonisolated(unsafe) private static var models = ["m1": "claude-sonnet", "m2": "gpt-mini"]

    static func reset() {
        lock.lock()
        seen = []
        models = ["m1": "claude-sonnet", "m2": "gpt-mini"]
        lock.unlock()
    }

    static func recorded() -> [String] {
        lock.lock()
        defer { lock.unlock() }
        return seen
    }

    override static func canInit(with request: URLRequest) -> Bool { request.url?.host == "chosen-models.test" }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let path = request.url?.path ?? ""
        let method = request.httpMethod ?? ""
        Self.lock.lock()
        Self.seen.append("\(method) \(path)")
        if method == "DELETE", path.hasPrefix("/api/providers/p1/models/") {
            Self.models[String(path.split(separator: "/").last ?? "")] = nil
        }
        let rows = Self.models.sorted { $0.key < $1.key }.map { id, name in
            #"{"id":"\#(id)","provider_id":"p1","name":"\#(name)","model_id":"\#(name)","#
                + #""capabilities":[],"is_default":false,"enabled":true}"#
        }
        Self.lock.unlock()
        let json = switch path {
        case "/api/providers":
            #"{"items":[{"id":"p1","name":"OpenRouter","provider_type":"openrouter","enabled":true,"sort_order":0,"#
                + #""has_api_key":true,"created_at":"1970-01-01T00:00:00+00:00"}],"count":1}"#
        case "/api/providers/p1/models": #"{"items":[\#(rows.joined(separator: ","))],"count":\#(rows.count)}"#
        default: #"{"status":"deleted"}"#
        }
        let response = HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

/// `models.providers.add-a-model` (#6588): a cloud provider's page lists the models chosen there, read from the engine
/// by the provider's own id; − removes the selected ones and the list is read again.
@MainActor
@Suite("A cloud provider's chosen models (#6588)", .serialized)
struct ModelsProviderChosenModelsTests {
    private func store() -> ModelsProvidersStore {
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        ChosenModelsEngine.reset()
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ChosenModelsEngine.self]
        let client = FicheroClient(baseURL: URL(string: "https://chosen-models.test")!, libraryPath: "/tmp/chosen.fichero",
                                   session: URLSession(configuration: configuration))
        return ModelsProvidersStore(service: ProviderAPIService(ficheroClient: client))
    }

    @Test func aProvidersPageListsTheModelsChosenThere() async {
        let store = store()
        await store.loadChosenModels(type: "openrouter")
        #expect(store.chosenModels["openrouter"]?.map(\.name) == ["claude-sonnet", "gpt-mini"])
        #expect(await store.providerId(type: "openrouter") == "p1")
        #expect(await store.providerId(type: "anthropic") == nil)
    }

    /// The list changes in place (#4824, `check_store_wholesale_reload`): the removed model goes, nothing is read again.
    @Test func removingTheSelectedModelsTakesThemOffInPlace() async {
        let store = store()
        await store.loadChosenModels(type: "openrouter")
        let reads = ChosenModelsEngine.recorded().filter { $0 == "GET /api/providers/p1/models" }.count
        await store.removeChosenModels(type: "openrouter", ids: ["m1"])
        #expect(ChosenModelsEngine.recorded().filter { $0 == "GET /api/providers/p1/models" }.count == reads)
        #expect(ChosenModelsEngine.recorded().contains("DELETE /api/providers/p1/models/m1"))
        #expect(store.chosenModels["openrouter"]?.map(\.name) == ["gpt-mini"])
        #expect(store.alert == nil)
    }

    @Test func aProviderNotAddedListsNothingAndCallsNoModelRoute() async {
        let store = store()
        await store.loadChosenModels(type: "anthropic")
        #expect(store.chosenModels["anthropic"] == nil)
        #expect(!ChosenModelsEngine.recorded().contains { $0.contains("/models") })
    }
}
