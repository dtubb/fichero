//
//  ModelComparisonStoreTests.swift
//  FicheroTests
//
//  Unit tests for ModelComparisonStore (#1863 — observable data layer).
//  Verifies the store wraps ModelComparisonService as its single transport and
//  forwards the observable comparison state, so the two comparison views never
//  touch the endpoint directly.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

@MainActor
struct ModelComparisonStoreTests {

    /// A freshly constructed store forwards the transport's empty initial state.
    /// This is the pure, offline-safe wiring check: the store builds without a
    /// backend and exposes the service's published properties read-through.
    @Test("Fresh store forwards the transport's empty state")
    func freshStoreForwardsEmptyState() {
        let store = ModelComparisonStore()

        #expect(store.isComparing == false)
        #expect(store.lastResult == nil)
        #expect(store.history.isEmpty)
        #expect(store.presets.isEmpty)
        #expect(store.availableModels.isEmpty)
        #expect(store.error == nil)
    }

    /// The store shares the injected service instance — confirming the store is a
    /// thin accessor over one transport rather than spinning up its own hidden
    /// endpoint client.
    @Test("Store uses the injected service as its transport")
    func storeUsesInjectedService() {
        let service = ModelComparisonService()
        let store = ModelComparisonStore(service: service)

        #expect(store.service === service)
    }

    /// `selectResult` is a no-op when the id is nil or absent from history, so a
    /// stray selection can never crash or fabricate a `lastResult`.
    @Test("selectResult ignores nil and unknown ids")
    func selectResultIgnoresUnknownIds() {
        let store = ModelComparisonStore()

        store.selectResult(id: nil)
        #expect(store.lastResult == nil)

        store.selectResult(id: "does-not-exist")
        #expect(store.lastResult == nil)
    }
}

/// Answers the comparison history with the next status in `statuses`, and counts the asks.
private final class HistoryEngine: URLProtocol {
    private static let lock = NSLock()
    nonisolated(unsafe) private static var statuses: [Int] = []
    nonisolated(unsafe) private static var asks = 0

    static func reset(_ next: [Int]) { lock.lock(); statuses = next; asks = 0; lock.unlock() }
    static func count() -> Int { lock.lock(); defer { lock.unlock() }; return asks }

    override static func canInit(with request: URLRequest) -> Bool { request.url?.host == "history.test" }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        Self.lock.lock()
        Self.asks += 1
        let status = Self.statuses.isEmpty ? 200 : Self.statuses.removeFirst()
        Self.lock.unlock()
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data((status == 200 ? "{\"history\":[]}" : "{}").utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

@MainActor
@Suite("ModelComparison history load", .serialized)  // the stub engine counts asks in shared statics
struct ModelComparisonHistoryLoadTests {
    private func store(statuses: [Int]) -> ModelComparisonStore {
        HistoryEngine.reset(statuses)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [HistoryEngine.self]
        let client = FicheroClient(baseURL: URL(string: "https://history.test")!,
                                   session: URLSession(configuration: configuration))
        return ModelComparisonStore(service: ModelComparisonService(client: client))
    }

    /// engine.launch.library-lists-load-on-demand: the history is asked for once.
    @Test("loadHistoryIfNeeded asks the engine once")
    func loadsOnce() async {
        let store = store(statuses: [200, 200])
        await store.loadHistoryIfNeeded()
        await store.loadHistoryIfNeeded()
        #expect(store.historyLoaded)
        #expect(HistoryEngine.count() == 1)
    }

    /// A failed load is not a loaded history: the next ask retries.
    @Test("a failed load is retried on the next ask")
    func retriesAfterAFailure() async {
        let store = store(statuses: [500, 200])
        await store.loadHistoryIfNeeded()
        #expect(!store.historyLoaded)
        await store.loadHistoryIfNeeded()
        #expect(store.historyLoaded)
        #expect(HistoryEngine.count() == 2)
    }
}
