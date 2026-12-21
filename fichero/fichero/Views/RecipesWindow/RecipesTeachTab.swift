#if os(macOS)
import SwiftUI

/// The Inspector's Teach tab for a step (`recipes-window.teach.tab`, first cut #7708): the model cycle section and the start
/// sheet that were in the trained model's Inspector, with Fine-tune…, Distil… and Evaluate; its runs are Activity's rows.
struct RecipesTeachTab: View {
    let library: LibraryManager.LibraryReference
    let stepName: String
    @State private var modelId: String?
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        let store = library.trainedModelsStore
        let recipe = library.recipeSetupStore
        let names = (recipe.recipe?.steps ?? []).map { recipe.title(of: $0) }
        Form {
            if !RecipesTeachModel.isUnderProject(stepName: stepName, recipeStepNames: names) {
                Text(RecipesTeachModel.outsideProjectLine).foregroundStyle(.secondary)
            } else if let id = modelId ?? store.models.first?.id {
                if store.models.count > 1 {
                    Picker("Model", selection: Binding(get: { id }, set: { modelId = $0 })) {
                        ForEach(store.models, id: \.id) { Text($0.name).tag($0.id) }
                    }
                }
                ModelCycleSection(
                    facts: store.cycles[id], note: store.cycleNotes[id], isTaking: store.takingOffer.contains(id),
                    take: { Task { await store.takeOffer(id) } },
                    fineTune: TrainedModelMenuTarget.make(modelId: id, store: store))
                    .task(id: id) { await store.loadCycle(id) }
                Section {
                    Button(RecipesTeachModel.distilTitle) {}
                        .disabled(true).help(RecipesTeachModel.unavailableReason("Distil"))
                    Button(RecipesTeachModel.evaluateTitle) {}
                        .disabled(true).help(RecipesTeachModel.unavailableReason("Evaluate"))
                    Button(RecipesTeachModel.runsTitle) { openWindow(id: ActivityWindowSelectionState.monitorWindowID) }
                }
            } else {
                Text(RecipesTeachModel.noModelLine).foregroundStyle(.secondary)
            }
        }
        .formStyle(.grouped)
        .task { await store.loadModels() }
        .trainingStartSheet(store: store)
        .accessibilityIdentifier("recipes-window.teach.tab")
    }
}

#Preview("The Teach tab outside This Project") {
    RecipesTeachTab(library: LibraryPreviewFixtures.library, stepName: "Read Each Line")
        .frame(width: 320, height: 420)
}
#endif
