@testable import Fichero
import XCTest

/// #7262: one summary line per launch, each step against its budget, slowest first.
final class LaunchSummaryTests: XCTestCase {
    private func launch(_ times: [Double]) -> LaunchSummary {
        let names = ["ContentView first-frame — main content visible", "engine spawn returned",
                     "engine bound (health + identity answered)", "markReady", "front library ready", "all libraries ready"]
        var summary = LaunchSummary()
        for (name, elapsed) in zip(names, times) { _ = summary.record(name, atMs: elapsed) }
        return summary
    }

    func testALaunchInsideItsBudgetsListsEveryStepSlowestFirstWithoutOver() {
        let line = launch([1200, 1500, 3000, 3500, 4500, 5100]).line()
        XCTAssertEqual(line, "launch summary: all projects 1600/3000 ms, first health 1500/2000 ms, first frame 1200/1500 ms, "
            + "front project 1000/1500 ms, ready 500/1000 ms, engine spawned 300/500 ms")
    }

    func testAStepOverItsBudgetIsMarked() {
        let line = launch([1200, 1500, 6000, 6500, 7000, 7500]).line()
        XCTAssertTrue(line.hasPrefix("launch summary: first health 4500/2000 ms OVER, "), line)
    }

    func testTheLineIsYieldedOnceAtTheLastMilestone() {
        var summary = LaunchSummary()
        XCTAssertNil(summary.record("markReady", atMs: 10))
        XCTAssertNotNil(summary.record("all libraries ready", atMs: 20))
        XCTAssertNil(summary.record("all libraries ready", atMs: 30))
    }

    func testAStepNeverLoggedIsOver() {
        var summary = LaunchSummary()
        let line = summary.record("all libraries ready", atMs: 20)
        XCTAssertTrue(line?.contains("first frame not logged/1500 ms OVER") == true, line ?? "nil")
    }
}
