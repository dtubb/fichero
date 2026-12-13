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
        .onExitCommand(perform: onDone)
        .task { providerId = await store.providerId(type: row.type) }
        .accessibilityIdentifier("models.addModel.sheet")
    }
}
