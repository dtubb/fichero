import FicheroAPIClient
import SwiftUI

/// One added provider's page in the Models window's detail pane (`models.providers.detail`, #6588): its state, the key
/// (save, replace, remove, test), where it runs and its models. The form has its own width, so how long the words are
/// never decides its layout (#7337).
struct ModelsProviderPage: View {
    let row: ModelsProviderRules.Row
    let store: ModelsProvidersStore
    /// The names of the models the engine lists under this provider.
    let models: [String]
    /// The on-device runtimes' store (`AppState.localInferenceStore`): a managed local runtime's page draws its downloads,
    /// provisioning and services from it. Nil draws none.
    var localInference: LocalInferenceStore?
    @State private var key = ""
    @State private var testResult: String?
    @State private var isWorking = false
    @State private var saveNote: String?
    @FocusState private var keyFocused: Bool

    var body: some View {
        let actions = ModelsProviderRules.keyActions(row)
        Form {
            Section {
                HStack(spacing: 12) {
                    ProviderLogoView(logo: row.logo, color: Components.Schemas.ProviderCatalogResponse.color(named: row.colorName), size: 40)
                    Text(row.name).font(.title2)
                }
                .accessibilityIdentifier("models.provider.header")
            }
            Section {
                LabeledContent("State", value: row.state.words)
                LabeledContent("Where it runs", value: ModelsProviderRules.whereItRuns(row))
            }
            if row.takesKey {
                Section("Key") {
                    SecureField(actions.contains("Replace Key") ? "Paste a new key" : "Paste your API key", text: $key)
                        .focused($keyFocused)
                        .onSubmit { Task { await saveKey() } }
                        .onChange(of: keyFocused) { _, focused in if !focused { Task { await saveKey() } } }
                        .accessibilityIdentifier("models.provider.key")
                    HStack {
                        ForEach(actions.filter { $0 == "Remove Key" || $0 == "Test" }, id: \.self) { action in
                            Button(action) { Task { await perform(action) } }.disabled(isWorking)
                        }
                    }
                    if let saveNote { Text(saveNote).foregroundStyle(.secondary) }
                    if let testResult { Text(testResult).foregroundStyle(.secondary) }
                    if let failure = store.failure { Text(failure).foregroundStyle(.red) }
                }
            }
            if let localInference, ModelsProviderRules.runtimeControls(row) != .none {
                let full = ModelsProviderRules.runtimeControls(row) == .runtimeAndModels
                LocalRuntimeModelsView(store: localInference, providerType: row.type, showRuntime: full, showServices: full,
                                       modelsTitle: "On-Device Models", hidesEmptyCatalog: false)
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
        .task(id: row.type) {
            if ModelsProviderRules.runtimeControls(row) != .none { await localInference?.load() }
        }
        .accessibilityIdentifier("models.provider.page")
    }

    /// Saves the typed key (Return or leaving the field); nothing typed does nothing.
    private func saveKey() async {
        guard !isWorking, ModelsProviderRules.canSave(row, key: key) else { return }
        isWorking = true
        defer { isWorking = false }
        if await store.replaceKey(type: row.type, key: key) {
            key = ""
            saveNote = "Key saved"
            await store.load()
        } else {
            saveNote = nil
        }
    }

    private func perform(_ action: String) async {
        isWorking = true
        defer { isWorking = false }
        switch action {
        case "Remove Key": if await store.removeKey(type: row.type) { testResult = nil; saveNote = nil; await store.load() }
        default: testResult = await store.test(type: row.type)
        }
    }
}

#Preview("An added provider") {
    let row = ModelsProviderRules.rows(
        catalog: [.init(type: "openai", name: "OpenAI", summary: "GPT models in the cloud",
                        isLocal: false, isBuiltin: false, hasKey: true)],
        added: [.init(type: "openai", enabled: true, hasKey: true, error: nil)]
    )[0]
    return ModelsProviderPage(
        row: row,
        store: ModelsProvidersStore(service: ProviderAPIService(ficheroClient: FicheroClient(libraryPath: nil))),
        models: ["gpt-5.5", "gpt-5.5-mini"]
    )
    .frame(width: 640, height: 480)
}
