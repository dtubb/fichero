import SwiftUI

/// One added provider's page in the Models window's detail pane (`models.providers.detail`, #6588): its state, the key
/// (save, replace, remove, test), where it runs and its models. The form has its own width, so how long the words are
/// never decides its layout (#7337).
struct ModelsProviderPage: View {
    let row: ModelsProviderRules.Row
    let store: ModelsProvidersStore
    /// The names of the models the engine lists under this provider.
    let models: [String]
    @State private var key = ""
    @State private var testResult: String?
    @State private var isWorking = false

    var body: some View {
        let actions = ModelsProviderRules.keyActions(row)
        Form {
            Section {
                LabeledContent("State", value: row.state.words)
                LabeledContent("Where it runs", value: ModelsProviderRules.whereItRuns(row))
            }
            if row.takesKey {
                Section("Key") {
                    SecureField(actions.contains("Replace Key") ? "Paste a new key" : "Paste your API key", text: $key)
                        .accessibilityIdentifier("models.provider.key")
                    HStack {
                        ForEach(actions, id: \.self) { action in
                            Button(action) { Task { await perform(action) } }
                                .disabled(isWorking || (action != "Remove Key" && action != "Test" && !typed))
                        }
                    }
                    if let testResult { Text(testResult).foregroundStyle(.secondary) }
                    if let failure = store.failure { Text(failure).foregroundStyle(.red) }
                }
            }
            Section("Models") {
                if models.isEmpty {
                    Text("None listed yet.").foregroundStyle(.secondary)
                }
                ForEach(models, id: \.self) { Text($0) }
            }
        }
        .formStyle(.grouped)
        .frame(maxWidth: 560)
        .frame(maxWidth: .infinity)
        .navigationTitle(row.name)
        .accessibilityIdentifier("models.provider.page")
    }

    private var typed: Bool { ModelsProviderRules.canSave(row, key: key) }

    private func perform(_ action: String) async {
        isWorking = true
        defer { isWorking = false }
        switch action {
        case "Remove Key": if await store.removeKey(type: row.type) { testResult = nil }
        case "Test": testResult = await store.test(type: row.type)
        default: if await store.replaceKey(type: row.type, key: key) { key = "" }
        }
    }
}
