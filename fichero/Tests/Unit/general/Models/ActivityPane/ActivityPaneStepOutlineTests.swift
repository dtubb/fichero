//
//  ActivityPaneStepOutlineTests.swift — `activity.run.outline-current-row` (#7224, #7118): a run opens to its steps, a step
//  to its files; done files fold under a count; the row working now is found; a failed file keeps its reason.
//

@testable import Fichero
import Foundation
import Testing

struct ActivityPaneStepOutlineTests {
    typealias Fix = ActivityPaneFixture

    private func threeFileRun(_ phases: [ActivityMonitorRow.Phase], runPhase: ActivityMonitorRow.Phase) -> ActivityMonitorRow {
        let files = zip(["a", "b", "c"], phases).map { Fix.page("read-\($0)", $1, doc: $0) }
        var run = Fix.row("run", runPhase, kind: .run, name: "Read letters", children: [
            Fix.row("read", runPhase, kind: .step, name: "Read", done: phases.filter { $0 == .done }.count, total: 3, children: files)
        ])
        run.stepsDone = runPhase == .done ? 1 : 0
        run.stepsTotal = 1
        return run
    }

    @Test("mid-step: the run says 0 of 1 steps, the step opens to a folded '1 done' and the two files left; the working one is current")
    func midStep() throws {
        let rows = ActivityPane.stepOutline([threeFileRun([.done, .running, .waiting], runPhase: .running)])
        let run = try #require(rows.first)
        #expect(ActivityPane.progressLine(run) == "0 of 1 steps")
        let step = try #require(run.children?.first)
        #expect(step.kind == .step && step.done == 1 && step.total == 3)
        let shown = try #require(step.children)
        #expect(shown.map(\.name) == ["1 done", "Page b", "Page c"])
        #expect(shown[0].isFoldOfDone && shown[0].children?.map(\.documentId) == ["a"])
        #expect(ActivityPane.currentRowId(in: rows) == "run|file:b")
        #expect(ActivityPane.ancestors(of: "run|file:b", in: rows) == ["run", "read"])
    }

    @Test("at the end: 1 of 1 steps, the three files listed with nothing folded, nothing current")
    func atTheEnd() throws {
        let rows = ActivityPane.stepOutline([threeFileRun([.done, .done, .done], runPhase: .done)])
        let run = try #require(rows.first)
        #expect(ActivityPane.progressLine(run) == "1 of 1 steps")
        let files = try #require(run.children?.first?.children)
        #expect(files.map(\.documentId) == ["a", "b", "c"] && files.allSatisfy { !$0.isFoldOfDone })
        #expect(ActivityPane.currentRowId(in: rows) == nil)
    }

    @Test("a failed file keeps its reason on its row and stays out of the fold")
    func failedStaysVisible() throws {
        var run = threeFileRun([.done, .failed, .running], runPhase: .running)
        run.children?[0].children?[1].reason = "no lines found"
        let shown = try #require(ActivityPane.stepOutline([run]).first?.children?.first?.children)
        let failed = try #require(shown.first { $0.phase == .failed })
        #expect(failed.reason == "no lines found")
    }
}
