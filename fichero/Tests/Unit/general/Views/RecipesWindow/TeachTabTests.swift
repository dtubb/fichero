@testable import Fichero
import Foundation
import Testing

/// `recipes-window.teach.tab`, first cut (#7708).
@MainActor
struct TeachTabTests {
    private func read(_ path: String) throws -> String {
        var root = URL(fileURLWithPath: #filePath)
        for _ in 0..<6 { root.deleteLastPathComponent() }
        return try String(contentsOf: root.appendingPathComponent("fichero/\(path)"), encoding: .utf8)
    }

    @Test func aStepOutsideThisProjectSaysTheOneLine() {
        #expect(!RecipesTeachModel.isUnderProject(stepName: "Find Lines", recipeStepNames: ["Read Each Line"]))
        #expect(RecipesTeachModel.isUnderProject(stepName: "read each line", recipeStepNames: ["Read Each Line"]))
        #expect(RecipesTeachModel.outsideProjectLine == "Teaching uses a project's corrections. Select this step under This Project.")
    }

    @Test func theTabHoldsTheModelCycleTheStartSheetAndTheThreeActions() throws {
        let tab = try read("Views/RecipesWindow/RecipesTeachTab.swift")
        let needles = ["ModelCycleSection(", ".trainingStartSheet(store: store)", "distilTitle", "evaluateTitle",
                       "ActivityWindowSelectionState.monitorWindowID"]
        for needle in needles {
            #expect(tab.contains(needle), "lacks \(needle)")
        }
        #expect(try read("Views/RecipesWindow/RecipesInspectorView.swift").contains("RecipesTeachTab("))
    }
}
