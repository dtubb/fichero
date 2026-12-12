@testable import Fichero
import Testing

/// `models.providers.settings-links-here` (#6588): the AI defaults, the downloads and every cluster are rows of the Models &
/// Cluster window, each in one place, and Settings keeps the link that opens the window.
struct AISettingsPlacementTests {
    @Test("Defaults and Downloads are the window's Setup rows, each with its words and its own id")
    func setupRows() {
        let setup = ModelsWindowModel.items.first { $0.section == .setup }
        #expect(setup?.items == [.defaults, .downloads])
        #expect([ModelsWindowModel.Item.defaults, .downloads].map(\.title) == ["Defaults", "Downloads"])
        #expect([ModelsWindowModel.Item.defaults, .downloads].map(\.identifier) == ["defaults", "downloads"])
        #expect([ModelsWindowModel.Item.defaults, .downloads].allSatisfy { $0.section == .setup && !$0.icon.isEmpty })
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

    @Test("with the build tier's models-tab gate off, Downloads is no row and Settings draws no providers list")
    func gateOff() {
        let off = ModelsWindowModel.sidebar([], modelsTabEnabled: false).flatMap(\.entries).map(\.item)
        #expect(off.contains(.defaults) && !off.contains(.downloads))
        let gateOn = ModelsWindowModel.sidebar([], modelsTabEnabled: true).flatMap(\.entries).map(\.item)
        #expect(gateOn.contains(.downloads))
        #expect(SettingsAIView.showsProviders(modelsTabEnabled: false) == false)
        #expect(SettingsAIView.showsProviders(modelsTabEnabled: true))
    }
}
