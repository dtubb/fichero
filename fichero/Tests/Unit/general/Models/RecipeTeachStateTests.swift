@testable import Fichero
import Testing

/// The selected step's Teach content (`recipes-window.teach.tab`, `training-window.stage.model-cycle-section`, #8125):
/// what it shows belongs to the step selected, so a new selection starts empty.
struct RecipeTeachStateTests {
    @Test func changingSelectionClearsThePrecedingStepsScoreAndActions() {
        var state = RecipeTeachState()
        state.select(step: "read")
        state.score = "5% error, 4% to 6%"
        state.actions = [.fineTune, .evaluate]

        state.select(step: "names")

        #expect(state.step == "names")
        #expect(state.score == nil)
        #expect(state.actions.isEmpty)
    }

    @Test func selectingTheSameStepAgainKeepsItsScoreAndActions() {
        var state = RecipeTeachState()
        state.select(step: "read")
        state.score = "5% error"
        state.actions = [.distil]

        state.select(step: "read")

        #expect(state.score == "5% error")
        #expect(state.actions == [.distil])
    }
}
