#if os(macOS)
import FicheroAPIClient
import SwiftUI

/// A recipe's steps in run order (`recipes-window.recipe.steps-in-order`): one row each, a switch, the step's name, its
/// ingredients, its model and place and its score; a missing ingredient or a refused order is a sentence under the step.
/// Switching a step off or on writes through the recipe's own store and the engine (`removed_jobs`, then assemble and save),
/// and the engine refuses to take out a step a later step needs.
struct RecipeStepListView: View {
    let store: RecipeSetupStore
    let title: String

    private var rows: [RecipeStepListModel.Row] {
        let steps = (store.recipe?.steps ?? []).map {
            RecipeStepListModel.StepInput(
                id: $0.id, job: $0.job, title: store.title(of: $0), place: RecipeStepRowView.whereItRuns($0),
                problem: $0.problem?.sentence, canSwitchOff: RecipeSetupStore.canTakeOut($0))
        }
        return RecipeStepListModel.rows(
            steps: steps, removedJobs: store.removedJobs,
            takes: { store.jobs[$0]?.takes ?? [] }, title: { store.title(ofJob: $0) },
            problems: store.recipe?.problems ?? [])
    }

    var body: some View {
        List {
            Text(title).font(.title2.bold())
            ForEach(RecipeStepListModel.recipeSentences(store.recipe?.problems ?? []), id: \.self) { sentence in
                Label(sentence, systemImage: "exclamationmark.triangle").foregroundStyle(.orange)
            }
            ForEach(rows) { row in
                VStack(alignment: .leading, spacing: 2) {
                    HStack(alignment: .firstTextBaseline) {
                        Toggle("", isOn: Binding(get: { row.isOn }, set: { _ in Task { await switchStep(row) } }))
                            .labelsHidden()
                            .accessibilityLabel(row.title)
                            .disabled(row.isOn && !row.canSwitchOff)
                        Text(row.number.map { "\($0) \(row.title)" } ?? row.title)
                            .foregroundStyle(row.isOn ? .primary : .secondary)
                        Spacer()
                        Text(row.ingredients).foregroundStyle(.secondary)
                        Text(row.modelAndPlace).foregroundStyle(.secondary)
                        Text(row.score).foregroundStyle(.secondary)
                    }
                    ForEach(row.sentences, id: \.self) { sentence in
                        Label(sentence, systemImage: "exclamationmark.triangle").font(.callout).foregroundStyle(.orange)
                            .padding(.leading, 28)
                    }
                }
                .accessibilityElement(children: .contain)
                .accessibilityIdentifier("recipes-window.recipe.step.\(row.id)")
            }
        }
        .accessibilityIdentifier("recipes-window.recipe.steps")
        .task {
            await store.loadJobs()
            if store.recipe == nil { await store.loadSaved() }
        }
    }

    private func switchStep(_ row: RecipeStepListModel.Row) async {
        let job = row.isOn ? store.recipe?.steps.first { $0.id == row.id }?.job : String(row.id.dropFirst("off:".count))
        guard let job else { return }
        if row.isOn { store.removedJobs.append(job) } else { store.removedJobs.removeAll { $0 == job } }
        if await store.assemble() { await store.save() }
    }
}

#Preview("A recipe's steps") {
    RecipeStepListView(store: LibraryPreviewFixtures.library.recipeSetupStore, title: "Parish Registers")
        .frame(width: 700, height: 400)
}
#endif
