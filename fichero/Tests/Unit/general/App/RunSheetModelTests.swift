@testable import Fichero
import Testing

/// `segment-actions.run-sheet-from-the-outline` and `segment-actions.input-reading-is-chosen-and-says-what-it-read` (#7112).
@Suite("The run sheet's model (#7112)")
struct RunSheetModelTests {
    @Test("the reading choices start with the current reading, then each level with its count")
    func readingChoices() {
        let list = RunInputReadingChoice.list(levels: [
            .init(id: "modernised", title: "Modernised", have: 3, total: 5), .init(id: "expanded", title: "Expanded")
        ])
        #expect(list.map(\.title) == ["Current reading", "Modernised (3 of 5)", "Expanded"])
        #expect(list.map(\.value) == [nil, "modernised", "expanded"])
    }

    @Test("a cloud model shows its price per million tokens; unpriced says so; local has none")
    func cost() {
        let priced = SharedModelPricing(inputPerMillion: 3, outputPerMillion: 15.5)
        let line = RunSheetCost.line(isLocal: false, pricing: priced)
        #expect(line.contains(3.0.formatted(.currency(code: "USD"))) && line.contains(15.5.formatted(.currency(code: "USD"))))
        #expect(line.contains("per million tokens"))
        #expect(RunSheetCost.line(isLocal: false, pricing: nil).contains("no price"))
        #expect(RunSheetCost.line(isLocal: true, pricing: priced) == "Runs on this Mac: no cost.")
    }

    @Test("segments send segments and the reading; pages send a redo over documents")
    func request() {
        let seg = RunSheetRequest(steps: ["a"], scope: .segments(["s1"]), inputReading: "modernised", model: "p/m")
        #expect(seg.segments == ["s1"] && seg.documents == nil && seg.redo.isEmpty)
        let pages = RunSheetRequest(steps: ["a"], scope: .pages(["p1", "p2"]), inputReading: nil, model: nil)
        #expect(pages.segments == nil && pages.documents == ["p1", "p2"] && pages.redo == ["a"])
        #expect(!pages.scope.choosesInputReading && seg.scope.choosesInputReading)
    }
}
