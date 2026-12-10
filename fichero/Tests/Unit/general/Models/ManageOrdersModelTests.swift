@testable import Fichero
import XCTest

/// The Manage Orders sheet's rules (`source.editor.orders.managed-in-one-sheet`, #7109): rename commits, delete is
/// disabled with a reason, Set as Default badges the row, the Outline rows are the sheet's rows.
@MainActor
final class ManageOrdersModelTests: XCTestCase {
    private func model() -> ManageOrdersModel {
        ManageOrdersModel(orders: [
            ReadingOrderSummary(id: "w", name: "as-written", kind: "as-written", entryCount: 3, isDefault: true),
            ReadingOrderSummary(id: "m", name: "mine", kind: "imposed", entryCount: 3),
            ReadingOrderSummary(id: "i", name: "from the file", kind: "imposed", provenanceKind: "external_import", entryCount: 2)
        ])
    }

    func testRenameCommitsATrimmedNameAndNothingElse() {
        let model = model()
        XCTAssertEqual(model.renameParams("m", to: "  the editor's order "), ["order_id": "m", "name": "the editor's order"])
        XCTAssertNil(model.renameParams("m", to: "mine"), "the same name sends nothing")
        XCTAssertNil(model.renameParams("m", to: "   "), "a blank name sends nothing")
        XCTAssertNil(model.renameParams("w", to: "other"), "the as-written order keeps its name")
    }

    func testDeleteIsDisabledOnTheAsWrittenOrderWithItsReason() {
        let model = model()
        XCTAssertEqual(model.deleteDisabledReason("w"), "The as-written order is the page's own order and cannot be deleted")
        XCTAssertNil(model.deleteDisabledReason("m"))
        XCTAssertEqual(model.deleteDisabledReason(nil), "Select an order")
    }

    func testSetAsDefaultBadgesTheRowAndNoOther() {
        let after = model().settingDefault("m")
        XCTAssertEqual(after.rows.filter(\.isDefault).map(\.id), ["m"])
    }

    func testRowsSayWhereEachOrderCameFromAndHowManyEntriesItHolds() {
        let rows = model().rows
        XCTAssertEqual(rows.map(\.origin), ["as written", "made by hand", "imported"])
        XCTAssertEqual(rows.map(\.count), [3, 3, 2])
        XCTAssertEqual(rows.map(\.nameEditable), [false, true, true])
    }

    func testAFreshNameIsOneNoOrderHas() {
        XCTAssertEqual(model().freshName("New Order"), "New Order")
        XCTAssertEqual(model().freshName("mine"), "mine 2")
    }

    func testReorderMovesTheRowAndSendsEveryOrderOnce() {
        let moved = model().reorder(documentId: "d", from: IndexSet(integer: 2), to: 1)
        XCTAssertEqual(moved, .init(documentId: "d", orderIds: ["w", "i", "m"]))
        let down = model().reorder(documentId: "d", from: IndexSet(integer: 0), to: 3)
        XCTAssertEqual(down.orderIds, ["m", "i", "w"])
    }

    func testContinuationSentencesAndChangeTargetReason() {
        let out = ManageOrdersModel.Continuation(
            orderId: "f", orderName: "body", outgoing: true, entryId: "e", fromSegmentId: "a", toSegmentId: "b",
            fromPageId: "p1", toPageId: "p2", fromPageName: "3r", toPageName: "3v", fromKind: "region",
                  fromNumber: 3, toKind: "region", toNumber: 1
        )
        XCTAssertEqual(out.sentence, "Region 3 → continues on 3v, Region 1")
        XCTAssertEqual(out.changeTargetReason, "Open 3v to change where it arrives")
        let incoming = ManageOrdersModel.Continuation(
            orderId: "f", orderName: "body", outgoing: false, entryId: "e", fromSegmentId: "a", toSegmentId: "b",
            fromPageId: "p1", toPageId: "p2", fromPageName: "3r", toPageName: "3v", fromKind: "region",
                  fromNumber: 3, toKind: "region", toNumber: 1
        )
        XCTAssertEqual(incoming.sentence, "Region 1 ← continues from 3r, Region 3")
        XCTAssertNil(incoming.changeTargetReason)
    }

    func testMovingARowUpOrDownSendsTheSameReorderAsADrag() {
        XCTAssertEqual(model().moving("i", by: -1, documentId: "d"), .init(documentId: "d", orderIds: ["w", "i", "m"]))
        XCTAssertEqual(model().moving("w", by: 1, documentId: "d"), .init(documentId: "d", orderIds: ["m", "w", "i"]))
        XCTAssertNil(model().moving("w", by: -1, documentId: "d"))
        XCTAssertNil(model().moving("m", by: 1, documentId: "d"))
    }

    func testTheOutlineRowsAreTheSheetsRows() {
        var model = model()
        model.flows = .init(continuations: [
            .init(orderId: "f", orderName: "body", outgoing: true, entryId: "e", fromSegmentId: "a", toSegmentId: "b",
                  fromPageId: "p1", toPageId: "p2", fromPageName: "3r", toPageName: "3v", fromKind: "region",
                  fromNumber: 3, toKind: "region", toNumber: 1)
        ])
        XCTAssertEqual(model.outlineLines, [
            "as-written · as written · Default", "mine · made by hand", "from the file · imported",
            "Region 3 → continues on 3v, Region 1"
        ])
    }
}
