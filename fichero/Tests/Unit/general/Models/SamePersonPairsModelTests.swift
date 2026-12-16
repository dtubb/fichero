@testable import Fichero
import XCTest

/// spec: review-names-and-statements — the same-person pair review (#5340).
@MainActor
final class SamePersonPairsModelTests: XCTestCase {
    private let pairs = Data("""
    {"count":2,"items":[
      {"id":"p1","survivor_entity_id":"e1","candidate_entity_id":"e2","survivor_name":"Ana Restrepo",
       "candidate_name":"Ana R.","survivor_type":"person","candidate_type":"person","score":0.91,
       "method":"name-similarity","reason":"same spelling key","created_at":"2026-12-01T00:00:00Z"},
      {"id":"p2","survivor_entity_id":"e3","candidate_entity_id":"e4","survivor_name":"Juan Pérez",
       "candidate_name":"Juan Perez","survivor_type":"person","candidate_type":"person","score":0.8,
       "method":"embedding","reason":null,"created_at":"2026-12-02T00:00:00Z"}]}
    """.utf8)

    private func sut(
        decide: @escaping (SamePersonPair, SamePersonPairsModel.Decision) async throws -> Void = { _, _ in }
    ) -> SamePersonPairsModel {
        let data = pairs
        return SamePersonPairsModel(fetch: { data }, decide: decide)
    }

    func testThePairsAreReadWithTheirEvidence() async {
        let model = sut()
        await model.load()
        XCTAssertEqual(model.pairs.map(\.id), ["p1", "p2"])
        XCTAssertEqual(model.pairs[0].reason, "same spelling key")
        XCTAssertNil(model.pairs[1].reason)
        XCTAssertEqual(model.pairs[0].method, "name-similarity")
        XCTAssertNil(model.emptyLine)
    }

    func testSamePersonAndDifferentCallTheDecisionAndLeaveTheList() async {
        var seen: [String] = []
        let model = sut { pair, decision in seen.append("\(pair.id):\(decision)") }
        await model.load()
        await model.decide(model.pairs[0], .same)
        await model.decide(model.pairs[0], .different)
        XCTAssertEqual(seen, ["p1:same", "p2:different"])
        XCTAssertTrue(model.pairs.isEmpty)
        XCTAssertEqual(model.emptyLine, "No names are waiting to be checked.")
    }

    func testARefusedDecisionKeepsThePairAndSaysWhy() async {
        let model = sut { _, _ in throw URLError(.badServerResponse) }
        await model.load()
        await model.decide(model.pairs[0], .same)
        XCTAssertEqual(model.pairs.count, 2)
        XCTAssertNotNil(model.decisionError)
    }

    func testNotSureSetsThePairAsideWithoutCallingTheEngine() async {
        var called = false
        let model = sut { _, _ in called = true }
        await model.load()
        model.notSure(model.pairs[0])
        XCTAssertEqual(model.visiblePairs.map(\.id), ["p2"])
        model.notSure(model.pairs[1])
        XCTAssertEqual(model.emptyLine, "The rest are set aside as not sure.")
        XCTAssertFalse(called)
    }

    func testAFailedReadSaysWhyAndALaterReadRecovers() async {
        var fail = true
        let data = pairs
        let model = SamePersonPairsModel(
            fetch: { if fail { throw URLError(.cannotConnectToHost) }; return data }, decide: { _, _ in })
        await model.load()
        guard case .failed = model.phase else { return XCTFail("expected a failed read") }
        XCTAssertNotNil(model.emptyLine)
        fail = false
        await model.load()
        XCTAssertEqual(model.pairs.count, 2)
    }
}
