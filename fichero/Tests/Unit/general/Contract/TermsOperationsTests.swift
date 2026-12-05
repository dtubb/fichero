@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// Scoped to /api/terms so it never intercepts another suite's requests.
private final class TermsMockURLProtocol: URLProtocol {
    nonisolated(unsafe) static var requestHandler: ((URLRequest) throws -> (HTTPURLResponse, Data))?
    override static func canInit(with request: URLRequest) -> Bool {
        request.url?.path.contains("/api/terms") == true
    }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        guard let handler = TermsMockURLProtocol.requestHandler else {
            client?.urlProtocol(self, didFailWithError: URLError(.notConnectedToInternet)); return }
        do { let (response, data) = try handler(request)
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: data); client?.urlProtocolDidFinishLoading(self)
        } catch { client?.urlProtocol(self, didFailWithError: error) }
    }
    override func stopLoading() {}
}

@MainActor
@Suite(.serialized)
struct TermsOperationsTests {
    private func makeService(json: String, expectedPath: String, status: Int = 200) -> ResearchService {
        TermsMockURLProtocol.requestHandler = { request in
            #expect(request.url?.path == expectedPath)
            let response = HTTPURLResponse(
                url: request.url!, statusCode: status, httpVersion: nil,
                headerFields: ["Content-Type": "application/json"]
            )!
            return (response, Data(json.utf8))
        }
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [TermsMockURLProtocol.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://test.fichero")!,
            libraryPath: "/tmp/test.fichero",
            session: URLSession(configuration: configuration)
        )
        return ResearchService(ficheroClient: client)
    }

    @Test("loadVocabulary reads GET /api/terms/vocabulary and decodes each term's count")
    func vocabularyDecodes() async throws {
        defer { TermsMockURLProtocol.requestHandler = nil }
        let json = """
        {"kind":"transcription","words_read":10,"lines_read":3,"too_unsure_to_count":0,"term_count":1,"waits_for":[],
         "terms":[{"term":"viuda","count":4,"rate_per_thousand":400.0,"documents":2,
                   "forms":["viuda"],"lines":{"term":"viuda"}}]}
        """
        let service = makeService(json: json, expectedPath: "/api/terms/vocabulary")
        let vocabulary = try await service.loadVocabulary()
        #expect(vocabulary.terms.count == 1)
        #expect(vocabulary.terms[0].term == "viuda")
        #expect(vocabulary.terms[0].count == 4)
    }

    @Test("loadConcordance reads GET /api/terms/concordance and decodes the total and its rows")
    func concordanceDecodes() async throws {
        defer { TermsMockURLProtocol.requestHandler = nil }
        let json = """
        {"kind":"transcription","term":"viuda","window":6,"count":5,"too_unsure_to_count":0,"waits_for":[],
         "rows":[{"segment_id":"s1","document_id":"d1","left":["la"],"term":"viuda","right":["dijo"],
                  "position":1,"order":0}]}
        """
        let service = makeService(json: json, expectedPath: "/api/terms/concordance")
        let concordance = try await service.loadConcordance(term: "viuda", limit: 1)
        #expect(concordance.count == 5)
        #expect(concordance.rows.count == 1)
        #expect(concordance.rows[0].segmentId == "s1")
    }

    @Test("a refused set throws the engine's own words, which the Words view shows")
    func refusalKeepsTheEngineText() async throws {
        defer { TermsMockURLProtocol.requestHandler = nil }
        let json = """
        {"detail":"nope is not a live document of this project"}
        """
        let service = makeService(json: json, expectedPath: "/api/terms/vocabulary", status: 404)
        do {
            _ = try await service.loadVocabulary(folderId: "nope")
            Issue.record("a 404 must throw")
        } catch let error as APIError {
            guard case .httpError(let statusCode, let message) = error else {
                Issue.record("expected httpError, got \(error)"); return
            }
            #expect(statusCode == 404)
            #expect(message == "nope is not a live document of this project")
        }
    }

    @Test("loadForms reads GET /api/terms/forms and decodes a proposal with its method")
    func formsDecodes() async throws {
        defer { TermsMockURLProtocol.requestHandler = nil }
        let json = """
        {"kind":"transcription","too_unsure_to_count":2,
         "method":{"name":"spelling-fold","version":1,"describes":"spellings that differ in case or accent"},
         "forms":[{"form":"viuda","count":3,"state":"proposed","term":"viuda","lines":{"term":"viuda"}}],
         "proposals":[{"term":"viuda","forms":["viuda","biuda"]}],"accepted":[]}
        """
        let service = makeService(json: json, expectedPath: "/api/terms/forms")
        let forms = try await service.loadForms()
        #expect(forms.tooUnsureToCount == 2)
        #expect(forms.method.name == "spelling-fold")
        #expect(forms.proposals.count == 1)
        #expect(forms.forms[0].state == "proposed")
    }

    @Test("loadWhenAndWhere reads GET /api/terms/when-and-where and keeps the four states apart")
    func whenAndWhereDecodes() async throws {
        defer { TermsMockURLProtocol.requestHandler = nil }
        let json = """
        {"kind":"transcription","term":"viuda","undated_documents":0,"waits_for":{"place":"a place on documents"},
         "periods":[
          {"period":1700,"state":"present","documents":1,"words_read":5,"words_unsure":0,"count":2,
           "rate_per_thousand":400.0,"lines":{"term":"viuda"}},
          {"period":1702,"state":"no_pages_held","documents":0,"words_read":0,"words_unsure":0,"lines":{"term":"viuda"}}]}
        """
        let service = makeService(json: json, expectedPath: "/api/terms/when-and-where")
        let body = try await service.loadWhenAndWhere(term: "viuda")
        #expect(body.periods[0].state == "present")
        #expect(body.periods[1].state == "no_pages_held")
        #expect(body.periods[1].count == nil)
        #expect(body.periods[1].ratePerThousand == nil)
    }
}
