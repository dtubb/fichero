import SwiftUI

/// The sidebar's Clusters section: one row per cluster and the button that adds one (`models.providers.settings-links-here`).
struct ModelsClusterSection: View {
    let clusters: [HpcSignInService.Cluster]
    let onAdd: () -> Void

    var body: some View {
        Section(ModelsWindowModel.Section.clusters.title) {
            ForEach(clusters) { cluster in
                let item = ModelsWindowModel.Item.cluster(cluster.id)
                Label(cluster.name, systemImage: item.icon)
                    .tag(item)
                    .accessibilityIdentifier("models.sidebar.\(item.identifier)")
            }
            Button(action: onAdd) { Label("Add a Cluster…", systemImage: "plus") }
                .buttonStyle(.borderless)
                .accessibilityIdentifier("models.sidebar.addCluster")
        }
    }
}

#Preview("The Clusters section") {
    List {
        ModelsClusterSection(clusters: [.init(id: "hpc-1", name: "Cedar", host: "cedar.example.org")]) {}
    }
    .frame(width: 240, height: 200)
}
