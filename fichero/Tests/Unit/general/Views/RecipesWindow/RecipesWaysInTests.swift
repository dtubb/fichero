@testable import Fichero
import Foundation
import Testing

/// `recipes-window.way-in.*` (Step 1.3): each way in asks for the Recipes window on its row.
@MainActor
struct RecipesWaysInTests {
    private func read(_ path: String) throws -> String {
        var root = URL(fileURLWithPath: #filePath)
        for _ in 0..<6 { root.deleteLastPathComponent() }
        return try String(contentsOf: root.appendingPathComponent("fichero/\(path)"), encoding: .utf8)
    }

    @Test func eachWayInOpensTheWindowOnItsRow() throws {
        let id = UUID()
        #expect(RecipesWindowModel.recipeRow(libraryId: id) == .recipe(id.uuidString))
        let request = RecipesWindowRequest.shared
        _ = request.take()
        let before = request.count
        request.show(RecipesWindowModel.recipeRow(libraryId: id))
        request.show(RecipesWindowModel.recipeRow(libraryId: id))
        #expect(request.count == before + 2)  // the same row twice still opens the window
        #expect(request.take() == .recipe(id.uuidString))

        let ways: [(file: String, needles: [String])] = [
            ("App/Menus/FocusedCommands/FocusedCommandButtons+Recipe.swift",
             ["Button(\"Edit Recipe…\")", "recipeRow(libraryId: projectId)"]),
            ("Views/Onboarding/RecipeSetupInspectorSections.swift", ["Button(\"Edit…\")", "recipeRow(libraryId: library.id)"]),
            ("Views/Inspector/Project/ProjectInspector.swift", ["Button(\"Edit…\")", "recipeRow(libraryId: library.id)"]),
            ("Views/Onboarding/RecipeReadyFields.swift", ["Button(\"Open in the Editor\")"]),
            ("Views/Onboarding/FirstRun/FirstRunWindow+Recipe.swift", ["dismiss()", "RecipesWindowRequest.shared.show(.step(stepId))"]),
            ("Views/Shell/Toolbar/WorkflowBar.swift", ["Edit Instructions…"]),
            ("Views/Activity/Pane/ActivityPaneView+Table.swift", ["Button(\"Show in Recipes\")"]),
            ("Views/ModelsWindow/Cards/ModelsCardInspector.swift", ["Button(\"Show Step\")", "card.trainedForStep"])
        ]
        for way in ways {
            let source = try read(way.file)
            for needle in way.needles { #expect(source.contains(needle), "\(way.file) lacks \(needle)") }
            if way.file != "Views/Onboarding/RecipeReadyFields.swift" {
                #expect(source.contains("openWindow(id: RecipesWindowModel.windowID)") || way.file.hasSuffix("WorkflowBar.swift"),
                        "\(way.file) does not open the window")
            }
        }
        #expect(try read("App/Menus/PageAndProjectMenuCommands.swift").contains("FocusedEditRecipeButton()"))
    }
}
