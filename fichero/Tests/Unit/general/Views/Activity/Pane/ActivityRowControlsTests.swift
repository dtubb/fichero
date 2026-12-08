@testable import Fichero
import Testing

/// `activity.pane.row-controls` (#6588, decision 31): the selected or hovered row shows its own Play/Pause and Stop, by its
/// state, through the one verb list; nothing it does not allow, nothing its worded button already offers.
struct ActivityRowControlsTests {
    @Test("a running row offers Pause and Stop; a paused one Stop beside its Continue button; a done one nothing")
    func byState() {
        let running = ActivityPaneFixture.row("r", .running)
        #expect(running.paneButton == .verb(.pause))
        #expect(running.rowControls == [.stop], "Pause is its worded button already")
        let waiting = ActivityPaneFixture.row("w", .waiting)
        #expect(Set(waiting.rowControls + [waiting.paneButton].compactMap { if case .verb(let verb) = $0 { verb } else { nil } })
            .isSuperset(of: [.pause, .stop]))
        let paused = ActivityPaneFixture.row("p", .paused)
        #expect(paused.rowControls.contains(.stop) && !paused.rowControls.contains(.pause))
        #expect(ActivityPaneFixture.row("d", .done).rowControls.isEmpty)
    }

    @Test("a row with no job takes no control")
    func noJob() {
        #expect(ActivityPaneFixture.row("x", .running, jobId: nil).rowControls.isEmpty)
    }
}

/// #7330: State's buttons drew over the Steps text. The State column is as wide as its glyph, its eye and its small controls at
/// the least, the cell clips to its column, and a column empty for every row is hidden.
struct ActivityStateStepsLayoutTests {
    typealias Column = ActivityPane.Column

    @Test("at the minimum width the State column holds its glyph, the eye and the two small controls; Steps keeps its own width")
    func stateHoldsItsControlsAtTheMinimum() {
        let content = Column.glyphWidth + 2 * Column.controlWidth + 3 * Column.cellSpacing
        #expect(Column.stateMinWidth >= content)
        #expect(Column.trailMinWidth > 0)
        #expect(Column.stateMinWidth + Column.trailMinWidth <= 2 * 240, "both fit the default pane at their minimums")
    }

    @Test("a column empty for every row is hidden, and one a single row fills is not")
    func emptyColumnsAreHidden() {
        var run = ActivityPaneFixture.row("r", .done, kind: .run, children: [ActivityPaneFixture.page("p", .done, doc: "a")])
        let empty = ActivityPane.emptyColumns(in: [run])
        #expect(empty.isSuperset(of: [.model, .tokens, .toFinish, .lane, .runsOn]))
        run.children?[0].model = "Kraken"
        #expect(!ActivityPane.emptyColumns(in: [run]).contains(.model), "a deep row's cell counts")
    }
}
