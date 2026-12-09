import SwiftUI

/// The Models and Cluster window's pane (`models.window.is-activitys-shape`, #6588): a source list (This Mac, Places, Work),
/// the one table and the Inspector, drawn from `ModelsWindowModel` over the engine's one models answer. It decides nothing:
/// the sections, the order, the badges and the Inspector's lines are the model's.
struct ModelsPaneView: View {
    @Environment(LibraryManager.self) private var libraryManager
    @Environment(AppState.self) private var appState
    @State private var answer = ActivityModelsAnswer()
    @State private var item: ModelsWindowModel.Item? = .usableNow
    @State private var search = ""
    /// The verbs over the first open project's engine; nil until a project is open.
    @State private var store: ModelsWindowStore?
    /// The provider rows of the sidebar, from the first open project's engine.
    @State private var providers: ModelsProvidersStore?
    /// Providers added from the add page this session: it stays up for their Test.
    @State private var addedHere: Set<String> = []
    @State private var selection: ActivityModelEntry.ID?
    @State private var showsInspector = true
    @State private var addsModel = false
    /// The clusters set up for this Mac: one sidebar row each (`models.providers.settings-links-here`).
    @State private var clusters: [HpcSignInService.Cluster] = []
    @State private var addsCluster = false
    @State private var addressText = ""

    /// The derived lists are worked out when the answer or the item changes, not on each redraw.
    @State private var rows: [ActivityModelEntry] = []
    @State private var sidebarGroups = ModelsWindowModel.sidebar([])

    private var libraryIds: [UUID] {
        var ids = libraryManager.openLibraries.map(\.id)
        if let global = libraryManager.globalLibrary?.id, !ids.contains(global) { ids.append(global) }
        return ids
    }

    var body: some View {
        NavigationSplitView {
            sidebarList
                .alert("Delete this model?", isPresented: deleting, presenting: store?.pendingDelete) { row in
                    Button("Delete", role: .destructive) { Task { await store?.confirmDelete(row) } }
                    Button("Cancel", role: .cancel) { store?.pendingDelete = nil; store?.deleteWarning = nil }
                } message: { row in
                    Text(store?.deleteWarning ?? "\(row.name) is removed from this Mac.")
                }
        } detail: {
            // The pane is also mounted in the shell window, whose one toolbar search is ContentView's: the filter is the
            // pane's own bottom field, never a second `.searchable` (#3163).
            content
                .safeAreaInset(edge: .bottom, spacing: 0) {
                    PaneFilterBar {
                        PaneFilterField(text: $search, prompt: "Search models", accessibilityID: "models.search") {
                            Text("Nothing to filter yet")
                        }
                        .frame(maxWidth: 260)
                    }
                }
                .inspector(isPresented: $showsInspector) { inspector.inspectorColumnWidth(min: 240, ideal: 300, max: 420) }
        }
        .toolbar {
            ToolbarItem {
                Button { Task { await store?.finder.searchOnline() } } label: { Label("Search Online", systemImage: "network") }
                    .disabled(store == nil || store?.finder.isSearching == true)
                    .accessibilityIdentifier("models.toolbar.searchOnline")
            }
            ToolbarItem {
                Button { addsModel = true } label: { Label("Add by id or URL…", systemImage: "plus") }
                    .disabled(store == nil)
                    .accessibilityIdentifier("models.toolbar.add")
            }
            ToolbarItem {
                Button { showsInspector.toggle() } label: { Label("Inspector", systemImage: "sidebar.trailing") }
                    .accessibilityIdentifier("models.toolbar.inspector")
            }
        }
        .background { Color.clear.sheet(isPresented: $addsModel) { addSheet } }
        .background {
            Color.clear.sheet(isPresented: $addsCluster) {
                AddClusterSheet(service: appState.hpcSignInService) { Task { await loadClusters() } }
            }
        }
        .task { await loadClusters() }
        .task { await ModelsAnswerStore.shared.watch(libraryManager) }
        .task { await openStore() }
        .onChange(of: ModelsAnswerStore.shared.answers, initial: true) { refresh() }
        .onChange(of: item) { refresh() }
        .onChange(of: search) { refresh() }
        .accessibilityIdentifier("models.pane")
    }

    // MARK: Add by id or URL

    /// One field for a Hugging Face id or address (or a Zenodo address); the engine reads it and keeps the card.
    private var addSheet: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Add a model by id or URL").font(.headline)
            TextField("Hugging Face id or address, or a Zenodo address", text: $addressText)
                .textFieldStyle(.roundedBorder)
                .accessibilityIdentifier("models.add.address")
            if let message = store?.errorMessage { Text(message).foregroundStyle(.red) }
            HStack {
                Spacer()
                Button("Cancel", role: .cancel) { addsModel = false }
                Button("Add") {
                    Task {
                        if await store?.addByAddress(addressText) == true {
                            addressText = ""
                            addsModel = false
                            item = .bookmarked
                        }
                    }
                }
                .keyboardShortcut(.defaultAction)
                .disabled(ModelsWindowModel.addAddress(addressText) == nil)
                .accessibilityIdentifier("models.add.confirm")
            }
        }
        .padding(20)
        .frame(width: 460)
    }

    // MARK: Sidebar

    private var sidebarList: some View {
        List(selection: $item) {
            Section { thisMacLine }
            ForEach(sidebarGroups, id: \.section) { group in
                Section(group.section.title) {
                    if group.section == .providers { providerRows }
                    ForEach(group.entries.filter { $0.item.isProviderModelsGroup == false }, id: \.item) { entry in
                        Label(entry.title, systemImage: entry.icon)
                            .badge(entry.badge)
                            .tag(entry.item)
                            .accessibilityIdentifier("models.sidebar.\(entry.item.identifier)")
                    }
                }
            }
            clusterRows
        }
        .navigationSplitViewColumnWidth(min: 190, ideal: 220)
        // The macOS sidebar footer: Add Provider opens the find-and-add page in the detail pane
        // (`models.providers.add-button-at-sidebar-foot`).
        .safeAreaInset(edge: .bottom, spacing: 0) {
            Button { item = .addProvider } label: { Label(ModelsProviderRules.addButtonTitle, systemImage: "plus") }
                .buttonStyle(.borderless)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(10)
                .accessibilityIdentifier("models.sidebar.addProvider.button")
        }
    }

    /// Every provider the engine's catalog names that the person has added, with its state; the ones not added are found
    /// through search or the Add Provider page (`models.providers.in-sidebar`, `models.providers.find`).
    @ViewBuilder private var providerRows: some View {
        let groups = ModelsProviderRules.groups(providers?.rows ?? [], query: search)
        ForEach(groups.added + (search.isEmpty ? [] : groups.available)) { row in
            Label(row.name, systemImage: "shippingbox")
                .badge(row.state.needsYou ? Text(row.state.words) : Text?.none)
                .tag(ModelsWindowModel.Item.providerPage(row.type))
                .accessibilityIdentifier("models.sidebar.providerPage.\(row.type)")
        }
        if let failure = providers?.failure {
            Text("Providers could not be read: \(failure)").font(.caption).foregroundStyle(.red)
        } else if providers != nil, groups.added.isEmpty, search.isEmpty {
            Text("No providers yet").font(.caption).foregroundStyle(.secondary)
        }
    }

    /// One row per cluster and the button that adds one (`models.providers.settings-links-here`).
    @ViewBuilder private var clusterRows: some View {
        Section(ModelsWindowModel.Section.clusters.title) {
            ForEach(clusters) { cluster in
                Label(cluster.name, systemImage: ModelsWindowModel.Item.cluster(cluster.id).icon)
                    .tag(ModelsWindowModel.Item.cluster(cluster.id))
                    .accessibilityIdentifier("models.sidebar.\(ModelsWindowModel.Item.cluster(cluster.id).identifier)")
            }
            Button { addsCluster = true } label: { Label("Add a Cluster…", systemImage: "plus") }
                .buttonStyle(.borderless)
                .accessibilityIdentifier("models.sidebar.addCluster")
        }
    }

    private func loadClusters() async { clusters = await appState.hpcSignInService.listClusters() }

    /// This Mac's own line at the top of the sidebar, from `this_mac` of the answer.
    private var thisMacLine: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("This Mac").font(.headline)
            Text(answer.thisMac.map { "\($0.words)\($0.gpu.map { " · \($0)" } ?? "")" } ?? "—")
                .font(.caption).foregroundStyle(.secondary)
        }
        .accessibilityIdentifier("models.sidebar.mac")
    }

    // MARK: The table of the item

    /// The cards for a Models item, else the one table over the models answer.
    @ViewBuilder private var content: some View {
        if item == .addProvider {
            findProviderPage
        } else if case .providerPage(let type) = item {
            providerPage(type)
        } else if item == .defaults {
            AISettingsView()
        } else if item == .downloads {
            LocalModelsSettingsView()
        } else if case .cluster(let id) = item {
            if let cluster = clusters.first(where: { $0.id == id }) {
                ModelsClusterPage(cluster: cluster, service: appState.hpcSignInService)
            } else {
                ContentUnavailableView("This cluster is not set up.", systemImage: "server.rack")
            }
        } else if let list = item?.candidateList {
            if let store {
                VStack(spacing: 0) {
                    if let message = store.errorMessage { Text(message).foregroundStyle(.red).padding(6) }
                    ModelCandidatesListView(store: store, list: list, search: search)
                }
            } else {
                ContentUnavailableView("Open a project to find models for its steps.", systemImage: "magnifyingglass")
            }
        } else {
            table
        }
    }

    // MARK: Providers

    /// The find-and-add page: every provider, Added then Available, by the search (`models.providers.find`).
    private var findProviderPage: some View {
        let groups = ModelsProviderRules.groups(providers?.rows ?? [], query: search)
        return List {
            Section("Added") { providerLines(groups.added, empty: "Nothing added matches.") }
            Section("Available") { providerLines(groups.available, empty: "Nothing available matches.") }
        }
        .accessibilityIdentifier("models.providers.find")
    }

    @ViewBuilder private func providerLines(_ rows: [ModelsProviderRules.Row], empty: String) -> some View {
        if rows.isEmpty {
            Text(search.isEmpty ? empty : "No provider matches \u{201C}\(search)\u{201D}.").foregroundStyle(.secondary)
        }
        ForEach(rows) { row in
            Button { item = .providerPage(row.type) } label: {
                VStack(alignment: .leading, spacing: 2) {
                    Text(row.name)
                    Text("\(row.summary) · \(row.state.words)").font(.caption).foregroundStyle(.secondary)
                }
            }
            .buttonStyle(.plain)
        }
    }

    /// One provider's page: the add page when it is not added (`models.providers.add`), else its own page.
    @ViewBuilder private func providerPage(_ type: String) -> some View {
        if let row = providers?.rows.first(where: { $0.type == type }), let providers {
            if row.isAdded, !addedHere.contains(type) {
                ModelsProviderPage(row: row, store: providers, models: answer.models.filter { $0.provider == row.name }.map(\.name))
            } else {
                ModelsProviderAddPage(row: row, store: providers) { addedHere.insert(type) }
            }
        } else {
            ContentUnavailableView("This provider is not in the catalog.", systemImage: "questionmark.circle")
        }
    }

    private var deleting: Binding<Bool> {
        Binding(get: { store?.pendingDelete != nil }, set: { if !$0 { store?.pendingDelete = nil } })
    }

    /// Takes the first open project's engine for the verbs and asks it for the candidates of its steps.
    private func openStore() async {
        guard let library = libraryManager.openLibraries.first else { return }
        let made = ModelsWindowStore(client: library.ficheroClient, finder: library.modelFinderStore)
        store = made
        let madeProviders = ModelsProvidersStore(service: library.providerService)
        providers = madeProviders
        await madeProviders.load()
        await made.finder.load(library.recipeSetupStore.finderQuery(job: ModelFinderStore.readingJob))
    }

    // MARK: The one table

    private var table: some View {
        Table(rows, selection: $selection) {
            TableColumn("") { row in
                Image(systemName: row.symbol).foregroundStyle(row.lastFailed == nil ? Color.primary : Color.red)
            }
            .width(24)
            TableColumn("Name") { row in Text(row.name) }
            TableColumn("Where") { row in Text(row.provider) }
            TableColumn("Size") { row in Text(row.sizeWords) }
            TableColumn("Memory") { row in Text(row.memoryWords) }
            TableColumn("Fits here") { row in Text(row.fitsWords) }
            TableColumn("Account") { row in Text(row.accountWords) }
            TableColumn("Using now") { row in Text(row.usingNow.isEmpty ? "—" : row.usingNow.joined(separator: ", ")) }
            TableColumn("Last failed") { row in
                Text(row.lastFailed?.words ?? "—")
            }
            TableColumn("") { row in
                if let button = ModelsWindowModel.button(for: row), ModelsWindowStore.handles(button) {
                    Button(button) { Task { await store?.press(row) } }
                        .accessibilityIdentifier("models.row.\(row.id).button")
                }
            }
        }
        .overlay {
            if rows.isEmpty {
                ContentUnavailableView(ModelsAnswerStore.shared.failure ?? "Nothing here", systemImage: "cpu")
            }
        }
        .accessibilityIdentifier("models.table")
    }

    // MARK: Inspector

    private var inspector: some View {
        Form {
            if let row = ModelsWindowModel.selectedRow(selection, in: rows) {
                ForEach(ModelsWindowModel.inspectorLines(for: row), id: \.label) { line in
                    LabeledContent(line.label, value: line.value)
                }
            } else {
                Text("Select a model or a place.").foregroundStyle(.secondary)
            }
        }
        .formStyle(.grouped)
        .accessibilityIdentifier("models.inspector")
    }

    // MARK: Reading the one list

    /// Takes the shared store's answer and works out the sidebar and the rows once.
    private func refresh() {
        let fresh = ModelsAnswerStore.shared.answer(for: libraryIds)
        if fresh != answer { answer = fresh }
        sidebarGroups = ModelsWindowModel.sidebar(answer.models)
        rows = item.map { ModelsWindowModel.search(ModelsWindowModel.rows($0, in: answer.models), query: search) } ?? []
    }
}

#Preview("The Models and Cluster pane") {
    ModelsPaneView()
        .environment(LibraryManager.shared)
        .frame(width: 1100, height: 600)
}
