@testable import Fichero
import XCTest

/// spec: kg-confidence-and-provenance — kg.search.one-field (#4604).
@MainActor
final class GraphSearchModelTests: XCTestCase {
    private let answer = Data("""
    {"query":"ana","counts":{"entity":1,"claim":1,"note":1,"annotation":0},"hits":[
      {"hit_type":"entity","id":"e1","title":"Ana Restrepo","snippet":"a weaver","score":1,"entity_id":"e1","matched_by":"exact"},
      {"hit_type":"claim","id":"c1","title":"Ana was baptised in Lima.","snippet":"baptised","score":0.9,
       "document_id":"d1","matched_by":"folded"},
      {"hit_type":"note","id":"n1","title":"A note","snippet":"","score":0.2}]}
    """.utf8)

    private func sut(fetch: ((String) async throws -> Data)? = nil) -> GraphSearchModel {
        let data = answer
        return GraphSearchModel(fetch: fetch ?? { _ in data })
    }

    func testNamesAndStatementsAreSeparateRowsAndNotesAreLeftOut() async {
        let model = sut()
        model.query = "ana"
        await model.search()
        XCTAssertEqual(model.names.map(\.hitId), ["e1"])
        XCTAssertEqual(model.statements.map(\.hitId), ["c1"])
        XCTAssertEqual(model.statements[0].documentId, "d1")
        XCTAssertEqual(model.statements[0].matchedBy, "folded")
        XCTAssertEqual(model.hits.count, 2)
        XCTAssertNil(model.emptyLine)
    }

    func testTheQueryIsTrimmedAndABlankOneAsksNothing() async {
        var asked: [String] = []
        let data = answer
        let model = GraphSearchModel(fetch: { asked.append($0); return data })
        model.query = "   "
        await model.search()
        XCTAssertTrue(asked.isEmpty)
        XCTAssertEqual(model.phase, .idle)
        model.query = "  ana "
        await model.search()
        XCTAssertEqual(asked, ["ana"])
    }

    func testNothingFoundSaysSo() async {
        let model = sut { _ in Data(#"{"query":"zz","hits":[],"counts":{}}"#.utf8) }
        model.query = "zz"
        await model.search()
        XCTAssertEqual(model.emptyLine, "Nothing found.")
    }

    func testAFailedSearchSaysWhyAndClearsTheRows() async {
        var fail = false
        let data = answer
        let model = GraphSearchModel(fetch: { _ in if fail { throw URLError(.cannotConnectToHost) }; return data })
        model.query = "ana"
        await model.search()
        fail = true
        await model.search()
        XCTAssertTrue(model.hits.isEmpty)
        guard case .failed = model.phase else { return XCTFail("expected a failed search") }
        XCTAssertNotNil(model.emptyLine)
    }

    func testAnAnswerThatIsNotTheRouteShapeIsAFailureNotAnEmptyList() async {
        let model = sut { _ in Data(#"{"nope":1}"#.utf8) }
        model.query = "ana"
        await model.search()
        guard case .failed = model.phase else { return XCTFail("expected a failed search") }
    }
}
