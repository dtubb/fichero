import SwiftUI

/// The Clusters section's rows (`models.providers.settings-links-here`, owner 2026-12-09): one row per cluster set up for this
/// Mac, each selecting its page in the detail pane. The section itself, with Hugging Face Jobs and its hint, is
/// `ModelsWindowModel.sidebar`'s; the Add a Cluster… button closes it.
struct ModelsClusterSection: View {
    let clusters: [HpcSignInService.Cluster]

    var body: some View {
        ForEach(clusters) { cluster in
            let item = ModelsWindowModel.Item.cluster(cluster.id)
            Label(cluster.name, systemImage: item.icon)
                .tag(item)
                .accessibilityIdentifier("models.sidebar.\(item.identifier)")
        }
    }

    /// The button that sets up a cluster, last in the section.
    static func addButton(_ onAdd: @escaping () -> Void) -> some View {
        Button(action: onAdd) { Label("Add a Cluster…", systemImage: "plus") }
            .buttonStyle(.borderless)
            .accessibilityIdentifier("models.sidebar.addCluster")
    }
}

#Preview("The Clusters rows") {
    List {
        Section(ModelsWindowModel.Section.clusters.title) {
            ModelsClusterSection(clusters: [.init(id: "hpc-1", name: "Cedar", host: "cedar.example.org")])
            ModelsClusterSection.addButton {}
        }
    }
    .frame(width: 240, height: 200)
}
