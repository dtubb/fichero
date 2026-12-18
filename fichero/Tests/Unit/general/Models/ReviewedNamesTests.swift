@testable import Fichero
import FicheroAPIClient
import Foundation
import Testing

/// The Models window's reviewed-names view (`kg.teach.precision-from-review-decisions`, #5545, #7758): what the engine
/// answers per maker is worded as it came, and a maker with none of its names reviewed reads "not reviewed".
private final class ReviewedNamesEngine: URLProtocol {
    override static func canInit(with request: URLRequest) -> Bool { request.url?.host == "reviewed-names.test" }
    override static func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let note = "of the reviewed, not of all"
        func maker(_ kind: String, _ provider: String, _ version: String, _ category: String, _ counts: String) -> String {
            #"{"kind":"\#(kind)","provider":"\#(provider)","model":"m","prompt_version":\#(version),"run_id":null,"#
                + #""category":"\#(category)",\#(counts),"note":"\#(note)"}"#
        }
        let reviewed = #""status":"reviewed""#
        let spacy = maker("name", "spacy", "null", "person",
                          #""verified":8,"curated":0,"rejected":2,"merged":0,"#
                          + #""unreviewed":0,"reviewed":10,"precision":0.8,\#(reviewed)"#)
        let openai = maker("name", "openai", #""v2""#, "person",
                           #""verified":0,"curated":0,"rejected":0,"merged":0,"#
                           + #""unreviewed":1,"reviewed":0,"precision":null,"status":"not reviewed""#)
        let claim = maker("statement", "openai", "null", "statement",
                          #""verified":0,"curated":3,"rejected":1,"merged":0,"#
                          + #""unreviewed":0,"reviewed":4,"precision":0.75,\#(reviewed)"#)
        let json = #"{"makers":[\#(spacy),\#(openai),\#(claim)]}"#
        let response = HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil,
                                       headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(json.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

@MainActor
@Suite("The reviewed names view, the app's half (#7758)", .serialized)
struct ReviewedNamesTests {
    private func client() -> FicheroClient {
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ReviewedNamesEngine.self]
        return FicheroClient(
            baseURL: URL(string: "https://reviewed-names.test")!, libraryPath: "/tmp/reviewed-names.fichero",
            session: URLSession(configuration: configuration)
        )
    }

    @Test("8 verified and 2 rejected read 80% of 10 with the engine's words; an unreviewed maker reads not reviewed")
    func figures() async {
        let model = ReviewedNames.Model()
        await model.load(using: client())
        #expect(model.errorMessage == nil)
        #expect(model.rows.count == 2, "names only: the statement row is not shown here")
        let first = model.rows[0]
        #expect(first.maker == "spacy · m · no prompt version")
        #expect(first.kind == "person")
        #expect(first.figure == "80% of 10 reviewed")
        #expect(first.caveat == "of the reviewed, not of all")
        let second = model.rows[1]
        #expect(second.maker == "openai · m · v2")
        #expect(second.figure == "not reviewed")
        #expect(second.caveat == nil)
    }
}
