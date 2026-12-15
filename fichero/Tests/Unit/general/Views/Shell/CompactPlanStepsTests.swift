@testable import Fichero
import XCTest

/// The compact drill of a research folder and the swipe order as a pure table
/// (`research.ios.drill-then-swipe`, #6965).
final class CompactPlanStepsTests: XCTestCase {
    func testSwipeOrderIsLeadsSearchesSourcesStagedChanges() {
        XCTAssertEqual(
            CompactPlanView.allCases,
            [.leads, .searches, .sources, .staged, .changes]
        )
    }

    func testPlanPushesLeads() {
        XCTAssertEqual(CompactPlanSteps.openPlan(), .plan(.leads))
    }

    func testSwipeWalksTheFiveViewsAndStopsAtBothEnds() {
        var step = CompactPlanSteps.openPlan()
        var seen = [step]
        while let next = CompactPlanSteps.swipe(from: step, toward: true) {
            step = next
            seen.append(step)
        }
        XCTAssertEqual(seen, CompactPlanView.allCases.map { .plan($0) })
        XCTAssertNil(CompactPlanSteps.swipe(from: .plan(.changes), toward: true))
        XCTAssertNil(CompactPlanSteps.swipe(from: .plan(.leads), toward: false))
        XCTAssertEqual(CompactPlanSteps.swipe(from: .plan(.sources), toward: false), .plan(.searches))
    }

    func testOnlyAPlanListSwipes() {
        for step in [CompactPlanStep.folderItems, .rowDetail(.sources), .source] {
            XCTAssertNil(CompactPlanSteps.swipe(from: step, toward: true), "\(step)")
            XCTAssertNil(CompactPlanSteps.swipe(from: step, toward: false), "\(step)")
        }
    }

    func testARowPushesDetailAndADocumentRowPushesItsSource() {
        for view in CompactPlanView.allCases {
            XCTAssertEqual(CompactPlanSteps.openRow(in: view, isDocument: false), .rowDetail(view))
            XCTAssertEqual(CompactPlanSteps.openRow(in: view, isDocument: true), .source)
        }
    }
}
