//
//  KnownLibraryRegistryStoreSpliceTests.swift
//  FicheroTests
//
//  #8809 — `observable.people-and-library-store-mutators-splice`: removing a known library drops its
//  one entry, and noting an opened library adds its one entry; neither re-reads the registry.
//  Through the real `KnownLibraryRegistryStore` on a mock-transported client.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Answers the registry routes and records every request, scoped to this suite's host.
private final class RegistrySpliceURLProtocol: URLProtocol {
    nonisolated(unsafe) static var requests: [String] = []
    nonisolated(unsafe) static var known: [String] = []

    override static func canInit(with request: URLRequest) -> Bool {
        request.url?.host == "registry-splice.test"
    }

    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        guard let url = request.url else { return }
        let method = request.httpMethod ?? "GET"
        Self.requests.append("\(method) \(url.path)")
        let body: String
        switch (method, url.path) {
        case ("GET", "/api/registry"):
            let rows = Self.known.map { #"{"path":"\#($0)"}"# }.joined(separator: ",")
            body = #"{"libraries":[\#(rows)]}"#
        case ("POST", "/api/registry/add"):
            let path = URLComponents(url: url, resolvingAgainstBaseURL: false)?
                .queryItems?.first { $0.name == "path" }?.value ?? ""
            body = #"{"path":"\#(path)"}"#
        default:
            body = #"{"libraries":[]}"#
        }
        let response = HTTPURLResponse(
            url: url, statusCode: 200, httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(body.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

@MainActor
@Suite("KnownLibraryRegistryStore splices", .serialized)
struct KnownLibraryRegistryStoreSpliceTests {

    private static let first = "/Users/Shared/SpliceOne.fichero"
    private static let second = "/Users/Shared/SpliceTwo.fichero"

    /// A store that has read the registry once (the setup read), with the request log then cleared.
    private func loadedStore(known: [String]) async -> KnownLibraryRegistryStore {
        RegistrySpliceURLProtocol.known = known
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [RegistrySpliceURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://registry-splice.test")!,
            libraryPath: nil,
            session: URLSession(configuration: configuration)
        )
        let store = KnownLibraryRegistryStore(apiClient: APIClient(client: client))
        await store.refresh()
        RegistrySpliceURLProtocol.requests = []
        return store
    }

    @Test("remove drops the one entry and sends only the DELETE, with no registry read")
    func testRemoveDropsOneEntryWithNoRefresh() async {
        let store = await loadedStore(known: [Self.first, Self.second])
        #expect(store.libraries.map(\.path) == [Self.first, Self.second])

        await store.remove(path: Self.first)

        #expect(store.libraries.map(\.path) == [Self.second])
        #expect(RegistrySpliceURLProtocol.requests.count == 1)
        #expect(RegistrySpliceURLProtocol.requests.first?.hasPrefix("DELETE /api/registry/") == true)
    }

    @Test("noteOpenedLibrary appends the one new entry and sends only the add, with no registry read")
    func testNoteOpenedLibraryChangesOneEntryWithNoRefresh() async {
        let store = await loadedStore(known: [Self.first])
        #expect(store.libraries.map(\.path) == [Self.first])

        await store.noteOpenedLibrary(url: URL(fileURLWithPath: Self.second), displayName: "Two")

        #expect(store.libraries.map(\.path) == [Self.first, Self.second])
        #expect(RegistrySpliceURLProtocol.requests == ["POST /api/registry/add"])
    }
}
