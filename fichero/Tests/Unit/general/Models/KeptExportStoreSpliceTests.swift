//
//  KeptExportStoreSpliceTests.swift
//  FicheroTests
//
//  #8809 — `observable.people-and-library-store-mutators-splice`: a store made by `KeptExportStore.preview`
//  holds the rows it was given, reads no list, and a change to one row (the removal of one export) changes
//  only that row and asks no list request.
//

@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

private final class KeptExportSpliceURLProtocol: URLProtocol {
    nonisolated(unsafe) static var requests: [String] = []

    override static func canInit(with request: URLRequest) -> Bool {
        request.url?.host == "kept-export-splice.test"
    }

    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        guard let url = request.url else { return }
        Self.requests.append("\(request.httpMethod ?? "GET") \(url.path)")
        let response = HTTPURLResponse(
            url: url, statusCode: 200, httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(#"{"removed":true}"#.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

@MainActor
@Suite("KeptExportStore.preview splices", .serialized)
struct KeptExportStoreSpliceTests {

    private static func export(_ id: String) -> Components.Schemas.KeptExport {
        .init(id: id, folder: "/tmp/\(id)", format: .plainText, per: .page, files: [], inTheWay: [], pending: 0,
              lastWritten: nil, keepUpToDate: true)
    }

    @Test("a preview store holds its rows, removes one row, and sends no list request")
    func testPreviewSplicesOneRowWithNoListRequest() async {
        KeptExportSpliceURLProtocol.requests = []
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [KeptExportSpliceURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://kept-export-splice.test")!,
            libraryPath: "/tmp/test.fichero",
            session: URLSession(configuration: configuration)
        )
        let store = KeptExportStore.preview([Self.export("k1"), Self.export("k2")], client: client)

        await store.load()
        #expect(store.exports.map(\.id) == ["k1", "k2"], "a preview reads no engine, so it keeps its rows")
        #expect(KeptExportSpliceURLProtocol.requests.isEmpty)

        _ = await store.remove("k1")

        #expect(store.exports.map(\.id) == ["k2"])
        #expect(KeptExportSpliceURLProtocol.requests.count == 1)
        #expect(KeptExportSpliceURLProtocol.requests.first?.hasPrefix("DELETE ") == true, "only the removal, no list GET")
    }
}
