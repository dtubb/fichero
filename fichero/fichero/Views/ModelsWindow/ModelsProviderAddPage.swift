import FicheroAPIClient
import SwiftUI

/// The add flow of one provider, in the Models window's detail pane (`models.providers.add`, #6588): what it is, what it
/// costs, what it reads, then the key (paste, Save to Keychain, Test) on the same page. The form has its own width, so its
/// layout does not depend on how long the words are (#7337).
struct ModelsProviderAddPage: View {
    let row: ModelsProviderRules.Row
    let store: ModelsProvidersStore
    /// Called once the provider is added, so the pane keeps this page up for the Test that follows.
    let onSaved: () -> Void
    @State private var key = ""
    @State private var testResult: String?
    @State private var isWorking = false
    @State private var saved = false
    @FocusState private var keyFocused: Bool

    var body: some View {
        let words = ModelsProviderRules.addWords(for: row)
        Form {
            Section {
                HStack(spacing: 12) {
                    ProviderLogoView(logo: row.logo, color: Components.Schemas.ProviderCatalogResponse.color(named: row.colorName), size: 40)
                    Text(row.name).font(.title2)
                }
                .accessibilityIdentifier("models.provider.header")
            }
            Section {
                LabeledContent("What it is", value: words.what)
                LabeledContent("Cost", value: words.cost)
                LabeledContent("Reads", value: words.reads)
            }
            if row.takesKey {
                Section("Key") {
                    SecureField("Paste your API key", text: $key)
                        .focused($keyFocused)
                        .onSubmit { Task { await saveTypedKey() } }
                        .onChange(of: keyFocused) { _, focused in if !focused { Task { await saveTypedKey() } } }
                        .accessibilityIdentifier("models.add.key")
                    if let url = row.keyURL.flatMap(URL.init(string:)) {
                        Link("Get a key from \(row.name)", destination: url)
                    }
                }
            }
            Section {
                HStack {
                    if !row.takesKey {
                        Button("Add \(row.name)") { Task { await save() } }
                            .keyboardShortcut(.defaultAction)
                            .disabled(isWorking || saved)
                            .accessibilityIdentifier("models.add.save")
                    }
                    if row.takesKey {
                        Button("Test") { Task { await test() } }
                            .disabled(isWorking || !saved)
                            .accessibilityIdentifier("models.add.test")
                    }
                }
                if saved { Text(row.takesKey ? "Key saved. \(row.name) is added." : "\(row.name) is added.") }
                if let testResult { Text(testResult).foregroundStyle(.secondary) }
                if let failure = store.failure { Text(failure).foregroundStyle(.red) }
            }
        }
        .formStyle(.grouped)
        .frame(maxWidth: 560)
        .frame(maxWidth: .infinity)
        .navigationTitle("Add \(row.name)")
        .accessibilityIdentifier("models.providers.add")
    }

    /// A key is saved on Return or on leaving the field; an empty field or an already-added provider does nothing.
    private func saveTypedKey() async {
        guard row.takesKey, !saved, !isWorking, ModelsProviderRules.canSave(row, key: key) else { return }
        await save()
    }

    private func save() async {
        isWorking = true
        defer { isWorking = false }
        guard await store.add(type: row.type, key: key) else { return }
        key = ""
        saved = true
        onSaved()
        await store.load()
    }

    /// Asks the engine to test the saved key.
    private func test() async {
        isWorking = true
        defer { isWorking = false }
        testResult = await store.test(type: row.type)
    }
}

#Preview("Add a cloud provider") {
    let row = ModelsProviderRules.rows(
        catalog: [.init(type: "anthropic", name: "Anthropic", summary: "Claude models in the cloud", isLocal: false,
                        isBuiltin: false, hasKey: false, keyURL: "https://console.anthropic.com", readsPictures: true)],
        added: []
    )[0]
    let store = ModelsProvidersStore(service: ProviderAPIService(ficheroClient: FicheroClient(libraryPath: nil)))
    return ModelsProviderAddPage(row: row, store: store) {}
        .frame(width: 640, height: 480)
}
