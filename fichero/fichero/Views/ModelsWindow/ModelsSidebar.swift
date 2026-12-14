import SwiftUI

/// The Models and Providers window's source list (`models.window.sidebar-is-a-tree-of-places`, #6588, owner 2026-12-13):
/// This Mac's line, the Models lists, the places as a tree with disclosure triangles (Local, Cloud, Clusters, Shared, each
/// with its providers, clusters or Macs), Setup and Work, and one + ▾ / − pair at the foot. Delete removes the selected
/// provider. It draws what `ModelsWindowModel` and `ModelsSidebarTree` say and decides nothing.
struct ModelsSidebar<Header: View>: View {
    @Binding var item: ModelsWindowModel.Item?
    /// The fixed sections (Models, Setup, Work) from `ModelsWindowModel.sidebar`; the places come from `places`.
    let groups: [(section: ModelsWindowModel.Section, entries: [ModelsWindowModel.SidebarEntry])]
    let places: [ModelsSidebarTree.Node]
    let providers: ModelsProvidersStore?
    let addModel: () -> Void
    let addCluster: () -> Void
    /// Removes a cluster set up for this Mac (the foot's − or Delete on it); whether it went.
    var removeCluster: (String) async -> Bool = { _ in false }
    @ViewBuilder let header: () -> Header
    /// The headings the person closed; every heading starts open.
    @State private var closed: Set<ModelsWindowModel.Item> = []

    private static var placeSections: Set<ModelsWindowModel.Section> { [.local, .shared, .cloud, .clusters] }

    var body: some View {
        List(selection: $item) {
            Section { header() }
            ForEach(groups.filter { $0.section == .models }, id: \.section) { fixed($0) }
            Section {
                ForEach(places) { node in
                    if node.children.isEmpty {
                        row(node)
                    } else {
                        DisclosureGroup(isExpanded: open(node.item)) {
                            ForEach(node.children) { row($0) }
                        } label: {
                            row(node)
                        }
                    }
                }
                if let failure = providers?.failure {
                    Text("Providers could not be read.").font(.caption).foregroundStyle(.red)
                        .help(failure)
                        .accessibilityIdentifier("models.sidebar.providers.failure")
                }
            }
            ForEach(groups.filter { $0.section != .models && !Self.placeSections.contains($0.section) }, id: \.section) {
                fixed($0)
            }
        }
        #if os(macOS)
        .onDeleteCommand { remove() }
        #endif
        .navigationSplitViewColumnWidth(min: 190, ideal: 220)
        .safeAreaInset(edge: .bottom, spacing: 0) {
            // The window's one alert for a provider change that failed, on its own node (one presentation per node).
            foot.alert(providers?.alert?.title ?? "", isPresented: alerting) {
                Button("OK") {}
            } message: {
                Text(providers?.alert?.why ?? "")
            }
        }
    }

    private func fixed(_ group: (section: ModelsWindowModel.Section, entries: [ModelsWindowModel.SidebarEntry])) -> some View {
        Section(group.section.title) {
            ForEach(group.entries, id: \.item) { entry in
                Label(entry.title, systemImage: entry.icon)
                    .badge(entry.badge)
                    .tag(entry.item)
                    .accessibilityIdentifier("models.sidebar.\(entry.item.identifier)")
            }
        }
    }

    /// One row of the tree: a provider with its logo, anything else with its symbol; the badge says what it needs or holds.
    private func row(_ node: ModelsSidebarTree.Node) -> some View {
        Label {
            Text(node.title)
        } icon: {
            if case .providerPage(let type) = node.item, let row = providers?.rows.first(where: { $0.type == type }) {
                ProviderLogoView(row: row, size: 18)
            } else {
                Image(systemName: node.item.icon)
            }
        }
        .badge(node.badge.map { Text($0) })
        .tag(node.item)
        .help(node.item.section?.hint ?? "")
        .accessibilityIdentifier("models.sidebar.\(node.item.identifier)")
    }

    /// The foot's one + ▾ / − pair, the Mac's list-editing pattern: + adds a model, a provider or a cluster; − removes the
    /// selected provider.
    private var foot: some View {
        HStack(spacing: 2) {
            Menu {
                Button("Add Model…", action: addModel)
                Button("Add Provider…") { item = ModelsWindowModel.addButtonItem }
                Button("Add Cluster…", action: addCluster)
            } label: {
                Image(systemName: "plus")
            }
            .menuStyle(.borderlessButton)
            .menuIndicator(.hidden)
            .fixedSize()
            .help("Add a model, a provider or a cluster")
            .accessibilityLabel("Add")
            .accessibilityIdentifier("models.sidebar.add")
            Button(action: remove) { Image(systemName: "minus") }
                .buttonStyle(.borderless)
                .disabled(removable == nil && selectedCluster == nil)
                .help("Remove the selected provider or cluster")
                .accessibilityLabel("Remove the Selected Provider or Cluster")
                .accessibilityIdentifier("models.sidebar.remove")
            Spacer()
        }
        .padding(.horizontal, 8)
        .padding(.vertical, 6)
        // Its own bar, as Finder's and Mail's sidebars have: the list's last rows scroll above it, never under the buttons.
        .background(.bar)
        .overlay(alignment: .top) { Divider() }
    }

    /// The selected provider when it is one the person added; nil for anything else.
    private var removable: ModelsProviderRules.Row? {
        guard case .providerPage(let type) = item else { return nil }
        return providers?.rows.first { $0.type == type && $0.isAdded }
    }

    /// The selected cluster's id when a cluster is selected.
    private var selectedCluster: String? {
        if case .cluster(let id) = item { id } else { nil }
    }

    private func remove() {
        if let id = selectedCluster {
            Task { if await removeCluster(id) { item = .allClusters } }
            return
        }
        guard let row = removable, let providers else { return }
        Task {
            if await providers.remove(type: row.type) { item = .place(row.isLocal ? .thisMac : .cloud) }
        }
    }

    private func open(_ heading: ModelsWindowModel.Item) -> Binding<Bool> {
        Binding(get: { !closed.contains(heading) }, set: { isOpen in
            if isOpen { closed.remove(heading) } else { closed.insert(heading) }
        })
    }

    private var alerting: Binding<Bool> {
        Binding(get: { providers?.alert != nil }, set: { if !$0 { providers?.alert = nil } })
    }
}

#Preview("The Models sidebar") {
    ModelsSidebar(
        item: .constant(.place(.thisMac)), groups: ModelsWindowModel.sidebar([]),
        places: ModelsSidebarTree.places(providers: [], clusters: [(id: "hpc-1", name: "Cedar")], otherMacs: [], models: []),
        providers: nil, addModel: {}, addCluster: {}, header: { Text("This Mac") }
    )
    .frame(width: 240, height: 600)
}
