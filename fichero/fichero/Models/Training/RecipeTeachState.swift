import Foundation

/// What the Teach content shows for the one selected step (`recipes-window.teach.tab`, #8125): its score in words and
/// the actions on offer. Both belong to the step selected, so selecting another step clears them. Pure.
struct RecipeTeachState: Equatable {
    enum Action: Equatable {
        case fineTune, distil, evaluate, useThis
    }

    private(set) var step: String?
    var score: String?
    var actions: [Action] = []

    mutating func select(step newStep: String?) {
        guard newStep != step else { return }
        step = newStep
        score = nil
        actions = []
    }
}
