import Foundation

/// What a step's Teach tab says, apart from any view (`recipes-window.teach.tab`). Teaching uses a project's corrections, so
/// a step outside This Project shows one line.
enum RecipesTeachModel {
    static let outsideProjectLine = "Teaching uses a project's corrections. Select this step under This Project."
    static let fineTuneTitle = "Fine-tune…"
    static let distilTitle = "Distil…"
    static let evaluateTitle = "Evaluate"
    static let noModelLine = "No trained model yet"
    static let runsTitle = "Show in Activity"

    /// The step is under This Project when the project's recipe has a step of that name (`RecipeSetupStore.title(of:)`, #8276).
    static func isUnderProject(stepName: String, recipeStepNames: [String]) -> Bool {
        let wanted = stepName.lowercased()
        return recipeStepNames.contains { $0.lowercased() == wanted }
    }

    /// Why Distil… and Evaluate cannot act yet, or nil when they can. Open item (#7708): no route starts either on a step.
    static func unavailableReason(_ action: String) -> String {
        "\(action) needs the teaching route for a step, which is not built yet."
    }
}
