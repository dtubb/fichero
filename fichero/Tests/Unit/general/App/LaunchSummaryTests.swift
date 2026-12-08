@testable import Fichero
import XCTest

/// #7262: one summary line per launch, each step against its budget, slowest first.
final class LaunchSummaryTests: XCTestCase {
    private func launch(frame: Double, spawned: Double, health: Double, ready: Double, front: Double, all: Double) -> LaunchSummary {
        var summary = LaunchSummary()
        _ = summary.record("ContentView first-frame — main content visible", at: frame)
        _ = summary.record("engine spawn returned", at: spawned)
        _ = summary.record("engine bound (health + identity answered)", at: health)
        _ = summary.record("markReady", at: ready)
        _ = summary.record("front library ready", at: front)
        _ = summary.record("all libraries ready", at: all)
        return summary
    }

    func testALaunchInsideItsBudgetsListsEveryStepSlowestFirstWithoutOver() {
        let line = launch(frame: 1200, spawned: 1500, health: 3000, ready: 3500, front: 4500, all: 5100).line()
        XCTAssertEqual(line, "launch summary: all projects 1600/3000 ms, first health 1500/2000 ms, first frame 1200/1500 ms, "
            + "front project 1000/1500 ms, ready 500/1000 ms, engine spawned 300/500 ms")
    }

    func testAStepOverItsBudgetIsMarked() {
        let line = launch(frame: 1200, spawned: 1500, health: 6000, ready: 6500, front: 7000, all: 7500).line()
        XCTAssertTrue(line.hasPrefix("launch summary: first health 4500/2000 ms OVER, "), line)
    }

    func testTheLineIsYieldedOnceAtTheLastMilestone() {
        var summary = LaunchSummary()
        XCTAssertNil(summary.record("markReady", at: 10))
        XCTAssertNotNil(summary.record("all libraries ready", at: 20))
        XCTAssertNil(summary.record("all libraries ready", at: 30))
    }

    func testAStepNeverLoggedIsOver() {
        var summary = LaunchSummary()
        let line = summary.record("all libraries ready", at: 20)
        XCTAssertTrue(line?.contains("first frame not logged/1500 ms OVER") == true, line ?? "nil")
    }
}
