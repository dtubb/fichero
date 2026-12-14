@testable import Fichero
import Testing

/// `models.providers.settings-links-here` (#6588): the AI defaults, the downloads and every cluster are rows of the Models &
/// Cluster window, each in one place, and Settings keeps the link that opens the window.
struct AISettingsPlacementTests {
    /// The downloads page holds the search embedders, so it is Local's own row, Search Embeddings, not a Setup row (owner
    /// 2026-12-13: "no separate folder for downloads, that can be in the model's page").
    @Test("Defaults is the window's Setup row; the search embedders are Local's row, each with its words and its own id")
    func setupRows() {
        let setup = ModelsWindowModel.items.first { $0.section == .setup }
        #expect(setup?.items == [.defaults])
        #expect([ModelsWindowModel.Item.defaults, .downloads].map(\.title) == ["Defaults", "Search Embeddings"])
        #expect([ModelsWindowModel.Item.defaults, .downloads].map(\.identifier) == ["defaults", "downloads"])
        #expect(ModelsWindowModel.Item.defaults.section == .setup && ModelsWindowModel.Item.downloads.section == .local)
        let local = ModelsSidebarTree.places(providers: [], clusters: [], otherMacs: [], models: [])[0]
        #expect(local.children.map(\.item) == [.downloads])
        #expect([ModelsWindowModel.Item.defaults, .downloads].allSatisfy { !$0.icon.isEmpty })
    }

    @Test("a cluster is its own row in the Clusters section, drawn from the cluster list, not the models answer")
    func clusterRow() {
        let row = ModelsWindowModel.Item.cluster("hpc-1")
        #expect(row.section == .clusters)
        #expect(row.identifier == "cluster.hpc-1")
        #expect(ModelsWindowModel.rows(row, in: []).isEmpty)
        #expect(ModelsWindowModel.items.flatMap(\.items).contains(row) == false)
    }

    @Test("the setup rows list no model, so they draw no badge")
    func setupRowsListNoModels() {
        #expect(ModelsWindowModel.badge(.defaults, in: []) == 0)
        #expect(ModelsWindowModel.badge(.downloads, in: []) == 0)
    }

    @Test("Settings keeps one link, which opens the Models window")
    func settingsKeepsTheLink() {
        #expect(SettingsAIView.linkTitle == "Open Models & Providers…")
    }

    @Test("with the build tier's models-tab gate off, Search Embeddings is no row and Settings draws no providers list")
    func gateOff() {
        func local(_ gate: Bool) -> [ModelsWindowModel.Item] {
            ModelsSidebarTree.places(providers: [], clusters: [], otherMacs: [], models: [], embedders: gate)[0].children.map(\.item)
        }
        #expect(ModelsWindowModel.sidebar([], modelsTabEnabled: false).flatMap(\.entries).map(\.item).contains(.defaults))
        #expect(!local(false).contains(.downloads))
        #expect(local(true).contains(.downloads))
        #expect(SettingsAIView.showsProviders(modelsTabEnabled: false) == false)
        #expect(SettingsAIView.showsProviders(modelsTabEnabled: true))
    }
}
