@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// The engine's Models routes the window's stores call (#6588): a model's Load and Unload, its run settings (read and kept),
/// a provider's account probe and the kept answer, and the search over the cloud providers' lists. Only the transport is
/// stubbed; the stores, the services and the generated client are the real ones.
private final class ModelsRoutesEngine: URLProtocol {
    private static let lock = NSLock()
    nonisolated(unsafe) private static var seen: [(line: String, body: String)] = []
    nonisolated(unsafe) static var status = 200
    nonisolated(unsafe) static var answer = "{}"

    static func reset(status: Int = 200, answer: String = "{}") {
        lock.lock()
        seen = []
        self.status = status
        self.answer = answer
        lock.unlock()
    }

    static func recorded() -> [(line: String, body: String)] {
        lock.lock()
        defer { lock.unlock() }
        return seen
    }

    override static func canInit(with request: URLRequest) -> Bool { request.url?.host == "models-routes.test" }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        var body = Data()
        if let stream = request.httpBodyStream {
            stream.open()
            var buffer = [UInt8](repeating: 0, count: 4096)
            while stream.hasBytesAvailable {
                let count = stream.read(&buffer, maxLength: buffer.count)
                if count <= 0 { break }
                body.append(buffer, count: count)
            }
            stream.close()
        } else if let data = request.httpBody {
            body = data
        }
        var line = "\(request.httpMethod ?? "") \(request.url?.path ?? "")"
        if let query = request.url?.query { line += "?\(query)" }
        Self.lock.lock()
        Self.seen.append((line, String(bytes: body, encoding: .utf8) ?? "<body not UTF-8>"))
        let status = Self.status
        let answer = Self.answer
        Self.lock.unlock()
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(answer.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

@MainActor
@Suite("The Models routes the window's stores call (#6588)", .serialized)
struct ModelsWindowEngineRoutesTests {
    private func client() -> FicheroClient {
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ModelsRoutesEngine.self]
        return FicheroClient(baseURL: URL(string: "https://models-routes.test")!, libraryPath: "/tmp/models-routes.fichero",
                             session: URLSession(configuration: configuration))
    }

    private func windowStore() -> ModelsWindowStore {
        let client = client()
        return ModelsWindowStore(client: client, finder: ModelFinderStore(client: client))
    }

    private let row = ActivityModelEntry(id: "this-mac|Kraken|blla", name: "blla", place: .thisMac, provider: "Kraken")

    @Test func loadSendsTheRowsIdAndReportsItHeld() async {
        ModelsRoutesEngine.reset(answer: #"{"id":"this-mac|Kraken|blla","loaded":true,"freed":[]}"#)
        let store = windowStore()
        #expect(await store.load(row))
        let call = ModelsRoutesEngine.recorded().first
        #expect(call?.line == "POST /api/activity/models/load")
        #expect(call?.body.contains("this-mac|Kraken|blla") == true)
        #expect(store.errorMessage == nil)
    }

    @Test func unloadReportsItLetGoAndARefusalKeepsTheEnginesWords() async {
        ModelsRoutesEngine.reset(answer: #"{"id":"this-mac|Kraken|blla","loaded":false,"freed":["blla"]}"#)
        let store = windowStore()
        #expect(await store.unload(row))
        #expect(ModelsRoutesEngine.recorded().first?.line == "POST /api/activity/models/unload")

        ModelsRoutesEngine.reset(status: 409, answer: #"{"detail":"A page is reading with this model."}"#)
        #expect(await store.unload(row) == false)
        #expect(store.errorMessage == "Could not unload blla: A page is reading with this model.")
    }

    @Test func runSettingsAreReadByIdAndKeptWithNullForAuto() async throws {
        let answer = #"{"id":"this-mac|Kraken|blla","kind":"kraken","settings":{"batch_size":4},"bounds":{"batch_size":["int",1,16]}}"#
        ModelsRoutesEngine.reset(answer: answer)
        let store = windowStore()
        let read = await store.runSettings(of: row)
        #expect(read?.kind == "kraken")
        #expect(ModelsRoutesEngine.recorded().first?.line.hasPrefix("GET /api/activity/models/run-settings?id=") == true)

        ModelsRoutesEngine.reset(answer: answer)
        let kept = await store.setRunSettings(of: row, values: ["batch_size": nil])
        #expect(kept?.id == "this-mac|Kraken|blla")
        let call = try #require(ModelsRoutesEngine.recorded().first)
        #expect(call.line == "PUT /api/activity/models/run-settings")
        #expect(call.body.contains("\"batch_size\":null"))
    }

    @Test func aRefusedRunSettingSaysWhy() async {
        ModelsRoutesEngine.reset(status: 422, answer: #"{"detail":"batch_size must be between 1 and 16."}"#)
        let store = windowStore()
        #expect(await store.setRunSettings(of: row, values: ["batch_size": 99]) == nil)
        #expect(store.errorMessage == "batch_size must be between 1 and 16.")
    }

    @Test func aProbeKeepsTheAccountForItsRow() async {
        ModelsRoutesEngine.reset(answer: #"{"provider_type":"openai","account":"ready","note":"ok","probed_at":"2026-12-15T00:00:00Z"}"#)
        let store = ModelsProvidersStore(service: ProviderAPIService(ficheroClient: client()))
        await store.probe(type: "openai")
        #expect(ModelsRoutesEngine.recorded().first?.line == "POST /api/providers/openai/probe")
        #expect(store.accounts["openai"]?.account == .ready)

        ModelsRoutesEngine.reset(
            answer: #"{"provider_type":"openai","account":"needs-key","note":"no key","probed_at":"2026-12-15T00:00:00Z"}"#)
        await store.readAccount(type: "openai")
        #expect(ModelsRoutesEngine.recorded().first?.line == "GET /api/providers/openai/account")
        #expect(store.accounts["openai"]?.account == .needsKey)
    }

    @Test func theCloudSearchAsksByTextAndKeepsWhatItSkipped() async {
        ModelsRoutesEngine.reset(answer: #"{"items":[],"count":0,"errors":{},"skipped":["anthropic"]}"#)
        let store = ModelsProvidersStore(service: ProviderAPIService(ficheroClient: client()))
        await store.searchCloud("sonnet")
        #expect(ModelsRoutesEngine.recorded().first?.line.hasPrefix("GET /api/providers/search/cloud-models?") == true)
        #expect(ModelsRoutesEngine.recorded().first?.line.contains("q=sonnet") == true)
        #expect(store.cloudSearch?.skipped == ["anthropic"])
    }
}
