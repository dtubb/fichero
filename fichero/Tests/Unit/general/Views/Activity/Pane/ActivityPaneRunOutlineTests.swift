//
//  ActivityPaneRunOutlineTests.swift — `activity.run.outline-current-row`, `activity.run.failed-page-inline` (#7118): the
//  opened run's outline model: the current row revealed, done rows folded under a count, a failed page's verbs.
//

@testable import Fichero
import Foundation
import Testing

struct ActivityPaneRunOutlineTests {
    private static var run: ActivityMonitorRow {
        let fix = ActivityPaneFixture.self
        let pages = (1 ... 4).map { fix.page("p\($0)", .done, doc: "d\($0)") }
            + [fix.page("p5", .running, doc: "d5"), fix.page("p6", .waiting, doc: "d6"), fix.page("p7", .failed, doc: "d7")]
        return fix.row("run", .running, kind: .run, name: "Letters", children: [
            fix.row("prep", .done, kind: .step, name: "Prepare", children: [fix.page("prep-p1", .done, doc: "d1")]),
            fix.row("find", .running, kind: .step, name: "Find Lines", children: pages, done: 4, total: 7)
        ])
    }

    @Test("the working page is the current row, and revealing it expands its step and its run")
    func currentRowRevealed() throws {
        let run = Self.run
        #expect(ActivityRunOutline.current(in: run)?.id == "p5")
        #expect(ActivityRunOutline.revealing(run, scrolledAway: false) == ["run", "find"])
        #expect(ActivityRunOutline.revealing(run, scrolledAway: true).isEmpty, "scrolled away: no reveal")
    }

    @Test("done pages fold under one count; the working, waiting and failed pages stay as rows")
    func doneRowsFold() {
        let lines = ActivityRunOutline.lines(of: Self.run, expanded: ["run", "find"])
        #expect(lines.contains(.doneFold(parent: "find", count: 4, depth: 2)))
        let rows = lines.compactMap { line -> String? in if case let .row(id, _, _) = line { return id } else { return nil } }
        #expect(rows == ["run", "prep", "find", "p5", "p6", "p7"])
        #expect(lines.contains(.row(id: "p5", depth: 2, isCurrent: true)))
        let open = ActivityRunOutline.lines(of: Self.run, expanded: ["run", "find"], openFolds: ["find"])
        #expect(!open.contains { if case .doneFold = $0 { true } else { false } })
    }

    @Test("a collapsed run lists only itself")
    func collapsed() {
        #expect(ActivityRunOutline.lines(of: Self.run, expanded: []) == [.row(id: "run", depth: 0, isCurrent: false)])
    }

    @Test("a failed page offers Retry and Show Page; a done page none")
    func failedPageVerbs() throws {
        let find = try #require(Self.run.children?.last)
        let failed = try #require(find.children?.first { $0.id == "p7" })
        let done = try #require(find.children?.first { $0.id == "p1" })
        #expect(ActivityRunOutline.verbs(of: failed) == ["Retry", "Show Page"])
        #expect(ActivityRunOutline.verbs(of: done).isEmpty)
    }
}
