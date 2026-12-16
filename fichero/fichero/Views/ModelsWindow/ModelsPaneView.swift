import FicheroAPIClient
import SwiftUI

/// The Models and Providers window's pane (`models.window.is-activitys-shape`, #6588): a source list (This Mac, Places, Work),
/// the one table and the Inspector, drawn from `ModelsWindowModel` over the engine's one models answer. It decides nothing:
/// the sections, the order, the badges and the Inspector's lines are the model's.
struct ModelsPaneView: View {
    /// True in the Models & Providers window: its toolbar leads with Activity's run controls and its search field sits at the
    /// top of the detail, always shown (`models.search.is-the-finder`). The pane mounted in the shell window keeps its bottom
    /// field and no run controls, because there the one toolbar search and the run controls are ContentView's (#3163).
    var ownWindow = false
    @Environment(LibraryManager.self) private var libraryManager
    @Environment(AppState.self) private var appState
    @Environment(\.openWindow) private var openWindow
    @State private var answer = ActivityModelsAnswer()
    @State private var item: ModelsWindowModel.Item? = .usableNow
    @State private var search = ""
    @State private var catalog: ModelsCatalogStore?
    /// The verbs over the first open project's engine; nil until a project is open.
    @State private var store: ModelsWindowStore?
    /// The provider rows of the sidebar, from the first open project's engine.
    @State private var providers: ModelsProvidersStore?
    /// Providers added from the add page this session: it stays up for their Test.
    @State private var addedHere: Set<String> = []
    @State private var selection: Set<ModelsTreeNode.ID> = []
    /// The card selected on a provider's page; the Inspector shows it (`models.cards.one-card-view`).
    @State private var selectedCard: ModelsCard?
    @State private var workFilter = ModelsWindowModel.WorkFilter.all
    /// The groups the person closed, per sidebar row.
    @State private var expansion = ModelsProviderTree.Expansion()
    @State private var showsInspector = true
    @State private var addsModel = false
    /// The cloud provider the sidebar's Add Model… adds to, while its sheet is up.
    @State private var addsModelTo: ModelsProviderRules.Row?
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

    /// Where the search field sits: at the top of the window's own detail, at the bottom of the pane in the shell window.
    nonisolated static func searchFieldEdge(ownWindow: Bool) -> VerticalEdge { ownWindow ? .top : .bottom }

    var body: some View {
        NavigationSplitView {
            ModelsSidebar(item: $item, groups: sidebarGroups, places: places, providers: providers,
                          addModel: addModel, addCluster: { addsCluster = true }, removeCluster: removeCluster,
                          header: { thisMacLine })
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
                .safeAreaInset(edge: Self.searchFieldEdge(ownWindow: ownWindow), spacing: 0) {
                    PaneFilterBar {
                        PaneFilterField(text: $search, prompt: "Search models", accessibilityID: "models.search") {
                            Text("Nothing to filter yet")
                        }
                        .frame(maxWidth: ownWindow ? .infinity : 260)
                    }
                }
                .inspector(isPresented: $showsInspector) { inspector.inspectorColumnWidth(min: 240, ideal: 300, max: 420) }
        }
        .toolbar {
            ToolbarItem {
                Button { showsInspector.toggle() } label: { Label("Inspector", systemImage: "sidebar.trailing") }
                    .accessibilityIdentifier("models.toolbar.inspector")
            }
        }
        .toolbar {
            if ownWindow { ToolbarItem(placement: .navigation) { ActivityRunControlsBar() } }
        }
        .background {
            Color.clear.sheet(isPresented: $addsModel) {
                ModelsAddByAddressSheet(store: store) { addsModel = false; item = .bookmarked }
            }
        }
        .background {
            Color.clear.sheet(item: $addsModelTo) { row in
                if let providers { ModelsAddModelSheet(row: row, store: providers) { addsModelTo = nil } }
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
        .onChange(of: item) {
            selectedCard = nil
            refresh()
        }
        .onChange(of: clusters) { refresh() }
        .onChange(of: search) { refresh() }
        .accessibilityIdentifier("models.pane")
    }

    // MARK: Sidebar

    /// The places' tree: Local and Cloud with the providers added (every one while searching), Clusters, Shared.
    private var places: [ModelsSidebarTree.Node] {
        let split = ModelsProviderRules.sidebarSplit(providers?.rows ?? [], query: search, models: answer.models)
        return ModelsSidebarTree.places(providers: split.local + split.cloud, clusters: clusters.map { ($0.id, $0.name) },
                                        otherMacs: [], models: answer.models,
                                        embedders: FeatureManager.shared.isSettingsModelsTabEnabled)
    }

    /// The sidebar's Add Model…: to the selected cloud provider, through its model list; anywhere else, by ID or address.
    private func addModel() {
        if case .providerPage(let type) = item, let row = providers?.rows.first(where: { $0.type == type }),
           row.takesKey, row.isAdded {
            addsModelTo = row
        } else {
            addsModel = true
        }
    }

    /// The sidebar's − on a cluster: the engine forgets its connection and its models; the list is read again.
    private func removeCluster(_ id: String) async -> Bool {
        let removed = await appState.hpcSignInService.removeCluster(clusterId: id)
        if removed { await loadClusters() }
        return removed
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
        if !search.trimmingCharacters(in: .whitespaces).isEmpty {
            // The one search (`models.search.reaches-online-for-the-words`): what is here, at the providers and online.
            ModelsSearchResultsPage(search: search, rows: ModelsWindowModel.search(answer.models, query: search),
                                finder: store?.finder, activity: libraryManager.openLibraries.first?.activityStore,
                                catalog: catalog,
                                selection: $selectedCard)
        } else {
            itemContent
        }
    }

    @ViewBuilder private var itemContent: some View {
        switch ModelsWindowModel.detail(for: item) {
        case .findProvider: findProviderPage
        case .providerPage(let type): providerPage(type)
        case .defaults: AISettingsView()
        case .downloads: LocalModelsSettingsView()
        case .cluster(let id):
            if let cluster = clusters.first(where: { $0.id == id }) {
                ModelsClusterPage(cluster: cluster, service: appState.hpcSignInService, finder: store?.finder,
                                  selection: $selectedCard)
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
                    else if let notice = store.notice { Text(notice).foregroundStyle(.secondary).padding(6) }
                    ModelCandidatesListView(store: store, list: list, search: search, item: item ?? .usableNow,
                                            expansion: $expansion, setup: libraryManager.openLibraries.first?.recipeSetupStore)
                }
            } else {
                ContentUnavailableView("Open a project to find models for its steps.", systemImage: "magnifyingglass")
            }
        case .table:
            VStack(spacing: 0) {
                table
                if let message = store?.errorMessage { Text(message).foregroundStyle(.red).padding(6) }
                if item == .allModels, ReviewedNames.isShown(on: FeatureManager.shared.activeBuildTier) {
                    Divider()
                    ModelsReviewedNamesView(client: (libraryManager.openLibraries.first ?? libraryManager.globalLibrary)?.ficheroClient)
                }
            }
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
                    ProviderLogoView(row: row, size: 28)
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
                ModelsProviderPage(row: row, store: providers, rows: ModelsProviderRules.models(of: row, in: answer.models),
                                   localInference: appState.localInferenceStore, selection: $selectedCard)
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
        catalog = ModelsCatalogStore(client: library.ficheroClient)
        let madeProviders = ModelsProvidersStore(service: library.providerService)
        providers = madeProviders
        await madeProviders.load()
        await made.finder.load(library.recipeSetupStore.finderQuery(job: ModelFinderStore.readingJob))
    }

    // MARK: The one table

    private var table: some View {
        let shown = workFilter.rows(rows)
        return ModelsTreeView(
            item: item ?? .allModels, rows: shown, selection: $selection, expansion: $expansion,
            openProvider: openProviderPage,
            press: { verb, rows in
                switch verb {
                case "Add Key…", "Open provider page": if let name = rows.first?.provider { openProviderPage(name) }
                case "Retry": openWindow(id: ActivityWindowSelectionState.monitorWindowID)
                default: Task { await store?.press(verb, rows: rows) }
                }
            }
        )
        .overlay {
            if shown.isEmpty {
                ContentUnavailableView(ModelsAnswerStore.shared.failure ?? workFilter.emptyWords
                                       ?? ModelsSidebarTree.emptyWords(item ?? .allModels), systemImage: "cpu")
            }
        }
        // What is running now and what failed today filter the table; they are no sidebar rows (owner 2026-12-13).
        .safeAreaInset(edge: .top, spacing: 0) {
            Picker("Show", selection: $workFilter) {
                ForEach(ModelsWindowModel.WorkFilter.allCases, id: \.self) { Text($0.title).tag($0) }
            }
            .pickerStyle(.segmented)
            .labelsHidden()
            .fixedSize()
            .padding(6)
            .accessibilityIdentifier("models.table.filter")
        }
    }

    // MARK: Inspector

    @ViewBuilder private var inspector: some View {
        if let card = selectedCard {
            ModelsCardInspector(card: card) { cardAction(card) }
        } else {
            rowInspector
        }
    }

    /// The selected card's one action: a model not on this Mac yet offers its download, as Settings' button does; a search
    /// result through the finder, which follows the download in Activity.
    @ViewBuilder private func cardAction(_ card: ModelsCard) -> some View {
        // A card Fichero ships can be corrected (`models.card.editable`): the engine keeps the edit beside the published card.
        if let id = card.candidateId, let catalog { ModelsCardEditSection(cardId: id, store: catalog) }
        if case .download(let size) = card.state, let id = card.candidateId,
           let candidate = store?.finder.candidates.first(where: { $0.id == id }) {
            Button(size.isEmpty ? "Download" : "Download \(size)") { Task { await store?.finder.download(candidate) } }
                .accessibilityIdentifier("models.inspector.card.download")
        } else if case .download = card.state, let id = card.localModelId,
           let entry = appState.localInferenceStore.catalog.first(where: { $0.modelId == id }) {
            SettingsModelDownloadButton(key: ModelDownloads.key(entry), name: entry.displayName) {
                Task { await appState.localInferenceStore.refreshCatalog() }
            }
        }
    }

    private func openProviderPage(_ name: String) {
        if let row = providers?.rows.first(where: { $0.name == name }) { item = .providerPage(row.type) }
    }

    private var rowInspector: some View {
        Form {
            if selection.count == 1, let row = ModelsWindowModel.selectedRow(selection.first, in: rows) {
                ForEach(ModelsWindowModel.inspectorLines(for: row), id: \.label) { line in
                    LabeledContent(line.label, value: line.value)
                }
                if let trained = answer.trained.first(where: { $0.id == row.id }) {
                    LabeledContent("Trained on", value: trained.groundTruthWords)
                } else {
                    ForEach(ModelsWindowModel.placeLines(for: row, in: answer.places), id: \.label) { line in
                        LabeledContent(line.label, value: line.value)
                    }
                }
                if !row.usingNow.isEmpty || row.lastFailed != nil {
                    Button("Show in Activity") { openWindow(id: ActivityWindowSelectionState.monitorWindowID) }
                        .accessibilityIdentifier("models.inspector.show-in-activity")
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

#Preview("The Models and Providers pane") {
    ModelsPaneView()
        .environment(LibraryManager.shared)
        .frame(width: 1100, height: 600)
}
