@testable import Fichero
import Testing

/// `segment-actions.run-step-on-selection` (#6069): the menu item names the step and counts what is selected, and the
/// menu is offered only with a selection and steps to run. What breaks without these: a Run Step item that does not say
/// what it will run on, or a menu on nothing.
@Suite("Run Step on the selected segments (#6069)")
struct RunStepOnSegmentsTests {
    @Test("the item names the step and the count of segments")
    func itemTitle() {
        #expect(RunStepOnSegmentsMenu.itemTitle(step: "Read", count: 2) == "Run Read on 2 segments")
        #expect(RunStepOnSegmentsMenu.itemTitle(step: "Translate", count: 1) == "Run Translate on 1 segment")
    }

    @Test("the items menu on pages names the step and counts pages the same way")
    func itemsTitle() {
        #expect(RunStepAgainOnSelectionMenu.itemTitle(step: "Read", count: 3) == "Run Read on 3 pages")
        #expect(RunStepAgainOnSelectionMenu.itemTitle(step: "Read", count: 1) == "Run Read on 1 page")
    }

    @Test("steps with the same name are told apart by their own steps, and a unique name stays bare (#7327)")
    func duplicateNames() {
        let steps: [(name: String, steps: [String])] = [
            (name: "Transcribe", steps: ["htr"]),
            (name: "Review the Reading", steps: ["review", "verify"]),
            (name: "Review the Reading", steps: ["review"]),
            (name: "Modernizacion", steps: ["modernize"]),
            (name: "Modernizacion", steps: ["modernize"])
        ]
        #expect(RunStepAgainOnSelectionMenu.distinctNames(steps) == [
            "Transcribe", "Review the Reading (review, verify)", "Review the Reading (review)",
            "Modernizacion (modernize, 1 of 2)", "Modernizacion (modernize, 2 of 2)"
        ])
    }

    @Test("the item names keep the list's order: a recipe with A, C, B is offered A, C, B (#8116)")
    func namesKeepTheListsOrder() {
        let steps: [(name: String, steps: [String])] = [(name: "A", steps: ["a"]), (name: "C", steps: ["c"]), (name: "B", steps: ["b"])]
        #expect(RunStepAgainOnSelectionMenu.distinctNames(steps) == ["A", "C", "B"])
    }

    @Test("the menu is Run Step, as on every surface, and shown on every selection, steps or not")
    func offered() {
        #expect(RunStepOnSegmentsMenu.title == RunStepAgainOnSelectionMenu.title)
        #expect(RunStepOnSegmentsMenu.isOffered(ids: ["a"]))
        #expect(!RunStepOnSegmentsMenu.isOffered(ids: []))
        // The same menu as on pages (#7223): the offer depends on the selection only, so a project with no step listed
        // still gets Run Step…, never no menu (#7327).
    }
}
