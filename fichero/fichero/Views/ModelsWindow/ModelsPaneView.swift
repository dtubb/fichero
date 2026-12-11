import FicheroAPIClient
import SwiftUI

/// The Models and Cluster window's pane (`models.window.is-activitys-shape`, #6588): a source list (This Mac, Places, Work),
/// the one table and the Inspector, drawn from `ModelsWindowModel` over the engine's one models answer. It decides nothing:
/// the sections, the order, the badges and the Inspector's lines are the model's.
struct ModelsPaneView: View {
    /// True in the Models & Cluster window: its toolbar leads with Activity's run controls and ends with the search, at the
    /// top right. The pane mounted in the shell window keeps its bottom field and no run controls, because there the one
    /// toolbar search and the run controls are ContentView's (#3163).
    var ownWindow = false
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
    @State private var selection: Set<ModelsTreeNode.ID> = []
    /// The groups the person closed, per sidebar row.
    @State private var expansion = ModelsProviderTree.Expansion()
    @State private var showsInspector = true
    @State private var addsModel = false
    /// The clusters set up for this Mac: one sidebar row each (`models.providers.settings-links-here`).
    @State private var clusters: [HpcSignInService.Cluster] = []
    @State private var addsCluster = false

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
                .alert("Delete \(store?.pendingDeletes.count ?? 0) models?", isPresented: deletingMany) {
                    Button("Delete", role: .destructive) { Task { await store?.confirmDeleteMany() } }
                    Button("Cancel", role: .cancel) { store?.pendingDeletes = [] }
                } message: {
                    Text("Their files are removed from this Mac.")
                }
        } detail: {
            // The pane is also mounted in the shell window, whose one toolbar search is ContentView's: the filter is the
            // pane's own bottom field, never a second `.searchable` (#3163).
            content
                .safeAreaInset(edge: .bottom, spacing: 0) {
                    if !ownWindow {
                        PaneFilterBar {
                            PaneFilterField(text: $search, prompt: "Search models", accessibilityID: "models.search") {
                                Text("Nothing to filter yet")
                            }
                            .frame(maxWidth: 260)
                        }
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
                Button { item = ModelsWindowModel.addButtonItem } label: { Label("Add Provider", systemImage: "plus.circle") }
                    .help("Add Provider")
                    .accessibilityIdentifier("models.toolbar.addProvider")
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
        .toolbar {
            if ownWindow { ToolbarItem(placement: .navigation) { ActivityRunControlsBar() } }
        }
        .modifier(ToolbarSearch(enabled: ownWindow, text: $search))
        .background {
            Color.clear.sheet(isPresented: $addsModel) {
                ModelsAddByAddressSheet(store: store) { addsModel = false; item = .bookmarked }
            }
        }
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
        .onChange(of: clusters) { refresh() }
        .onChange(of: search) { refresh() }
        .accessibilityIdentifier("models.pane")
    }

    // MARK: Sidebar

    private var sidebarList: some View {
        List(selection: $item) {
            Section { thisMacLine }
            ForEach(sidebarGroups, id: \.section) { group in
                Section {
                    ForEach(group.entries, id: \.item) { entry in
                        if entry.item == .huggingFaceJobs { clusterRows }
                        Label(entry.title, systemImage: entry.icon)
                            .badge(entry.badge)
                            .tag(entry.item)
                            .accessibilityIdentifier("models.sidebar.\(entry.item.identifier)")
                    }
                    sectionTail(group.section, isEmpty: group.entries.count <= 1)
                } header: {
                    Text(group.section.title)
                } footer: {
                    if let hint = group.section.hint {
                        Text(hint).font(.caption).foregroundStyle(.secondary)
                            .accessibilityIdentifier("models.sidebar.\(group.section.rawValue).hint")
                    }
                }
            }
        }
        .navigationSplitViewColumnWidth(min: 190, ideal: 220)
        // The macOS sidebar footer: Add Provider opens the find-and-add page in the detail pane
        // (`models.providers.add-button-at-sidebar-foot`).
        .safeAreaInset(edge: .bottom, spacing: 0) {
            Button { item = ModelsWindowModel.addButtonItem } label: { Label(ModelsProviderRules.addButtonTitle, systemImage: "plus") }
                .buttonStyle(.borderless)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(10)
                .accessibilityIdentifier("models.sidebar.addProvider.button")
        }
    }

    /// What a section adds after its fixed rows: Local and Cloud their catalog providers, Shared its empty words when no
    /// other Mac shares with this one, Clusters the Add a Cluster… button.
    @ViewBuilder private func sectionTail(_ section: ModelsWindowModel.Section, isEmpty: Bool) -> some View {
        switch section {
        case .local, .cloud: providerRows(section)
        case .shared:
            if isEmpty, let words = section.emptyWords {
                Text(words).font(.caption).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("models.sidebar.shared.empty")
            }
        case .clusters: ModelsClusterSection.addButton { addsCluster = true }
        default: EmptyView()
        }
    }

    /// One row per cluster set up for this Mac (ACENET's from the cluster list), before Hugging Face Jobs.
    private var clusterRows: some View { ModelsClusterSection(clusters: clusters) }

    /// The providers the engine's catalog names that the person has added, with their state, in Local or Cloud by the
    /// catalog's local flag; the ones not added are found through search or the Add Provider page
    /// (`models.providers.in-sidebar`, `models.providers.find`).
    @ViewBuilder private func providerRows(_ section: ModelsWindowModel.Section) -> some View {
        let split = ModelsProviderRules.sidebarSplit(providers?.rows ?? [], query: search)
        let rows = section == .local ? split.local : split.cloud
        ForEach(rows) { row in
            Label { Text(row.name) } icon: {
                ProviderLogoView(logo: row.logo, color: Components.Schemas.ProviderCatalogResponse.color(named: row.colorName), size: 18)
            }
                .badge(row.state.needsYou ? Text(row.state.words) : Text?.none)
                .tag(ModelsWindowModel.Item.providerPage(row.type))
                .accessibilityIdentifier("models.sidebar.providerPage.\(row.type)")
        }
        if section == .cloud, let failure = providers?.failure {
            Text("Providers could not be read: \(failure)")
                .font(.caption).foregroundStyle(.red)
                .fixedSize(horizontal: false, vertical: true)
                .textSelection(.enabled)
                .help(failure)
                .accessibilityIdentifier("models.sidebar.providers.failure")
        } else if providers != nil, rows.isEmpty, search.isEmpty {
            Text(section == .local ? "No local provider added yet" : "No cloud provider added yet")
                .font(.caption).foregroundStyle(.secondary)
            Button { item = ModelsWindowModel.addButtonItem } label: { Label("Add Provider…", systemImage: "plus") }
                .buttonStyle(.borderless)
                .accessibilityIdentifier("models.sidebar.\(section.rawValue).addProvider")
        }
    }

    private func loadClusters() async { clusters = await appState.hpcSignInService.listClusters() }

    /// The Mac's state as the first open project's engine last sent it (Activity's store); nil before any answer.
    private var machineState: Components.Schemas.MachineState? {
        (libraryManager.openLibraries.first ?? libraryManager.globalLibrary)?.activityStore.machine
    }

    /// This Mac's own line at the top of the sidebar, from `this_mac` of the answer: the whole Mac's memory and load (every
    /// app on it) first, then Fichero's share of it on its own line, so neither reads as Fichero's own.
    private var thisMacLine: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("This Mac").font(.headline)
            if let mac = answer.thisMac {
                Text("Whole Mac, every app: \(mac.macWords)\(mac.gpu.map { " · \($0)" } ?? "")")
                    .font(.caption).foregroundStyle(.secondary)
                Text("Of that, \(mac.ficheroWords(appBytes: ActivityThisMac.appResidentBytes()))")
                    .font(.caption).foregroundStyle(.secondary)
                // The Mac's pressure, heat, paging, power and the models the engine holds: Activity's own row.
                if let machine = machineState {
                    ActivityMacStateRow(readings: ActivityPopoverSummary.macReadings(
                        machine, processCpuPercent: nil, cpuCount: ProcessInfo.processInfo.activeProcessorCount))
                }
            } else {
                Text("—").font(.caption).foregroundStyle(.secondary)
            }
        }
        .help(ActivityThisMac.help)
        .accessibilityIdentifier("models.sidebar.mac")
    }

    // MARK: The table of the item

    /// The cards for a Models item, else the one table over the models answer.
    @ViewBuilder private var content: some View {
        switch ModelsWindowModel.detail(for: item) {
        case .findProvider: findProviderPage
        case .providerPage(let type): providerPage(type)
        case .defaults: AISettingsView()
        case .downloads: LocalModelsSettingsView()
        case .cluster(let id):
            if let cluster = clusters.first(where: { $0.id == id }) {
                ModelsClusterPage(cluster: cluster, service: appState.hpcSignInService)
            } else {
                ContentUnavailableView("This cluster is not set up.", systemImage: "server.rack")
            }
        case .huggingFaceJobs:
            ModelsHuggingFaceJobsPage(keyRow: providers?.rows.first { $0.type == ModelsHuggingFaceJobsPage.providerType }) {
                item = .providerPage(ModelsHuggingFaceJobsPage.providerType)
            }
        case .candidates(let list):
            if let store {
                VStack(spacing: 0) {
                    if let message = store.errorMessage { Text(message).foregroundStyle(.red).padding(6) }
                    ModelCandidatesListView(store: store, list: list, search: search, item: item ?? .usableNow,
                                            expansion: $expansion, setup: libraryManager.openLibraries.first?.recipeSetupStore)
                }
            } else {
                ContentUnavailableView("Open a project to find models for its steps.", systemImage: "magnifyingglass")
            }
        case .table: table
        }
    }
}

extension ModelsPaneView {
    // MARK: Providers

    /// The Add Provider page: every catalog provider with its logo, Local then Cloud, with a search; choosing one opens its
    /// key or address step (`models.providers.find`, `models.providers.add`).
    private var findProviderPage: some View {
        let sections = ModelsProviderRules.addPageSections(providers?.rows ?? [], query: search)
        return List {
            Section {
                TextField("Search providers", text: $search)
                    .textFieldStyle(.roundedBorder)
                    .accessibilityIdentifier("models.providers.find.search")
            }
            Section("Local") { providerLines(sections.local, empty: "No local provider.") }
            Section("Cloud") { providerLines(sections.cloud, empty: "No cloud provider.") }
        }
        .accessibilityIdentifier("models.providers.find")
    }

    @ViewBuilder private func providerLines(_ rows: [ModelsProviderRules.Row], empty: String) -> some View {
        if rows.isEmpty {
            Text(search.isEmpty ? empty : "No provider matches \u{201C}\(search)\u{201D}.").foregroundStyle(.secondary)
        }
        ForEach(rows) { row in
            Button { item = .providerPage(row.type) } label: {
                HStack(spacing: 10) {
                    ProviderLogoView(logo: row.logo, color: Components.Schemas.ProviderCatalogResponse.color(named: row.colorName), size: 28)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(row.name)
                        Text("\(row.summary) · \(row.state.words)").font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
            .buttonStyle(.plain)
            .accessibilityIdentifier("models.providers.find.\(row.type)")
        }
    }

    /// One provider's page: the add page when it is not added (`models.providers.add`), else its own page.
    @ViewBuilder private func providerPage(_ type: String) -> some View {
        if let row = providers?.rows.first(where: { $0.type == type }), let providers {
            if row.isAdded, !addedHere.contains(type) {
                ModelsProviderPage(row: row, store: providers, models: answer.models.filter { $0.provider == row.name }.map(\.name),
                                   localInference: appState.localInferenceStore)
            } else {
                ModelsProviderAddPage(row: row, store: providers) { addedHere.insert(type) }
            }
        } else {
            ContentUnavailableView("This provider is not in the catalog.", systemImage: "questionmark.circle")
        }
    }

    private var deletingMany: Binding<Bool> {
        Binding(get: { !(store?.pendingDeletes.isEmpty ?? true) }, set: { if !$0 { store?.pendingDeletes = [] } })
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
        ModelsTreeView(
            item: item ?? .allModels, rows: rows, selection: $selection, expansion: $expansion,
            openProvider: { name in
                if let row = providers?.rows.first(where: { $0.name == name }) { item = .providerPage(row.type) }
            },
            press: { verb, rows in Task { await store?.press(verb, rows: rows) } }
        )
        .overlay {
            if rows.isEmpty {
                ContentUnavailableView(ModelsAnswerStore.shared.failure ?? "Nothing here", systemImage: "cpu")
            }
        }
    }

    // MARK: Inspector

    private var inspector: some View {
        Form {
            if selection.count == 1, let row = ModelsWindowModel.selectedRow(selection.first, in: rows) {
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
        let gate = FeatureManager.shared.isSettingsModelsTabEnabled
        sidebarGroups = ModelsWindowModel.sidebar(answer.models, modelsTabEnabled: gate, otherMacs: [])
        rows = item.map { ModelsWindowModel.search(ModelsWindowModel.rows($0, in: answer.models), query: search) } ?? []
    }
}

/// `.searchable` in the toolbar only where asked: a `.searchable` cannot be switched off by a flag.
private struct ToolbarSearch: ViewModifier {
    let enabled: Bool
    @Binding var text: String

    func body(content: Content) -> some View {
        if enabled {
            content.searchable(text: $text, placement: .toolbar, prompt: "Search models")
        } else {
            content
        }
    }
}

#Preview("The Models and Cluster pane") {
    ModelsPaneView()
        .environment(LibraryManager.shared)
        .frame(width: 1100, height: 600)
}
