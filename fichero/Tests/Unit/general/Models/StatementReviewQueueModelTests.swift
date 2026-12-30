@testable import Fichero
import FicheroAPIClient
import XCTest

/// spec: review-names-and-statements — the statement review queue (#4828).
@MainActor
final class StatementReviewQueueModelTests: XCTestCase {
    private static func queueResponse(_ json: String) -> Components.Schemas.QueueListResponse {
        // swiftlint:disable:next force_try
        try! JSONDecoder().decode(Components.Schemas.QueueListResponse.self, from: Data(json.utf8))
    }

    private let queue = StatementReviewQueueModelTests.queueResponse("""
    {"queue":"unreviewed","total":7,"limit":100,"offset":0,"claims":[
      {"claim_id":"c1","text":"Ana was baptised in Lima.","curation_state":"unreviewed","claim_type":"event",
       "epistemic_status":"asserted","confidence":0.8,"source_document_id":"d1","entity_ids":["e1","e2"],
       "entity_names":["Ana Restrepo","Lima"],"created_at":"2026-01-01T00:00:00Z"},
      {"claim_id":"c2","text":"The mill burned in 1702.","curation_state":"unreviewed","claim_type":"event",
       "epistemic_status":"asserted","confidence":null,"source_document_id":null,"entity_ids":["e3"],
       "entity_names":["The mill"],"created_at":"2026-01-01T00:00:00Z"}]}
    """)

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
            fetch: { _ in Self.queueResponse(#"{"queue":"curated","claims":[],"total":0,"limit":100,"offset":0}"#) },
            transition: { _, _ in })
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
