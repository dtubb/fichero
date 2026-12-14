@testable import Fichero
import Foundation
import Testing

/// `models.window.sidebar-is-a-tree-of-places` (#6588, owner 2026-12-13): the sidebar's places are a tree. Local, Cloud,
/// Clusters and Shared are headings; providers, clusters and Macs are their children, each badged with what it needs or
/// how many models it holds.
@Suite struct ModelsSidebarTreeTests {
    private func row(_ type: String, _ name: String, local: Bool, hasKey: Bool = true) -> ModelsProviderRules.Row {
        ModelsProviderRules.rows(
            catalog: [.init(type: type, name: name, summary: "", isLocal: local, isBuiltin: false, hasKey: hasKey)],
            added: [.init(type: type, enabled: true, hasKey: hasKey, error: nil)]
        )[0]
    }

    private let models = [
        ActivityModelEntry(id: "this-mac|Kraken|blla", name: "blla", place: .thisMac, provider: "Kraken"),
        ActivityModelEntry(id: "this-mac|Kraken|catmus", name: "catmus", place: .thisMac, provider: "Kraken"),
        ActivityModelEntry(id: "cloud|OpenRouter|sonnet", name: "sonnet", place: .cloud, provider: "OpenRouter")
    ]

    private var tree: [ModelsSidebarTree.Node] {
        ModelsSidebarTree.places(
            providers: [row("kraken", "Kraken", local: true), row("openrouter", "OpenRouter", local: false),
                        row("huggingface", "Hugging Face", local: false, hasKey: false)],
            clusters: [(id: "acenet-1", name: "ACENET")], otherMacs: [], models: models, embedders: false)
    }

    @Test func thePlacesAreHeadingsInOrderLocalCloudClustersShared() {
        #expect(tree.map(\.title) == ["Local", "Cloud", "Clusters", "Shared"])
        #expect(tree.map(\.item) == [.place(.thisMac), .place(.cloud), .allClusters, .place(.remote)])
    }

    @Test func eachProviderIsAChildOfItsPlaceByTheCatalogsFlag() {
        #expect(tree[0].children.map(\.item) == [.providerPage("kraken")])
        #expect(tree[1].children.map(\.title) == ["OpenRouter", "Hugging Face"])
    }

    @Test func theClustersSetUpComeBeforeHuggingFaceJobs() {
        #expect(tree[2].children.map(\.item) == [.cluster("acenet-1"), .huggingFaceJobs])
    }

    @Test func aRowSaysWhatItNeedsElseHowManyModelsItHolds() {
        #expect(tree[0].badge == "2")
        #expect(tree[0].children[0].badge == "2")
        #expect(tree[1].children[0].badge == "1")
        #expect(tree[1].children[1].badge == "Needs a key")
        #expect(tree[3].badge == nil)
    }

    @Test func sharedWithNoOtherMacIsALeafThatSaysSoInOneSentence() {
        #expect(tree[3].children.isEmpty)
        #expect(ModelsSidebarTree.emptyWords(.place(.remote)) == "No other Mac shares its projects with this one yet.")
        let headings: [ModelsWindowModel.Item] = [.place(.thisMac), .place(.cloud), .allClusters, .place(.remote)]
        #expect(headings.allSatisfy { ModelsSidebarTree.emptyWords($0).hasSuffix(".") })
    }

    /// The owner's report (2026-12-13): MLX's and Apple Intelligence's pages were empty while All Models listed their models,
    /// because the catalog says "MLX (Local)" where the answer says "MLX".
    @Test func aRuntimesPageAndCountFindItsModelsThoughTheCatalogNamesItDifferently() {
        let mlx = row("omlx", "MLX (Local)", local: true)
        let spacy = row("spacy", "spaCy (local NLP)", local: true)
        let apple = row("apple", "Apple Intelligence", local: true)
        let answer = [
            ActivityModelEntry(id: "this-mac|MLX|qwen", name: "qwen", place: .thisMac, provider: "MLX", modelType: "omlx"),
            ActivityModelEntry(id: "this-mac|spaCy|en", name: "en_core_web_sm", place: .thisMac, provider: "spaCy"),
            ActivityModelEntry(id: "this-mac|Apple Intelligence|fm", name: "Foundation Models", place: .thisMac,
                               provider: "Apple Intelligence")
        ]
        #expect(ModelsProviderRules.models(of: mlx, in: answer).map(\.name) == ["qwen"])
        #expect(ModelsProviderRules.models(of: spacy, in: answer).map(\.name) == ["en_core_web_sm"])
        #expect(ModelsProviderRules.models(of: apple, in: answer).map(\.name) == ["Foundation Models"])
        let local = ModelsSidebarTree.places(providers: [mlx, spacy, apple], clusters: [], otherMacs: [], models: answer,
                                             embedders: false)[0]
        #expect(local.children.map(\.badge) == ["1", "1", "1"])
    }

    @Test func aHeadingShowsEveryModelAtItsPlaceInTheTable() {
        #expect(ModelsWindowModel.detail(for: .place(.thisMac)) == .table)
        #expect(ModelsWindowModel.rows(.place(.thisMac), in: models).map(\.name) == ["blla", "catmus"])
        #expect(ModelsWindowModel.Item.allClusters.section == .clusters)
    }
}
