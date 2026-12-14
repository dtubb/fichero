import FicheroAPIClient
import SwiftUI

/// Add a Model to a cloud provider (`models.providers.add-a-model`, #6588): Settings' own model list for that provider
/// (search, sort, filters), where clicking a model adds it at once. Done closes; Esc closes too.
struct ModelsAddModelSheet: View {
    let row: ModelsProviderRules.Row
    let store: ModelsProvidersStore
    let onDone: () -> Void
    @State private var providerId: String?

    var body: some View {
        VStack(spacing: 0) {
            Text("Add a Model to \(row.name)").font(.headline).padding(.top, 16)
            if let providerId {
                AIModelSelectionView(providerType: row.type, providerId: providerId) {
                    Task { await store.loadChosenModels(type: row.type) }
                }
                .environment(store.service)
            } else {
                ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            HStack {
                Spacer()
                Button("Done", action: onDone)
                    .keyboardShortcut(.defaultAction)
                    .accessibilityIdentifier("models.addModel.done")
            }
            .padding(16)
        }
        .frame(width: 640, height: 520)
        #if os(macOS)
        .onExitCommand(perform: onDone)
        #endif
        .task { providerId = await store.providerId(type: row.type) }
        .accessibilityIdentifier("models.addModel.sheet")
    }
}

#Preview("Add a model to a cloud provider") {
    let row = ModelsProviderRules.rows(
        catalog: [.init(type: "openrouter", name: "OpenRouter", summary: "", isLocal: false, isBuiltin: false, hasKey: true)],
        added: [.init(type: "openrouter", enabled: true, hasKey: true, error: nil)])[0]
    return ModelsAddModelSheet(
        row: row, store: ModelsProvidersStore(service: ProviderAPIService(ficheroClient: FicheroClient(libraryPath: nil)))) {}
}
