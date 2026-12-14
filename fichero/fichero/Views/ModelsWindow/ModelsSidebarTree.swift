import Foundation

/// The sidebar's places as a tree (`models.window.sidebar-is-a-tree-of-places`, #6588, owner 2026-12-13): Local, Cloud,
/// Clusters and Shared are headings with disclosure triangles; selecting one shows every model there, and its providers,
/// clusters or Macs are its children, each opening its own page. The rules are apart from any view.
enum ModelsSidebarTree {
    typealias Item = ModelsWindowModel.Item

    struct Node: Identifiable, Equatable {
        let item: Item
        let title: String
        /// The row's words at its right: what it needs from the person, else how many models it holds; nil for neither.
        let badge: String?
        var children: [Node] = []
        var id: Item { item }
    }

    /// The four places in the sidebar's order. A provider goes under Local or Cloud by the catalog's own flag; the clusters
    /// set up come before Hugging Face Jobs; a Mac sharing its projects with this one goes under Shared.
    static func places(
        providers: [ModelsProviderRules.Row], clusters: [(id: String, name: String)], otherMacs: [String],
        models: [ActivityModelEntry], embedders: Bool = true
    ) -> [Node] {
        func count(_ rows: [ActivityModelEntry]) -> String? { rows.isEmpty ? nil : "\(rows.count)" }
        func provider(_ row: ModelsProviderRules.Row) -> Node {
            Node(item: .providerPage(row.type), title: row.name,
                 badge: row.state.needsYou ? row.state.words : count(ModelsProviderRules.models(of: row, in: models)))
        }
        func heading(_ place: ActivityModelEntry.Place, _ children: [Node]) -> Node {
            Node(item: .place(place), title: ModelsWindowModel.placeRowTitle(place),
                 badge: count(models.filter { $0.place == place }), children: children)
        }
        // The search embedders, Local's own row (owner 2026-12-13: "no separate folder for downloads"): their page lists
        // them and their downloads. The build tier's models-tab gate leaves it out.
        let embeddersNode = Node(item: .downloads, title: Item.downloads.title,
                                 badge: count(models.filter { $0.place == .thisMac && $0.provider == "Embeddings" }))
        let macs = otherMacs.map { name in
            Node(item: .otherMac(name), title: name, badge: count(models.filter { $0.place == .remote && $0.provider == name }))
        }
        let clusterNodes = clusters.map { Node(item: .cluster($0.id), title: $0.name, badge: nil) }
            + [Node(item: .huggingFaceJobs, title: Item.huggingFaceJobs.title, badge: nil)]
        return [
            heading(.thisMac, providers.filter(\.isLocal).map(provider) + (embedders ? [embeddersNode] : [])),
            heading(.cloud, providers.filter { !$0.isLocal }.map(provider)),
            Node(item: .allClusters, title: Item.allClusters.title, badge: nil, children: clusterNodes),
            heading(.remote, macs)
        ]
    }

    /// What a heading's table says when nothing is listed there, in one plain sentence.
    static func emptyWords(_ item: Item) -> String {
        switch item {
        case .place(.thisMac): "No model is on this Mac yet."
        case .place(.cloud): "No cloud model yet. Add a provider with the + button."
        case .place(.remote): "No other Mac shares its projects with this one yet."
        case .allClusters: "Choose a cluster to see its page, or add one with the + button."
        default: "Nothing here yet."
        }
    }
}
