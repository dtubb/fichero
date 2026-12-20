@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// The engine for these tests: only the transport is stubbed; the service and the generated client are the real ones.
private final class ProviderKeyEngine: URLProtocol {
    private static let lock = NSLock()
    nonisolated(unsafe) private static var seen: [String] = []
    nonisolated(unsafe) static var testAnswer = #"{"success":true,"provider_type":"openai","message":"ok","verified":true}"#

    static func reset() {
        lock.lock()
        seen = []
        lock.unlock()
    }

    static func recorded() -> [String] {
        lock.lock()
        defer { lock.unlock() }
        return seen
    }

    override static func canInit(with request: URLRequest) -> Bool { request.url?.host == "provider-key.test" }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let path = request.url?.path ?? ""
        Self.lock.lock()
        Self.seen.append("\(request.httpMethod ?? "") \(path)")
        let answer = Self.testAnswer
        Self.lock.unlock()
        var status = 200
        let json: String
        if path == "/api/providers", request.httpMethod == "POST" {
            // The engine's rule (`validate_provider_config`): a cloud provider is created WITH its key or not at all.
            let body = Self.bodyText(of: request)
            if body.contains("\"api_key\"") {
                json = #"{"id":"p1","name":"OpenRouter","provider_type":"openrouter","api_base":null,"enabled":true,"#
                    + #""sort_order":0,"has_api_key":true,"created_at":"2026-12-18T00:00:00"}"#
            } else {
                status = 400
                json = #"{"detail":"Provider 'openrouter' requires an API key. Get one at: https://openrouter.ai"}"#
            }
        } else if path.hasSuffix("/api-key") {
            json = #"{"status":"stored"}"#
        } else if path.hasSuffix("/test") {
            json = answer
        } else {
            json = #"{"items":[],"count":0}"#
        }
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}

    private static func bodyText(of request: URLRequest) -> String {
        if let data = request.httpBody { return String(bytes: data, encoding: .utf8) ?? "" }
        guard let stream = request.httpBodyStream else { return "" }
        stream.open()
        defer { stream.close() }
        var data = Data()
        var buffer = [UInt8](repeating: 0, count: 4096)
        while stream.hasBytesAvailable {
            let count = stream.read(&buffer, maxLength: buffer.count)
            if count <= 0 { break }
            data.append(buffer, count: count)
        }
        return String(bytes: data, encoding: .utf8) ?? ""
    }
}

/// `models.providers.key-saves-on-paste` (#6588): a pasted key saves after a short pause with no Save button, shows
/// masked with its last four characters, is tested by itself, and is removed with Remove Key.
@MainActor
@Suite("A provider's key saves on paste (#6588)", .serialized)
struct ModelsProviderKeyTests {
    final class KeychainSpy { var keys: [String: String] = [:] }

    private func store(keychain: KeychainSpy) -> ModelsProvidersStore {
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        ProviderKeyEngine.reset()
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ProviderKeyEngine.self]
        let client = FicheroClient(baseURL: URL(string: "https://provider-key.test")!, libraryPath: "/tmp/key.fichero",
                                   session: URLSession(configuration: configuration))
        let service = ProviderAPIService(ficheroClient: client)
        service.storeProviderKey = { key, provider in
            keychain.keys[provider] = key
            return true
        }
        service.removeProviderKey = { provider in
            keychain.keys[provider] = nil
            return true
        }
        let store = ModelsProvidersStore(service: service)
        store.keyPause = .zero
        return store
    }

    @Test func aPastedKeySavesWithoutReturnAndShowsMaskedAndTested() async {
        let keychain = KeychainSpy()
        let store = store(keychain: keychain)
        var emptied = false
        store.keyChanged(type: "openai", key: " SENTINEL-NOT-A-KEY-9f3a ") { emptied = true }
        await store.pendingKeySave?.value
        #expect(keychain.keys["openai"] == "SENTINEL-NOT-A-KEY-9f3a")
        #expect(ProviderKeyEngine.recorded().contains("POST /api/providers/openai/api-key"))
        #expect(emptied)
        #expect(store.savedKeys["openai"] == "••••9f3a")
        #expect(store.keyChecks["openai"] == .works)
        #expect(ModelsProviderPage.checkWords(.works) == "Works")
    }

    /// #8111: the add page's paste creates the provider with its key; a keyless create is the engine's red
    /// "requires an API key" and left a pasted key unseen.
    @Test func aKeyPastedOnTheAddPageAddsTheProviderAndSavesTheKey() async {
        let keychain = KeychainSpy()
        let store = store(keychain: keychain)
        #expect(await store.add(type: "openrouter", key: " SENTINEL-NOT-A-KEY-9f3a "))
        #expect(store.failure == nil)
        #expect(keychain.keys["openrouter"] == "SENTINEL-NOT-A-KEY-9f3a")
        #expect(ProviderKeyEngine.recorded().contains("POST /api/providers"))
    }

    @Test func aNewerEditReplacesThePendingOneSoOnlyTheLastKeySaves() async {
        let keychain = KeychainSpy()
        let store = store(keychain: keychain)
        store.keyPause = .seconds(5)
        store.keyChanged(type: "openai", key: "SENTINEL-FIRST-1111")
        let first = store.pendingKeySave
        store.keyPause = .zero
        store.keyChanged(type: "openai", key: "SENTINEL-SECOND-2222")
        await first?.value
        await store.pendingKeySave?.value
        #expect(keychain.keys["openai"] == "SENTINEL-SECOND-2222")
    }

    @Test func aFailedTestSaysWhyAndTheKeyStaysSaved() async {
        ProviderKeyEngine.testAnswer = #"{"success":false,"provider_type":"openai","message":"Key refused"}"#
        defer { ProviderKeyEngine.testAnswer = #"{"success":true,"provider_type":"openai","message":"ok","verified":true}"# }
        let store = store(keychain: KeychainSpy())
        #expect(await store.saveKey(type: "openai", key: "SENTINEL-NOT-A-KEY-9f3a"))
        #expect(store.keyChecks["openai"] == .failed("Key refused"))
        #expect(ModelsProviderPage.checkWords(.failed("Key refused")) == "Key refused")
        #expect(store.alert == nil)
        #expect(store.savedKeys["openai"] == "••••9f3a")
    }

    @Test func theSavedStateIsReadBackFromTheKeychainAfterAReload() async {
        let store = store(keychain: KeychainSpy())
        store.readKey = { $0 == "openai" ? "SENTINEL-NOT-A-KEY-9f3a" : nil }
        await store.readSavedKey(type: "openai")
        await store.readSavedKey(type: "anthropic")
        #expect(store.savedKeys["openai"] == "••••9f3a")
        #expect(store.savedKeys["anthropic"] == nil)
    }

    @Test func removeKeyClearsTheMaskAndTheKeychain() async {
        let keychain = KeychainSpy()
        let store = store(keychain: keychain)
        #expect(await store.saveKey(type: "openai", key: "SENTINEL-NOT-A-KEY-9f3a"))
        #expect(await store.removeKey(type: "openai"))
        #expect(keychain.keys["openai"] == nil)
        #expect(store.savedKeys["openai"] == nil)
        #expect(store.keyChecks["openai"] == nil)
    }

    /// A key the engine refuses to save is an alert, not a note in the page.
    @Test func aKeyThatCannotBeSavedRaisesTheAlert() async {
        let service = ProviderAPIService(ficheroClient: FicheroClient(baseURL: URL(string: "http://127.0.0.1:1")!,
                                                                      libraryPath: "/tmp/key.fichero"))
        let unreachable = ModelsProvidersStore(service: service)
        #expect(await !unreachable.saveKey(type: "openai", key: "SENTINEL-NOT-A-KEY-9f3a"))
        #expect(unreachable.alert?.title == "The key could not be saved")
        #expect(unreachable.savedKeys["openai"] == nil)
    }

    @Test func anEmptyFieldSavesNothing() async {
        let keychain = KeychainSpy()
        let store = store(keychain: keychain)
        store.keyChanged(type: "openai", key: "   ")
        await store.pendingKeySave?.value
        #expect(keychain.keys.isEmpty)
        #expect(ProviderKeyEngine.recorded().isEmpty)
    }

    @Test func aKeyIsMaskedToItsLastFourAndAShortKeyToDotsAlone() {
        #expect(ModelsProviderRules.masked("sk-abcdefgh1234") == "••••1234")
        #expect(ModelsProviderRules.masked("short") == "••••")
        #expect(ModelsProviderRules.masked("") == nil)
        #expect(ModelsProviderRules.masked(nil) == nil)
    }
}
