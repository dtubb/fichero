@testable import Fichero
import XCTest

/// spec: kg-predictions — `kg.predict.inspector-suggested-section`, `kg.predict.decide-in-place-with-undo` (#7369).
@MainActor
final class SuggestedLinksModelTests: XCTestCase {
    private let predictions = Data("""
    {"items":[
      {"subject_id":"a","predicate":"godparent_of","object_id":"c","score":0.4},
      {"subject_id":"a","predicate":"kin_of","object_id":"b","score":0.9},
      {"subject_id":"a","predicate":"served","object_id":"d","score":0.1}],"count":3}
    """.utf8)

    private struct Review { let id, relation, target, state: String }

    private func reviews(_ rows: [Review]) -> Data {
        let items = rows.map {
            #"{"id":"\#($0.id)","source_entity_id":"a","relation":"\#($0.relation)","#
                + #""target_entity_id":"\#($0.target)","state":"\#($0.state)"}"#
        }
        return Data(#"{"items":[\#(items.joined(separator: ","))],"count":\#(items.count)}"#.utf8)
    }

    private func model(
        reviews: Data = Data(#"{"items":[],"count":0}"#.utf8),
        decide: @escaping (SuggestedLink, SuggestionDecision, String?) async throws -> Void = { _, _, _ in }
    ) -> SuggestedLinksModel {
        let data = predictions
        return SuggestedLinksModel(predictions: { _ in data }, reviews: { reviews }, decide: decide)
    }

    func testRowsAreStrongestFirstWithAHeaderCount() async {
        let sut = model()
        await sut.load(entityId: "a")
        XCTAssertEqual(sut.rows.map(\.objectId), ["b", "c", "d"])
        XCTAssertEqual(sut.rows.map(\.rank), [1, 2, 3])
        XCTAssertEqual(sut.header, "Suggested (3)")
        XCTAssertNil(sut.emptyLine)
    }

    func testDecidedTriplesStayOutAndPendingOrDeferredStayInWithTheirReview() async {
        let sut = model(reviews: reviews([
            Review(id: "r1", relation: "kin_of", target: "b", state: "rejected"),
            Review(id: "r2", relation: "godparent_of", target: "c", state: "pending"),
            Review(id: "r3", relation: "served", target: "d", state: "deferred")
        ]))
        await sut.load(entityId: "a")
        XCTAssertEqual(sut.rows.map(\.objectId), ["c", "d"])
        XCTAssertEqual(sut.rows.map(\.reviewId), ["r2", "r3"])
    }

    func testNoPredictionsSaysNothingIsSuggested() async {
        let sut = SuggestedLinksModel(
            predictions: { _ in Data(#"{"items":[],"count":0}"#.utf8) },
            reviews: { Data(#"{"items":[],"count":0}"#.utf8) }, decide: { _, _, _ in })
        await sut.load(entityId: "a")
        XCTAssertEqual(sut.emptyLine, "Nothing suggested for this name.")
        XCTAssertEqual(sut.header, "Suggested")
    }

    func testALoadFailureIsSaidInline() async {
        let sut = SuggestedLinksModel(
            predictions: { _ in throw URLError(.cannotConnectToHost) }, reviews: { Data() }, decide: { _, _, _ in })
        await sut.load(entityId: "a")
        XCTAssertTrue(sut.emptyLine?.hasPrefix("Couldn't read suggestions") == true)
        XCTAssertTrue(sut.rows.isEmpty)
    }

    func testADecisionRemovesTheRowAndPassesTheReason() async {
        struct Seen { let object: String; let decision: SuggestionDecision; let note: String? }
        var seen: [Seen] = []
        let sut = model(decide: { link, decision, note in
            seen.append(Seen(object: link.objectId, decision: decision, note: note))
        })
        await sut.load(entityId: "a")
        await sut.decide(sut.rows[0], as: .rejected, note: "Wrong person")
        XCTAssertEqual(sut.rows.map(\.objectId), ["c", "d"])
        XCTAssertEqual(seen.count, 1)
        XCTAssertEqual(seen[0].object, "b")
        XCTAssertEqual(seen[0].decision, .rejected)
        XCTAssertEqual(seen[0].note, "Wrong person")
    }

    func testARefusedDecisionKeepsTheRowAndRaisesAnAlert() async {
        let sut = model(decide: { _, _, _ in throw URLError(.badServerResponse) })
        await sut.load(entityId: "a")
        await sut.decide(sut.rows[0], as: .accepted)
        XCTAssertEqual(sut.rows.count, 3)
        XCTAssertTrue(sut.decisionError?.hasPrefix("Couldn't accept this suggestion") == true)
    }

    func testTheVerbsAreTheSameWordsEverywhere() {
        let verbs = [SuggestionDecision.accepted, .rejected, .deferred].map(\.verb)
        XCTAssertEqual(verbs, ["Accept", "Reject", "Not Now"])
    }
}
