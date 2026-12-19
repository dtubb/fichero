@testable import Fichero
import Testing

/// `models.providers.in-sidebar`, `models.providers.find` (#6588): the provider rows, their state and the search groups.
@Suite struct ModelsProvidersSidebarTests {
    private static let catalog: [ModelsProviderRules.CatalogLine] = [
        .init(type: "apple_vision", name: "Apple Vision", summary: "Reads text on this Mac", isLocal: true, isBuiltin: true, hasKey: false),
        .init(type: "anthropic", name: "Anthropic", summary: "Claude models in the cloud", isLocal: false, isBuiltin: false, hasKey: false),
        .init(type: "openai", name: "OpenAI", summary: "GPT models in the cloud", isLocal: false, isBuiltin: false, hasKey: true),
        .init(type: "ollama", name: "Ollama", summary: "Models you run yourself", isLocal: true, isBuiltin: false, hasKey: false)
    ]

    @Test func everyProviderIsARowWithItsState() {
        let rows = ModelsProviderRules.rows(catalog: Self.catalog, added: [
            .init(type: "apple_vision", enabled: true, hasKey: false, error: nil),
            .init(type: "anthropic", enabled: true, hasKey: false, error: nil),
            .init(type: "openai", enabled: true, hasKey: true, error: nil),
            .init(type: "ollama", enabled: false, hasKey: false, error: nil)
        ])
        #expect(rows.map(\.type) == ["apple_vision", "anthropic", "openai", "ollama"])
        #expect(rows.map(\.state) == [.ready, .needsKey, .keySaved, .off])
        #expect(rows.map(\.state.words) == ["Ready", "Needs a key", "Key saved", "Off"])
    }

    @Test func anErrorBeatsEveryOtherState() {
        let rows = ModelsProviderRules.rows(catalog: Self.catalog, added: [
            .init(type: "openai", enabled: false, hasKey: true, error: "the key was refused")
        ])
        #expect(rows.first { $0.type == "openai" }?.state == .error("the key was refused"))
        #expect(rows.first { $0.type == "openai" }?.state.needsYou == true)
    }

    @Test func aProviderNotAddedIsAvailable() {
        let rows = ModelsProviderRules.rows(catalog: Self.catalog, added: [])
        #expect(rows.allSatisfy { !$0.isAdded && $0.state == .notAdded })
    }

    @Test func searchFindsAvailableProvidersGroupedAddedAndAvailable() {
        let rows = ModelsProviderRules.rows(catalog: Self.catalog, added: [
            .init(type: "openai", enabled: true, hasKey: true, error: nil)
        ])
        let all = ModelsProviderRules.groups(rows, query: "")
        #expect(all.added.map(\.type) == ["openai"])
        #expect(all.available.map(\.type) == ["apple_vision", "anthropic", "ollama"])

        let cloud = ModelsProviderRules.groups(rows, query: "CLOUD models")
        #expect(cloud.added.map(\.type) == ["openai"])
        #expect(cloud.available.map(\.type) == ["anthropic"])

        let none = ModelsProviderRules.groups(rows, query: "zzz")
        #expect(none.added.isEmpty && none.available.isEmpty)
    }

    @Test func addedRowsNeedingYouComeFirst() {
        let rows = ModelsProviderRules.rows(catalog: Self.catalog, added: [
            .init(type: "openai", enabled: true, hasKey: true, error: nil),
            .init(type: "anthropic", enabled: true, hasKey: false, error: nil)
        ])
        #expect(ModelsProviderRules.groups(rows, query: "").added.map(\.type) == ["anthropic", "openai"])
    }

    @Test func theFootButtonHasItsWords() {
        #expect(ModelsProviderRules.addButtonTitle == "Add Provider")
    }

    /// `models.providers.add-button-at-sidebar-foot`: the foot button selects Add Provider, which is the find-and-add page in
    /// the detail pane (no sheet); picking a provider there shows its page.
    @Test func theFootButtonOpensTheAddPage() {
        #expect(ModelsWindowModel.addButtonItem == .addProvider)
        #expect(ModelsWindowModel.detail(for: ModelsWindowModel.addButtonItem) == .findProvider)
        #expect(ModelsWindowModel.detail(for: .providerPage("openai")) == .providerPage("openai"))
        #expect(ModelsWindowModel.detail(for: .usableNow) == .candidates(.usableNow))
        #expect(ModelsWindowModel.detail(for: .allModels) == .table)
        #expect(ModelsWindowModel.detail(for: nil) == .table)
    }

    /// Owner 2026-12-09: the sidebar splits the catalog's providers by its own local flag, Local then Cloud; the ones not
    /// added show only while searching.
    @Test func providersSplitIntoLocalAndCloudByTheCatalogsFlag() {
        let rows = ModelsProviderRules.rows(catalog: Self.catalog, added: [
            .init(type: "apple_vision", enabled: true, hasKey: false, error: nil),
            .init(type: "anthropic", enabled: true, hasKey: false, error: nil),
            .init(type: "ollama", enabled: true, hasKey: false, error: nil)
        ])
        let split = ModelsProviderRules.sidebarSplit(rows, query: "")
        #expect(split.local.map(\.type) == ["apple_vision", "ollama"])
        #expect(split.cloud.map(\.type) == ["anthropic"])
        let searched = ModelsProviderRules.sidebarSplit(rows, query: "cloud")
        #expect(searched.local.isEmpty)
        #expect(searched.cloud.map(\.type) == ["anthropic", "openai"])
        #expect(ModelsWindowModel.Section.forProvider(isLocal: true) == .local)
        #expect(ModelsWindowModel.Section.forProvider(isLocal: false) == .cloud)
    }

    /// `models.window.cloud-rows-are-the-cloud-lists-providers` (#8110): a provider in the cloud models list has its Cloud row.
    @Test func cloudRowsEqualTheProvidersOfTheCloudModelsList() {
        let catalog = Self.catalog + [.init(type: "openrouter", name: "OpenRouter", summary: "", isLocal: false,
                                            isBuiltin: false, hasKey: false)]
        let rows = ModelsProviderRules.rows(catalog: catalog, added: [
            .init(type: "anthropic", enabled: true, hasKey: true, error: nil)
        ])
        let models = [
            ActivityModelEntry(id: "cloud|Anthropic|a", name: "a", place: .cloud, provider: "Anthropic"),
            ActivityModelEntry(id: "cloud|OpenRouter|s", name: "s", place: .cloud, provider: "OpenRouter")
        ]
        let cloud = ModelsProviderRules.sidebarSplit(rows, query: "", models: models).cloud
        #expect(Set(cloud.map(\.name)) == Set(models.map(\.provider)))
        #expect(cloud.contains { $0.type == "openrouter" })
    }
}

/// `models.providers.add` (#6588): the words of the add page and when Save is offered.
@Suite struct ModelsProvidersAddTests {
    private func row(_ type: String, local: Bool, builtin: Bool = false, pictures: Bool = false) -> ModelsProviderRules.Row {
        ModelsProviderRules.rows(
            catalog: [.init(type: type, name: type.capitalized, summary: "What it is", isLocal: local, isBuiltin: builtin,
                            hasKey: false, keyURL: "https://example.com/keys", readsPictures: pictures)],
            added: []
        )[0]
    }

    @Test func theAddPageSaysWhatItIsWhatItCostsAndWhatItReads() {
        let cloud = ModelsProviderRules.addWords(for: row("openai", local: false, pictures: true))
        #expect(cloud.what == "What it is")
        #expect(cloud.cost == "Billed by Openai to your account, by use.")
        #expect(cloud.reads == "Reads page pictures and text.")
        let local = ModelsProviderRules.addWords(for: row("ollama", local: true))
        #expect(local.cost == "Runs on this Mac: no cost.")
        #expect(local.reads == "Reads text only.")
    }

    @Test func aCloudProviderNeedsAKeyTypedBeforeSave() {
        let cloud = row("openai", local: false)
        #expect(cloud.takesKey)
        #expect(!ModelsProviderRules.canSave(cloud, key: ""))
        #expect(!ModelsProviderRules.canSave(cloud, key: "   \n"))
        #expect(ModelsProviderRules.canSave(cloud, key: " sk-123 "))
    }

    @Test func aLocalOrBuiltinProviderAddsWithNoKey() {
        #expect(ModelsProviderRules.canSave(row("ollama", local: true), key: ""))
        #expect(ModelsProviderRules.canSave(row("apple_vision", local: true, builtin: true), key: ""))
        #expect(!row("apple_vision", local: true, builtin: true).takesKey)
    }
}

/// `models.providers.detail` (#6588): what the provider page offers for the key, by state.
@Suite struct ModelsProvidersDetailTests {
    private func row(local: Bool = false, added: Bool = true, hasKey: Bool) -> ModelsProviderRules.Row {
        ModelsProviderRules.rows(
            catalog: [.init(type: "p", name: "Prov", summary: "", isLocal: local, isBuiltin: false, hasKey: hasKey)],
            added: added ? [.init(type: "p", enabled: true, hasKey: hasKey, error: nil)] : []
        )[0]
    }

    /// `models.providers.key-saves-on-paste`: pasting saves, so a provider without a key offers no button at all.
    @Test func aProviderWithoutAKeyOffersNoButtonBecausePastingSaves() {
        #expect(ModelsProviderRules.keyActions(row(hasKey: false)).isEmpty)
    }

    /// Editing the field replaces the key and a saved key is tested by itself, so Remove Key is the one action left.
    @Test func aProviderWithAKeyOffersRemoveKeyOnly() {
        #expect(ModelsProviderRules.keyActions(row(hasKey: true)) == ["Remove Key"])
    }

    @Test func aProviderNotAddedOffersNone() {
        #expect(ModelsProviderRules.keyActions(row(added: false, hasKey: true)).isEmpty)
    }

    @Test func aProviderThatTakesNoKeyOffersNone() {
        #expect(ModelsProviderRules.keyActions(row(local: true, hasKey: false)).isEmpty)
    }

    /// `models.providers.settings-links-here`: a managed local runtime's page carries its own controls, MLX its runtime too.
    @Test func aManagedRuntimesPageCarriesItsControls() {
        func local(_ type: String, local: Bool = true) -> ModelsProviderRules.Row {
            ModelsProviderRules.rows(
                catalog: [.init(type: type, name: type, summary: "", isLocal: local, isBuiltin: false, hasKey: false)],
                added: [.init(type: type, enabled: true, hasKey: false, error: nil)]
            )[0]
        }
        #expect(ModelsProviderRules.runtimeControls(local("omlx")) == .runtimeAndModels)
        #expect(ModelsProviderRules.runtimeControls(local("kraken")) == .models)
        #expect(ModelsProviderRules.runtimeControls(local("spacy")) == .models)
        #expect(ModelsProviderRules.runtimeControls(local("whisper")) == .models)
        #expect(ModelsProviderRules.runtimeControls(local("ollama")) == ModelsProviderRules.RuntimeControls.none)
        #expect(ModelsProviderRules.runtimeControls(local("openai", local: false)) == ModelsProviderRules.RuntimeControls.none)
    }

    /// `models.providers.about-and-link`: the catalog's about, maker and homepage reach the row the page draws.
    @Test func aRowCarriesWhatItIsWhoMakesItAndItsPage() {
        var line = ModelsProviderRules.CatalogLine(type: "kraken", name: "Kraken", summary: "", isLocal: true, isBuiltin: false,
                                                   hasKey: false)
        line.about = "Reads historical handwriting."
        line.madeBy = "Benjamin Kiessling and contributors"
        line.homepage = "https://kraken.re"
        let row = ModelsProviderRules.rows(catalog: [line], added: [])[0]
        #expect(row.about == "Reads historical handwriting.")
        #expect(row.madeBy == "Benjamin Kiessling and contributors")
        #expect(row.homepage == "https://kraken.re")
    }

    @Test func whereItRunsIsInWords() {
        #expect(ModelsProviderRules.whereItRuns(row(local: true, hasKey: false)) == "On this Mac")
        #expect(ModelsProviderRules.whereItRuns(row(hasKey: true)) == "In the cloud, by Prov")
    }

    @Test func theWindowEmbedsNoSettingsForm() {
        #expect(ModelsWindowModel.sidebar([]).flatMap(\.entries).allSatisfy { $0.item.identifier != "aiSettings" })
    }
}
