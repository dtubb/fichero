@testable import Fichero
import XCTest

/// spec: review-names-and-statements — the statement review queue (#4828).
@MainActor
final class StatementReviewQueueModelTests: XCTestCase {
    private let queue = Data("""
    {"queue":"unreviewed","total":7,"limit":100,"offset":0,"claims":[
      {"claim_id":"c1","text":"Ana was baptised in Lima.","curation_state":"unreviewed",
       "entity_names":["Ana Restrepo","Lima"],"confidence":0.8},
      {"claim_id":"c2","text":"The mill burned in 1702.","curation_state":"unreviewed","entity_names":["The mill"]}]}
    """.utf8)

    private struct Moved: Equatable { let claim: String; let state: StatementQueueState }

    private func sut(
        transition: @escaping (StatementQueueItem, StatementQueueState) async throws -> Void = { _, _ in }
    ) -> StatementReviewQueueModel {
        let data = queue
        return StatementReviewQueueModel(fetch: { _ in data }, transition: transition)
    }

    func testTheQueueReadsItsRowsAndTheEngineTotal() async {
        let model = sut()
        await model.load()
        XCTAssertEqual(model.items.map(\.claimId), ["c1", "c2"])
        XCTAssertEqual(model.total, 7)
        XCTAssertEqual(model.items[0].entityNames, ["Ana Restrepo", "Lima"])
        XCTAssertNil(model.emptyLine)
    }

    func testTheFilterMatchesTextOrNames() async {
        let model = sut()
        await model.load()
        model.filter = "lima"
        XCTAssertEqual(model.visibleItems.map(\.claimId), ["c1"])
        model.filter = "mill"
        XCTAssertEqual(model.visibleItems.map(\.claimId), ["c2"])
        model.filter = "zzz"
        XCTAssertEqual(model.emptyLine, "No statements match the filter.")
    }

    func testAnEmptyQueueSaysSo() async {
        let model = StatementReviewQueueModel(
            fetch: { _ in Data(#"{"queue":"curated","claims":[],"total":0}"#.utf8) }, transition: { _, _ in })
        model.queue = .curated
        await model.load()
        XCTAssertEqual(model.emptyLine, "Nothing in Accepted.")
    }

    func testAReadFailureIsSaidInline() async {
        let model = StatementReviewQueueModel(fetch: { _ in throw URLError(.cannotConnectToHost) },
                                              transition: { _, _ in })
        await model.load()
        XCTAssertTrue(model.emptyLine?.hasPrefix("Couldn't read the queue") == true)
    }

    func testAMoveLeavesTheListAndCountsDown() async {
        var moved: [Moved] = []
        let model = sut(transition: { item, state in moved.append(Moved(claim: item.claimId, state: state)) })
        await model.load()
        await model.move(model.items[0], to: .curated)
        XCTAssertEqual(moved, [Moved(claim: "c1", state: .curated)])
        XCTAssertEqual(model.items.map(\.claimId), ["c2"])
        XCTAssertEqual(model.total, 6)
        XCTAssertEqual(model.statusMessage, "Accepted: Ana was baptised in Lima.")
    }

    func testARefusedMoveKeepsTheRowAndRaisesAnAlert() async {
        let model = sut(transition: { _, _ in throw URLError(.badServerResponse) })
        await model.load()
        await model.move(model.items[0], to: .rejected)
        XCTAssertEqual(model.items.count, 2)
        XCTAssertTrue(model.decisionError?.hasPrefix("Couldn't move this statement to Rejected") == true)
    }

    func testTheTransitionParamsUseTheEnginesFieldNames() throws {
        let data = try JSONEncoder().encode(ClaimTransitionParams(claimId: "c1", toState: "curated"))
        let json = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
        XCTAssertEqual(json["claim_id"] as? String, "c1")
        XCTAssertEqual(json["to_state"] as? String, "curated")
    }
}
