import FicheroAPIClient
import SwiftUI

/// One added provider's page in the Models window's detail pane (`models.providers.detail`, #6588): its state, the key
/// (saved as it is pasted, tested by itself, removed with ⌫ or its menu), where it runs and its models. The form has its
/// own width, so how long the words are never decides its layout (#7337).
struct ModelsProviderPage: View {
    let row: ModelsProviderRules.Row
    let store: ModelsProvidersStore
    /// The models answer's rows of this provider (`ModelsProviderRules.models(of:in:)`): what each ran here today.
    let rows: [ActivityModelEntry]
    /// The on-device runtimes' store (`AppState.localInferenceStore`): a managed local runtime's page draws its downloads,
    /// provisioning and services from it. Nil draws none.
    var localInference: LocalInferenceStore?
    /// The card the Inspector shows (`models.cards.one-card-view`).
    var selection: Binding<ModelsCard?> = .constant(nil)
    @State private var key = ""

    var body: some View {
        Form {
            Section {
                ModelsProviderHeader(row: row)
                ModelsProviderAboutHeader(row: row)
            }
            Section {
                LabeledContent("State", value: row.state.words)
                LabeledContent("Where it runs", value: ModelsProviderRules.whereItRuns(row))
            }
            if row.takesKey {
                keySection
            }
            if let localInference, ModelsProviderRules.runtimeControls(row) == .runtimeAndModels {
                LocalRuntimeModelsView(store: localInference, providerType: row.type, showRuntime: true, showServices: true,
                                       showsCatalog: false)
            }
            if row.takesKey {
                ModelsChosenModelsSection(row: row, store: store, today: rows, selection: selection)
            } else {
                ModelsCardGrid(cards: localCards, selection: selection, remove: removeLocal,
                               emptyWords: "No model for \(row.name) on this Mac yet.")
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

    /// A runtime's models as cards: its catalog's (downloaded, built in or to download) where the app manages it, else the
    /// models answer's rows (Apple Intelligence, a local server, the search embedders).
    private var localCards: [ModelsCard] {
        guard let localInference, ModelsProviderRules.runtimeControls(row) != .none else {
            return rows.map { ModelsCardRules.card($0, madeBy: row.madeBy) }
        }
        return ModelsCardRules.sorted(localInference.catalog.filter { $0.providerType.rawValue == row.type }.map { entry in
            ModelsCardRules.withToday(ModelsCardRules.card(entry, madeBy: row.madeBy),
                                      row: rows.first { $0.modelId == entry.modelId || $0.name == entry.modelId })
        })
    }

    private func removeLocal(_ removal: ModelsCard.Removal) {
        guard case .localModel(let id) = removal else { return }
        Task { await localInference?.deleteModel(modelId: id) }
    }

    /// The key: a paste or an edit saves it after a short pause and shows it masked, with its test's result at the row's end;
    /// ⌫ on the empty field or the field's menu removes it; a key that cannot be saved is the window's alert (`store.alert`,
    /// drawn by the sidebar) (`models.providers.key-saves-on-paste`).
    private var keySection: some View {
        let saved = row.state != .needsKey
        let mask = store.savedKeys[row.type] ?? (saved ? "••••" : nil)
        return Section("API Key") {
            HStack {
                SecureField("API Key", text: $key, prompt: Text(mask ?? "Paste your API key"))
                    .labelsHidden()
                    .onChange(of: key) { _, typed in store.keyChanged(type: row.type, key: typed) { key = "" } }
                    .onKeyPress(.delete) {
                        guard saved, key.isEmpty else { return .ignored }
                        Task { await store.removeKey(type: row.type) }
                        return .handled
                    }
                    .contextMenu {
                        ForEach(ModelsProviderRules.keyActions(row), id: \.self) { action in
                            Button(action) { Task { await store.removeKey(type: row.type) } }
                        }
                    }
                    .accessibilityIdentifier("models.provider.key")
                if saved, let check = store.keyChecks[row.type] {
                    if check == .testing {
                        ProgressView().controlSize(.small)
                    } else {
                        Text(Self.checkWords(check)).foregroundStyle(check.isFailure ? .red : .secondary)
                    }
                }
            }
        }
        .task(id: row.type) { await store.readSavedKey(type: row.type) }
    }

    /// The saved key's test result, at the end of its row: "Works", or the provider's short reason.
    nonisolated static func checkWords(_ check: ModelsProvidersStore.KeyCheck) -> String {
        switch check {
        case .testing: "Checking…"
        case .works: "Works"
        case .notVerified: "Not checked by the provider"
        case .failed(let why): why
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
        rows: []
    )
    .frame(width: 640, height: 480)
}
