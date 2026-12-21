@testable import Fichero
import Foundation
import Testing

/// `recipes-window.recipe.steps-in-order` (Step 2.1).
@MainActor
struct RecipeDetailTests {
    private typealias Step = (id: String, job: String, title: String, place: String?, problem: String?, canSwitchOff: Bool)

    private let steps: [Step] = [
        (id: "lines", job: "find-lines", title: "Find Lines", place: "On this Mac · Kraken", problem: nil, canSwitchOff: false),
        (id: "read", job: "read", title: "Read Each Line", place: nil, problem: nil, canSwitchOff: true)
    ]
    private let takes: [String: [String]] = ["find-lines": ["page_image"], "read": ["line_readings|page_reading"]]

    @Test func theStepsAreRowsInRunOrderWithIngredientsPlaceAndScore() {
        let rows = RecipeStepListModel.rows(steps: steps, removedJobs: [], takes: { takes[$0] ?? [] },
                                            title: { $0 }, problems: [])
        #expect(rows.map(\.number) == [1, 2])
        #expect(rows.map(\.title) == ["Find Lines", "Read Each Line"])
        #expect(rows.map(\.ingredients) == ["Page image", "Line readings or page reading"])
        #expect(rows.map(\.modelAndPlace) == ["On this Mac · Kraken", "The project's choice"])
        #expect(rows.map(\.score) == ["Not scored", "Not scored"])
        #expect(rows.map(\.canSwitchOff) == [false, true])
    }

    @Test func aMissingIngredientIsASentenceUnderTheStep() {
        let problems = ["step 2 (Read Each Line) needs a reading, which no earlier step gives"]
        let rows = RecipeStepListModel.rows(steps: steps, removedJobs: [], takes: { takes[$0] ?? [] },
                                            title: { $0 }, problems: problems)
        #expect(rows[0].sentences.isEmpty)
        #expect(rows[1].sentences == ["Step 2 needs a reading, which no earlier step gives."])
    }

    @Test func aRefusedOrderShowsTheChecksSentence() {
        let problems = ["The cloud spending cap is a number of dollars, 0 or more."]
        let rows = RecipeStepListModel.rows(steps: steps, removedJobs: [], takes: { _ in [] }, title: { $0 }, problems: problems)
        #expect(rows.allSatisfy(\.sentences.isEmpty))
        #expect(RecipeStepListModel.recipeSentences(problems) == problems)
    }

    @Test func aStepsOwnProblemIsAlsoASentenceUnderIt() {
        var own = steps
        own[1].problem = "No model reads this script."
        let rows = RecipeStepListModel.rows(steps: own, removedJobs: [], takes: { _ in [] }, title: { $0 }, problems: [])
        #expect(rows[1].sentences == ["No model reads this script."])
    }

    @Test func aStepSwitchedOffIsARowWithNoNumber() {
        let rows = RecipeStepListModel.rows(steps: steps, removedJobs: ["translate", "read"], takes: { _ in [] },
                                            title: { "Title of \($0)" }, problems: [])
        #expect(rows.count == 3)  // "read" is still a step, so only "translate" is added
        #expect(rows[2].isOn == false)
        #expect(rows[2].number == nil)
        #expect(rows[2].title == "Title of translate")
    }

    @Test func theEditorOpensARecipeAsItsStepList() throws {
        var root = URL(fileURLWithPath: #filePath)
        for _ in 0..<6 { root.deleteLastPathComponent() }
        let editor = try String(contentsOf: root.appendingPathComponent("fichero/Views/RecipesWindow/RecipesEditorView.swift"), encoding: .utf8)
        #expect(editor.contains("RecipeStepListView("))
    }
}
