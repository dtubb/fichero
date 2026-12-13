import SwiftUI

/// A cloud provider's models on its page (`models.providers.add-a-model`, #6588): the models the person chose there, with
/// the Mac's + / − beneath. + opens Add a Model; − or Delete removes the selected ones.
struct ModelsChosenModelsSection: View {
    let row: ModelsProviderRules.Row
    let store: ModelsProvidersStore
    @State private var selection: Set<String> = []
    @State private var adds = false

    var body: some View {
        let models = store.chosenModels[row.type] ?? []
        Section("Models") {
            List(selection: $selection) {
                ForEach(models, id: \.id) { model in
                    Text(model.name).tag(model.id)
                }
            }
            .frame(minHeight: 120)
            .overlay {
                if models.isEmpty {
                    Text("No model chosen yet. Add one with the + button.").foregroundStyle(.secondary)
                }
            }
            .onDeleteCommand(perform: remove)
            .accessibilityIdentifier("models.provider.models")
            HStack(spacing: 2) {
                Button { adds = true } label: { Image(systemName: "plus") }
                    .help("Add a model")
                    .accessibilityIdentifier("models.provider.models.add")
                Button(action: remove) { Image(systemName: "minus") }
                    .disabled(selection.isEmpty)
                    .help("Remove the selected model")
                    .accessibilityIdentifier("models.provider.models.remove")
                Spacer()
            }
            .buttonStyle(.borderless)
        }
        .task(id: row.type) { await store.loadChosenModels(type: row.type) }
        .sheet(isPresented: $adds) { ModelsAddModelSheet(row: row, store: store) { adds = false } }
    }

    private func remove() {
        let ids = selection
        guard !ids.isEmpty else { return }
        selection = []
        Task { await store.removeChosenModels(type: row.type, ids: ids) }
    }
}
