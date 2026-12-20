import SwiftUI

/// The selected step's Teach content (`recipes-window.teach.tab`, `training-window.stage.model-cycle-section`, #8125):
/// the step's start-sheet facts and its Model Cycle section, drawn from the answers for that one step. The Recipes
/// window's Teach tab hosts it; the model Inspector and the start sheet draw the same two parts.
struct RecipeTeachContent: View {
    let state: RecipeTeachState
    let startSheet: TrainingStartSheetFacts?
    let startSheetNote: String?
    let cycle: ModelCycleFacts?
    let cycleNote: String?
    let isTakingOffer: Bool
    let takeOffer: () -> Void
    let fineTune: TrainedModelMenuTarget?

    var body: some View {
        Form {
            TrainingStartSheetSections(facts: startSheet, hasNote: startSheetNote != nil)
            ModelCycleSection(
                facts: cycle, note: cycleNote, isTaking: isTakingOffer, take: takeOffer, fineTune: fineTune
            )
        }
        .formStyle(.grouped)
        .id(state.step)
    }
}
