import Foundation

/// The rules of the Models and Cluster window's list, apart from any view (`models.window.is-activitys-shape`,
/// `models.window.needs-you-badge`, `models.window.columns-and-verbs-are-activitys`, #6588): the sidebar's sections, the
/// rows needing you counted and sorted first, and the row's one button.
enum ModelsWindowModel {
    /// The window's scene id: `openWindow(id: ModelsWindowModel.windowID)`.
    static let windowID = "models-cluster"
    /// The scene's title, which the Window menu lists.
    static let windowTitle = "Models & Cluster"

    /// The sidebar's sections: Models (every model, then the found cards), Providers (every provider, local and cloud), then
    /// over the one list Places and Work (`models.window.providers-and-models-in-the-sidebar`, `models.window.places-in-order`).
    enum Section: String, CaseIterable, Sendable {
        case models, providers, setup, places, work, clusters

        var title: String {
            switch self {
            case .models: "Models"
            case .providers: "Providers"
            case .setup: "Setup"
            case .places: "Places"
            case .work: "Work"
            case .clusters: "Clusters"
            }
        }
    }

    /// A sidebar item: a grouping over the one list.
    enum Item: Hashable, Sendable {
        case allModels, usableNow, bookmarked, found
        case provider(String)
        /// One provider's page by its catalog type, and the find-and-add page (`models.providers.*`, #6588).
        case providerPage(String)
        case addProvider
        /// The AI defaults page, the local downloads page and one cluster's page by its id (`models.providers.settings-links-here`).
        case defaults, downloads
        case cluster(String)
        /// Another Mac (a paired or cluster Mac) by its name: one row per machine, after This Mac, Remote and Cloud.
        case otherMac(String)
        case place(ActivityModelEntry.Place)
        case runningNow
        case failedToday

        /// The candidates' list this item shows; nil for an item over the models answer.
        var candidateList: ModelCandidateRules.List? {
            switch self {
            case .usableNow: .usableNow
            case .bookmarked: .bookmarked
            case .found: .found
            default: nil
            }
        }

        /// The model groupings by provider name and Settings' form, drawn from the models answer; the sidebar's provider rows
        /// come from the catalog instead (`models.providers.in-sidebar`).
        var isProviderModelsGroup: Bool {
            switch self {
            case .provider: true
            default: false
            }
        }

        var section: Section {
            switch self {
            case .allModels, .usableNow, .bookmarked, .found: .models
            case .provider, .providerPage, .addProvider: .providers
            case .defaults, .downloads: .setup
            case .cluster: .clusters
            case .place, .otherMac: .places
            case .runningNow, .failedToday: .work
            }
        }

        var title: String {
            switch self {
            case .allModels: "All Models"
            case .provider(let name): name
            case .providerPage(let type): type
            case .addProvider: ModelsProviderRules.addButtonTitle
            case .defaults: "Defaults"
            case .downloads: "Downloads"
            case .cluster(let id): id
            case .usableNow: "Usable now"
            case .bookmarked: "Bookmarked"
            case .found: "Found"
            case .otherMac(let name): name
            case .place(let place): place.title
            case .runningNow: "Running now"
            case .failedToday: "Failed today"
            }
        }

        var icon: String {
            switch self {
            case .allModels: "cpu"
            case .provider, .providerPage: "shippingbox"
            case .addProvider: "plus"
            case .defaults: "slider.horizontal.3"
            case .downloads: "arrow.down.circle"
            case .cluster: "server.rack"
            case .usableNow: "checkmark.circle"
            case .bookmarked: "bookmark"
            case .found: "magnifyingglass"
            case .otherMac: "desktopcomputer"
            case .place(let place): place.icon
            case .runningNow: "play.circle"
            case .failedToday: "exclamationmark.triangle"
            }
        }

        /// The accessibility id's last part: `models.sidebar.<item>`.
        var identifier: String {
            switch self {
            case .allModels: "allModels"
            case .provider(let name): "provider.\(name)"
            case .providerPage(let type): "providerPage.\(type)"
            case .addProvider: "addProvider"
            case .defaults: "defaults"
            case .downloads: "downloads"
            case .cluster(let id): "cluster.\(id)"
            case .usableNow: "usableNow"
            case .bookmarked: "bookmarked"
            case .found: "found"
            case .otherMac(let name): "otherMac.\(name)"
            case .place(let place): "place.\(place.rawValue)"
            case .runningNow: "runningNow"
            case .failedToday: "failedToday"
            }
        }
    }

    /// What the detail pane shows for a sidebar item (`models.providers.add-button-at-sidebar-foot`): the sidebar foot's Add
    /// Provider opens the find-and-add page in the pane, never a sheet; a provider opens its page; a Models list its cards;
    /// every other item the one table.
    enum Detail: Equatable, Sendable {
        case findProvider
        case providerPage(String)
        case defaults, downloads
        case cluster(String)
        case candidates(ModelCandidateRules.List)
        case table
    }

    /// The item the sidebar foot's Add Provider button selects.
    static let addButtonItem = Item.addProvider

    static func detail(for item: Item?) -> Detail {
        switch item {
        case .addProvider: .findProvider
        case .providerPage(let type): .providerPage(type)
        case .defaults: .defaults
        case .downloads: .downloads
        case .cluster(let id): .cluster(id)
        default: item?.candidateList.map(Detail.candidates) ?? .table
        }
    }

    /// Every item, by section, in the sidebar's order.
    static let items: [(section: Section, items: [Item])] = [
        (.models, [.allModels, .usableNow, .bookmarked, .found]),
        (.setup, [.defaults, .downloads]),
        (.places, [.place(.thisMac), .place(.remote), .place(.cloud)]),
        (.work, [.runningNow, .failedToday])
    ]

    /// `items` for a build tier: with the models-tab gate off, Downloads is not a row.
    static func items(modelsTabEnabled: Bool) -> [(section: Section, items: [Item])] {
        modelsTabEnabled ? items : items.map { group in (section: group.section, items: group.items.filter { $0 != .downloads }) }
    }

    /// One drawn sidebar item: the item, its words and the count of its rows needing you.
    struct SidebarEntry: Equatable {
        let item: Item
        let title: String
        let icon: String
        let badge: Int
    }

    /// The sidebar over the one list: each section's items with their badges, the Providers section after Models with one
    /// item per provider the list names (local runtimes first, then cloud, each by name). Places lists This Mac, Remote, Cloud,
    /// then `otherMacs` (a paired or cluster Mac each), in that order.
    /// `modelsTabEnabled` is the build tier's gate (`FeatureManager.isSettingsModelsTabEnabled`): when off, the Downloads row is not drawn.
    static func sidebar(
        _ models: [ActivityModelEntry], modelsTabEnabled: Bool = true, otherMacs: [String] = []
    ) -> [(section: Section, entries: [SidebarEntry])] {
        var result: [(section: Section, entries: [SidebarEntry])] = []
        for group in items(modelsTabEnabled: modelsTabEnabled) {
            let items = group.section == .places ? group.items + otherMacs.map { Item.otherMac($0) } : group.items
            result.append((section: group.section, entries: items.map {
                SidebarEntry(item: $0, title: $0.title, icon: $0.icon, badge: badge($0, in: models))
            }))
            if group.section == .models {
                let entries = providers(in: models).map {
                    SidebarEntry(item: .provider($0), title: $0, icon: Item.provider($0).icon, badge: badge(.provider($0), in: models))
                }
                result.append((section: .providers, entries: entries))
            }
        }
        return result
    }

    /// Every provider the one list names, This Mac's first, then remote, then cloud, each place's by name.
    static func providers(in models: [ActivityModelEntry]) -> [String] {
        let order = Dictionary(uniqueKeysWithValues: ActivityModelEntry.Place.allCases.enumerated().map { ($1, $0) })
        var best: [String: Int] = [:]
        for model in models { best[model.provider] = min(best[model.provider] ?? .max, order[model.place] ?? .max) }
        return best.keys.sorted { (best[$0]!, $0.lowercased()) < (best[$1]!, $1.lowercased()) }
    }

    /// The rows whose name, provider or licence holds the query, ignoring case and accents; every row for an empty query
    /// (`models.search.over-every-model`).
    static func search(_ rows: [ActivityModelEntry], query: String) -> [ActivityModelEntry] {
        let words = query.split(separator: " ").map(String.init)
        guard !words.isEmpty else { return rows }
        return rows.filter { row in
            let text = [row.name, row.provider, row.place.title, row.licence ?? ""].joined(separator: " ")
            return words.allSatisfy { text.range(of: $0, options: [.caseInsensitive, .diacriticInsensitive]) != nil }
        }
    }

    /// The rows an item groups: This Mac's models, a place's, what is in flight now, what failed today.
    static func rows(_ item: Item, in models: [ActivityModelEntry]) -> [ActivityModelEntry] {
        let rows: [ActivityModelEntry]
        switch item {
        case .usableNow, .bookmarked, .found: rows = []  // drawn from the candidates, not the models answer
        case .allModels: rows = models
        case .provider(let name): rows = models.filter { $0.provider == name }
        case .providerPage, .addProvider: rows = []  // drawn from the provider catalog, not the models answer
        case .defaults, .downloads, .cluster: rows = []  // their own pages, not the models answer
        case .otherMac(let name): rows = models.filter { $0.place == .remote && $0.provider == name }
        case .place(let place): rows = models.filter { $0.place == place }
        case .runningNow: rows = models.filter { $0.active || !$0.usingNow.isEmpty }
        case .failedToday: rows = models.filter { $0.lastFailed != nil }
        }
        return needsYouFirst(rows)
    }

    /// The rows needing the person, counted for the item's badge.
    static func badge(_ item: Item, in models: [ActivityModelEntry]) -> Int {
        rows(item, in: models).filter(\.needsYou).count
    }

    /// Rows needing you first; the engine's order kept within each half.
    static func needsYouFirst(_ rows: [ActivityModelEntry]) -> [ActivityModelEntry] {
        rows.filter(\.needsYou) + rows.filter { !$0.needsYou }
    }

    /// The row's one button (`activity.pane.fix-button-has-words`): the fix of its newest failure when it has one, else its
    /// state verb (Unload on a loaded model, Delete on an installed one); nil when there is nothing to press.
    static func button(for row: ActivityModelEntry) -> String? {
        if let failure = row.lastFailed {
            return fixWords(failure.button) ?? (row.loaded ? "Unload" : nil)
        }
        if row.account == .needsKey { return "Add Key…" }
        if row.loaded { return "Unload" }
        return row.modelType != nil && row.modelId != nil ? "Delete" : nil
    }

    /// The address a person typed into Add by id or URL, trimmed; nil when it is blank (nothing is sent).
    static func addAddress(_ typed: String) -> String? {
        let trimmed = typed.trimmingCharacters(in: .whitespacesAndNewlines)
        return trimmed.isEmpty ? nil : trimmed
    }

    /// What the window says when the engine refuses an address: the engine's own words, else the status.
    static func addRefusal(code: Int, engineWords: String?) -> String {
        engineWords ?? "The engine could not add this model (HTTP \(code))."
    }

    /// A failure's first action in the verbs' words; nil for an action the window has no word for.
    static func fixWords(_ action: String?) -> String? {
        switch action {
        case "retry", "resume": "Retry"
        case "open-settings": "Open Settings"
        case "choose-model": "Choose a Model"
        case "reconnect": "Reconnect"
        default: nil
        }
    }

    /// A place's state: the probe's answer for the provider, `unknown` when no row of it carries one
    /// (`ai.where.place-status-is-probed`); never worked out from a key alone.
    enum PlaceStatus: Equatable, Sendable {
        case ready, needsKey, notReachable, unknown
    }

    /// The probed state of a provider or place: its worst account among the rows listed under it.
    static func placeStatus(provider: String, in models: [ActivityModelEntry]) -> PlaceStatus {
        let accounts = models.filter { $0.provider == provider }.compactMap(\.account)
        if accounts.contains(.notReachable) { return .notReachable }
        if accounts.contains(.needsKey) { return .needsKey }
        return accounts.isEmpty ? .unknown : .ready
    }

    /// The row the Inspector shows: the selected id among the item's listed rows; nil when none is selected or it is not listed.
    /// The verbs a model row takes in the context menu, in order (`models.window.columns-and-verbs-are-activitys`).
    static let rowVerbs = ["Unload", "Delete"]

    /// Activity's Mail rule for several rows selected: a verb is offered when ANY selected row's one button is it, and it
    /// applies to those rows only, skipping the rest.
    static func targets(of verb: String, in rows: [ActivityModelEntry]) -> [ActivityModelEntry] {
        rows.filter { button(for: $0) == verb }
    }

    static func selectedRow(_ id: ActivityModelEntry.ID?, in rows: [ActivityModelEntry]) -> ActivityModelEntry? {
        id.flatMap { id in rows.first { $0.id == id } }
    }

    /// One labelled line of the Inspector.
    struct InspectorLine: Equatable, Sendable {
        let label: String
        let value: String
    }

    /// The Inspector's lines for a selected row (`models.window.is-activitys-shape`): what the one list says of it, "—" where
    /// nothing measures it.
    static func inspectorLines(for row: ActivityModelEntry) -> [InspectorLine] {
        [
            InspectorLine(label: "Name", value: row.name),
            InspectorLine(label: "Where", value: row.provider),
            InspectorLine(label: "Runs on", value: row.place.title),
            InspectorLine(label: "Cost", value: row.costWords),
            InspectorLine(label: "Size", value: row.sizeWords),
            InspectorLine(label: "Memory", value: row.memoryWords),
            InspectorLine(label: "Fits here", value: row.fitsNote.map { "\(row.fitsWords): \($0)" } ?? row.fitsWords),
            InspectorLine(label: "Licence", value: row.licence ?? "—"),
            InspectorLine(label: "Account", value: row.accountWords),
            InspectorLine(label: "Using now", value: row.usingNow.isEmpty ? "—" : row.usingNow.joined(separator: ", ")),
            InspectorLine(label: "Today", value: row.pagesToday + row.callsToday == 0 ? "—"
                          : "\(row.pagesToday) pages · \(row.callsToday) calls"),
            InspectorLine(label: "Last failed", value: row.lastFailed?.words ?? "—")
        ]
    }
}
