import FicheroAPIClient
import SwiftUI

/// A cloud provider's models on its page (`models.providers.add-a-model`, `models.cards.one-card-view`, #6588): the models
/// the person chose there as cards, with what each ran today, and the Mac's + / − beneath. + opens Add a Model; − or
/// Delete removes the selected one.
struct ModelsChosenModelsSection: View {
    let row: ModelsProviderRules.Row
    let store: ModelsProvidersStore
    /// The models answer's rows of this provider: what each chosen model ran here today.
    let today: [ActivityModelEntry]
    @Binding var selection: ModelsCard?
    @State private var adds = false

    var body: some View {
        let cards = (store.chosenModels[row.type] ?? []).map { chosen in
            ModelsCardRules.withToday(ModelsCardRules.card(chosen, provider: row), row: today.first { $0.name == chosen.modelId })
        }
        ModelsCardGrid(cards: cards, selection: $selection, add: { adds = true }, remove: remove,
                       emptyWords: "No model chosen yet. Add one with the + button.")
            .task(id: row.type) { await store.loadChosenModels(type: row.type) }
            .sheet(isPresented: $adds) { ModelsAddModelSheet(row: row, store: store) { adds = false } }
    }

    private func remove(_ removal: ModelsCard.Removal) {
        guard case .chosen(let id) = removal else { return }
        Task { await store.removeChosenModels(type: row.type, ids: [id]) }
    }
}

#Preview("A cloud provider's models") {
    let row = ModelsProviderRules.rows(
        catalog: [.init(type: "anthropic", name: "Anthropic", summary: "", isLocal: false, isBuiltin: false, hasKey: true)],
        added: [.init(type: "anthropic", enabled: true, hasKey: true, error: nil)])[0]
    return Form {
        ModelsChosenModelsSection(
            row: row, store: ModelsProvidersStore(service: ProviderAPIService(ficheroClient: FicheroClient(libraryPath: nil))),
            today: [], selection: .constant(nil))
    }
    .formStyle(.grouped)
    .frame(width: 520, height: 240)
}
