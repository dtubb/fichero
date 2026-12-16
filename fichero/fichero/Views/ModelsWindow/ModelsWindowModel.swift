import Foundation
import SwiftUI

/// The rules of the Models and Providers window's list, apart from any view (`models.window.is-activitys-shape`,
/// `models.window.needs-you-badge`, `models.window.columns-and-verbs-are-activitys`, #6588): the sidebar's sections, the
/// rows needing you counted and sorted first, and the row's one button.
enum ModelsWindowModel {
    /// The window's scene id: `openWindow(id: ModelsWindowModel.windowID)`.
    static let windowID = "models-cluster"
    /// The scene's title, which the Window menu lists.
    static let windowTitle = "Models & Providers"
    /// The Window menu item's chord, ⌥⌘9: ⌥⌘0 is Activity's, ⌥⌘1–5 are the workspaces.
    static let menuShortcutKey: KeyEquivalent = "9"
    static let menuShortcutModifiers: EventModifiers = [.option, .command]

    /// The sidebar's sections (`models.window.providers-and-models-in-the-sidebar`, `models.window.places-in-order`, owner
    /// 2026-12-09): Models (every model, then the found cards), then by where a model runs: Local (this Mac), Shared Fichero
    /// Projects (another Mac's Fichero Server), Cloud (one call at a time for a step run here), Clusters (a whole recipe sent
    /// off), then Setup and Work.
    enum Section: String, CaseIterable, Sendable {
        case models, local, shared, cloud, clusters, setup, work

        var title: String {
            switch self {
            case .models: "Models"
            case .local: "Local"
            case .shared: "Shared Fichero Projects"
            case .cloud: "Cloud"
            case .clusters: "Clusters"
            case .setup: "Setup"
            case .work: "Work"
            }
        }

        /// The section's short footer: what running there means. Cloud answers a step's calls one at a time while the step
        /// runs here; a cluster takes the whole recipe and sends the results back.
        var hint: String? {
            switch self {
            case .local: "Runs on this Mac. Nothing leaves it."
            case .shared: "Another Mac's Fichero Server runs the step and sends the answer back."
            case .cloud: "Answers one call at a time for a step run on this Mac."
            case .clusters: "Runs a whole recipe there and sends the results back."
            case .models, .setup, .work: nil
            }
        }

        /// What an empty section says: Shared is drawn even when no other Mac shares with this one.
        var emptyWords: String? {
            self == .shared ? "No other Mac shares its Fichero Projects with this one yet." : nil
        }

        /// The section a catalog provider's row goes in, by the catalog's own local flag.
        static func forProvider(isLocal: Bool) -> Section { isLocal ? .local : .cloud }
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
        /// Hugging Face Jobs: a cluster row, since a whole recipe is sent there, not a cloud provider's (owner 2026-12-09).
        case huggingFaceJobs
        /// The Clusters heading of the sidebar's tree, over every cluster set up.
        case allClusters
        /// Another Mac sharing its Fichero Projects with this one, by its name: one row per machine in Shared.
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

        /// The item's section; nil for a provider's, which is Local or Cloud by the catalog's flag
        /// (`Section.forProvider(isLocal:)`), and for the find-and-add page, which the sidebar's foot opens.
        var section: Section? {
            switch self {
            case .allModels, .usableNow, .bookmarked, .found: .models
            case .provider, .providerPage, .addProvider: nil
            case .defaults: .setup
            case .downloads: .local
            case .cluster, .huggingFaceJobs, .allClusters: .clusters
            case .place(.thisMac): .local
            case .place(.remote), .otherMac: .shared
            case .place(.cloud): .cloud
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
            case .downloads: "Search Embeddings"
            case .cluster(let id): id
            case .huggingFaceJobs: "Hugging Face Jobs"
            case .allClusters: "Clusters"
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
            case .downloads: "magnifyingglass.circle"
            case .cluster, .allClusters: "server.rack"
            case .huggingFaceJobs: "square.stack.3d.up"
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
            case .huggingFaceJobs: "huggingFaceJobs"
            case .allClusters: "allClusters"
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
        case huggingFaceJobs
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
        case .huggingFaceJobs: .huggingFaceJobs
        default: item?.candidateList.map(Detail.candidates) ?? .table
        }
    }

    /// Every fixed item, by section, in the sidebar's order. Each where-it-runs section opens with its place's row (every model
    /// there); the view adds the catalog's providers to Local and Cloud and the set-up clusters to Clusters.
    static let items: [(section: Section, items: [Item])] = [
        // Found is the one search's Online group now (`models.search.reaches-online-for-the-words`), not a row.
        (.models, [.allModels, .usableNow, .bookmarked]),
        (.local, [.place(.thisMac)]),
        (.shared, [.place(.remote)]),
        (.cloud, [.place(.cloud)]),
        (.clusters, [.allClusters, .huggingFaceJobs]),
        // The search embedders are Local's own row now (`ModelsSidebarTree`), and what is running or failed is a filter over
        // the table (`WorkFilter`), not a row (owner 2026-12-13).
        (.setup, [.defaults])
    ]

    /// A place's heading in the sidebar's tree (`models.window.sidebar-is-a-tree-of-places`): selecting it shows every model
    /// there; its providers, Macs or clusters are its children.
    static func placeRowTitle(_ place: ActivityModelEntry.Place) -> String {
        switch place {
        case .thisMac: "Local"
        case .remote: "Shared"
        case .cloud: "Cloud"
        }
    }

    /// `items` for a build tier. The models-tab gate's one row, the search embedders, is Local's (`ModelsSidebarTree`).
    static func items(modelsTabEnabled: Bool) -> [(section: Section, items: [Item])] { items }

    /// One drawn sidebar item: the item, its words and the count of its rows needing you.
    struct SidebarEntry: Equatable {
        let item: Item
        let title: String
        let icon: String
        let badge: Int
    }

    /// The sidebar over the one list: each section's fixed items with their badges, in `Section`'s order. Shared lists its
    /// place row, then `otherMacs` (a Mac sharing its Fichero Projects with this one each). The catalog's provider rows and
    /// the set-up clusters are the view's, split by `ModelsProviderRules.sidebarSplit`.
    /// `modelsTabEnabled` is the build tier's gate (`FeatureManager.isSettingsModelsTabEnabled`): when off, the Downloads row is not drawn.
    static func sidebar(
        _ models: [ActivityModelEntry], modelsTabEnabled: Bool = true, otherMacs: [String] = []
    ) -> [(section: Section, entries: [SidebarEntry])] {
        items(modelsTabEnabled: modelsTabEnabled).map { group in
            let items = group.section == .shared ? group.items + otherMacs.map { Item.otherMac($0) } : group.items
            return (section: group.section, entries: items.map { item in
                let title = if case .place(let place) = item { placeRowTitle(place) } else { item.title }
                return SidebarEntry(item: item, title: title, icon: item.icon, badge: badge(item, in: models))
            })
        }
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
        case .defaults, .downloads, .cluster, .huggingFaceJobs, .allClusters: rows = []  // their own pages, not the models answer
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
}

extension ModelsWindowModel {
    /// The row's one button (`activity.pane.fix-button-has-words`): the fix of its newest failure when it has one, else its
    /// state verb (Unload on a loaded model, Delete on an installed one); nil when there is nothing to press.
    static func button(for row: ActivityModelEntry) -> String? {
        if isBroken(row) { return "Download again" }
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
        engineWords ?? "The Fichero Server could not add this model (HTTP \(code))."
    }

    /// A failure's first action in the verbs' words; nil for an action the window has no word for.
    static func fixWords(_ action: String?) -> String? {
        switch action {
        case "retry", "resume": "Retry"
        case "open-settings": "Open provider page"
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

    /// The fix verbs of a row's failure or missing key, offered in the context menu beside the state verbs.
    static let fixVerbs = ["Add Key…", "Retry", "Open provider page", "Download again"]

    /// An installed model that will not load (`models.row.installed-means-it-loads`): on this Mac, its newest failure is
    /// `model-broken`. It shows a red X and its one button is Download again.
    static func isBroken(_ row: ActivityModelEntry) -> Bool {
        row.modelType != nil && row.modelId != nil && row.lastFailed?.kind == "model-broken"
    }

    /// The mark before a row's name (`models.row.loaded-and-active`): a red X for a broken install, else Activity's filled mark
    /// while loaded and hollow when not.
    static func mark(for row: ActivityModelEntry) -> String { isBroken(row) ? "xmark.circle.fill" : row.symbol }

    /// The green dot of a model working now; nil when nothing is using it.
    static func showsActiveDot(_ row: ActivityModelEntry) -> Bool { row.active }

    /// The place a row sits at: the one set up under its provider and place; nil when the answer lists none.
    static func place(of row: ActivityModelEntry, in places: [ActivityModelEntry.SetUp]) -> ActivityModelEntry.SetUp? {
        places.first { $0.provider == row.provider && $0.place == row.place }
    }

    /// The Inspector's lines about the place (`models.place.egress-from-the-address`, `models.row.credit-and-limits`): where
    /// its data goes, its credit and its calls in flight; "—" where the answer has none.
    static func placeLines(for row: ActivityModelEntry, in places: [ActivityModelEntry.SetUp]) -> [InspectorLine] {
        let place = place(of: row, in: places)
        return [
            InspectorLine(label: "Data goes to", value: place?.egressWords ?? "—"),
            InspectorLine(label: "Credit", value: place?.creditWords ?? "—"),
            InspectorLine(label: "Calls", value: place?.limitsWords ?? "—")
        ]
    }

    /// What Unload says it gave back (`models.row.what-unloading-gives-back`): the names the Fichero Server let go of.
    static func unloadWords(freed: [String]) -> String {
        freed.isEmpty ? "No idle model was loaded, so nothing was freed." : "Freed \(freed.joined(separator: ", "))."
    }

    /// The Trained here lines of one trained model (`models.trained.are-rows`, `models.ground-truth.counts`).
    static func trainedLines(_ model: ActivityModelEntry.Trained) -> [InspectorLine] {
        [InspectorLine(label: "Name", value: model.name), InspectorLine(label: "Kind", value: model.kind),
         InspectorLine(label: "Size", value: model.sizeWords),
         InspectorLine(label: "Trained on", value: model.groundTruthWords)]
    }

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
