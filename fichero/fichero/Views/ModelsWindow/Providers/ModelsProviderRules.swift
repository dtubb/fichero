import Foundation

/// The rules of the Models and Providers window's Providers section, apart from any view (`models.providers.in-sidebar`,
/// `models.providers.find`, `models.providers.add-button-at-sidebar-foot`, #6588): which provider rows exist, the words of
/// each row's state, and how search splits them into Added and Available.
enum ModelsProviderRules {
    /// What the sidebar needs of one catalog entry; the engine's catalog answer is mapped into this at the edge.
    struct CatalogLine: Equatable, Sendable {
        let type: String
        let name: String
        let summary: String
        let isLocal: Bool
        /// Built into macOS (Apple Vision, Apple Intelligence): nothing to configure.
        let isBuiltin: Bool
        let hasKey: Bool
        var keyURL: String?
        var readsPictures = false
        /// The catalog's bundled logo and its own SF Symbol and colour name (`models.providers.logos`).
        var logoAsset: String?
        var symbol = "puzzlepiece.extension"
        var colorName = ""
        /// What it is, who makes it and its own page (`models.providers.about-and-link`).
        var about: String?
        var madeBy: String?
        var homepage: String?
    }

    /// What the sidebar needs of one provider the person has added.
    struct AddedLine: Equatable, Sendable {
        let type: String
        let enabled: Bool
        let hasKey: Bool
        /// The engine's words when this provider's state could not be read or its last test failed.
        let error: String?
    }

    enum State: Equatable, Sendable {
        case keySaved, needsKey, off, ready, notAdded
        case error(String)

        var words: String {
            switch self {
            case .keySaved: "Key saved"
            case .needsKey: "Needs a key"
            case .off: "Off"
            case .ready: "Ready"
            case .notAdded: "Not added"
            case .error(let why): "Error: \(why)"
            }
        }

        var needsYou: Bool {
            switch self {
            case .needsKey, .error: true
            default: false
            }
        }
    }

    struct Row: Equatable, Sendable, Identifiable {
        let type: String
        let name: String
        let summary: String
        let isAdded: Bool
        let state: State
        /// A cloud provider: it takes a key, which the add page asks for.
        let takesKey: Bool
        let keyURL: String?
        let readsPictures: Bool
        let isLocal: Bool
        var logoAsset: String?
        var symbol = "puzzlepiece.extension"
        var colorName = ""
        var about: String?
        var madeBy: String?
        var homepage: String?
        var id: String { type }

        /// This row after a change the window made itself (a key saved or removed, the provider removed), so the store
        /// updates one row in place rather than reading every row again (#4824).
        func with(state: State, isAdded: Bool? = nil) -> Row {
            Row(type: type, name: name, summary: summary, isAdded: isAdded ?? self.isAdded, state: state, takesKey: takesKey,
                keyURL: keyURL, readsPictures: readsPictures, isLocal: isLocal, logoAsset: logoAsset, symbol: symbol,
                colorName: colorName, about: about, madeBy: madeBy, homepage: homepage)
        }

        /// The logo the sidebar row, the add page and the provider page draw: the catalog entry's `logoAsset`, else its symbol.
        var logo: ProviderLogo { ProviderLogo(asset: logoAsset, symbol: symbol) }
    }

    /// One row per catalog entry, in the catalog's order. A provider not added is `.notAdded`; an added one is an error
    /// when it carries one, off when disabled, "needs a key" when it is a cloud provider with no key, "key saved" with a
    /// key, and "ready" when it takes none (a local runtime or a built-in).
    static func rows(catalog: [CatalogLine], added: [AddedLine]) -> [Row] {
        let addedByType = Dictionary(added.map { ($0.type, $0) }, uniquingKeysWith: { first, _ in first })
        return catalog.map { line in
            guard let mine = addedByType[line.type] else {
                return row(line, added: false, state: .notAdded)
            }
            let state: State
            if let error = mine.error {
                state = .error(error)
            } else if !mine.enabled {
                state = .off
            } else if line.isLocal || line.isBuiltin {
                state = .ready
            } else {
                state = mine.hasKey ? .keySaved : .needsKey
            }
            return row(line, added: true, state: state)
        }
    }

    private static func row(_ line: CatalogLine, added: Bool, state: State) -> Row {
        Row(type: line.type, name: line.name, summary: line.summary, isAdded: added, state: state,
            takesKey: !line.isLocal && !line.isBuiltin, keyURL: line.keyURL, readsPictures: line.readsPictures, isLocal: line.isLocal,
            logoAsset: line.logoAsset, symbol: line.symbol, colorName: line.colorName, about: line.about, madeBy: line.madeBy,
            homepage: line.homepage)
    }

    /// The words of the add page (`models.providers.add`): what the provider is, what it costs, what it reads.
    static func addWords(for row: Row) -> AddWords {
        AddWords(
            what: row.summary,
            cost: row.isLocal ? "Runs on this Mac: no cost." : "Billed by \(row.name) to your account, by use.",
            reads: row.readsPictures ? "Reads page pictures and text." : "Reads text only.")
    }

    struct AddWords: Equatable, Sendable {
        let what: String
        let cost: String
        let reads: String
    }

    /// Whether Save is offered: a provider that takes a key needs one typed (spaces around it do not count); any other adds
    /// with nothing typed.
    static func canSave(_ row: Row, key: String) -> Bool {
        !row.takesKey || !key.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    /// The rows split into Added and Available by a query: every word must be in the name, the type or the summary,
    /// ignoring case and accents; an empty query keeps every row. Added rows needing the person come first.
    static func groups(_ rows: [Row], query: String) -> (added: [Row], available: [Row]) {
        let words = query.split(separator: " ").map(String.init)
        let kept = rows.filter { row in
            let text = [row.name, row.type, row.summary].joined(separator: " ")
            return words.allSatisfy { text.range(of: $0, options: [.caseInsensitive, .diacriticInsensitive]) != nil }
        }
        let added = kept.filter(\.isAdded)
        return (added.filter { $0.state.needsYou } + added.filter { !$0.state.needsYou }, kept.filter { !$0.isAdded })
    }

    /// The sidebar's provider rows split by where they run (owner 2026-12-09): Local holds the catalog's local entries
    /// (runtimes and built-ins), Cloud the rest, each the added rows (needing you first) and, while searching, the available
    /// ones too; Cloud also holds every provider that has a model in the cloud list.
    /// The catalog's own `isLocal` flag decides; nothing else.
    static func sidebarSplit(
        _ rows: [Row], query: String, models: [ActivityModelEntry] = []
    ) -> (local: [Row], cloud: [Row]) {
        let found = groups(rows, query: query)
        let searching = !query.trimmingCharacters(in: .whitespaces).isEmpty
        let shown = found.added + (searching ? found.available : [])
        // A cloud provider with a model in the cloud list has its row though it is not marked added
        // (`models.window.cloud-rows-are-the-cloud-lists-providers`, #8110).
        let listed = found.available.filter { row in
            !row.isLocal && !shown.contains(where: { $0.type == row.type })
                && models.contains { $0.place == .cloud && Self.models(of: row, in: [$0]).count == 1 }
        }
        return (shown.filter(\.isLocal), (shown + listed).filter { !$0.isLocal })
    }

    /// The Add Provider page's providers, Local then Cloud by the catalog's flag, every catalog provider (added ones too, with
    /// their state), filtered by the same words as the search (`models.providers.add`).
    static func addPageSections(_ rows: [Row], query: String) -> (local: [Row], cloud: [Row]) {
        let found = groups(rows, query: query)
        let all = found.added + found.available
        return (all.filter(\.isLocal), all.filter { !$0.isLocal })
    }

    /// What the provider page's key field offers besides typing, by the row's state: Remove Key with a key saved, nothing
    /// else. A paste saves and replaces the key, and a saved key is tested by itself (`models.providers.key-saves-on-paste`).
    static func keyActions(_ row: Row) -> [String] {
        guard row.takesKey, row.isAdded, row.state != .needsKey else { return [] }
        return ["Remove Key"]
    }

    /// A saved key as the page shows it: four dots and its last four characters, or dots alone for a short key.
    static func masked(_ key: String?) -> String? {
        guard let key, !key.isEmpty else { return nil }
        return key.count > 8 ? "••••" + key.suffix(4) : "••••"
    }

    /// The local runtime's own controls a provider page carries (`models.providers.settings-links-here`): the app's managed
    /// runtimes (`ManagedLocalRuntime`) show their downloadable models; MLX also its runtime provisioning and its services'
    /// Start and Stop. Any other provider, none.
    enum RuntimeControls: Equatable, Sendable { case none, models, runtimeAndModels }

    static func runtimeControls(_ row: Row) -> RuntimeControls {
        guard row.isLocal, ManagedLocalRuntime.contains(row.type) else { return .none }
        return row.type == "omlx" ? .runtimeAndModels : .models
    }

    /// The models answer's rows that belong to a provider row (`models.window.sidebar-is-a-tree-of-places`): by the local-models
    /// routes' runtime (`omlx`, `kraken`, …), else by the provider's name with the catalog's note in brackets left off
    /// ("MLX (Local)" is the answer's "MLX").
    static func models(of row: Row, in models: [ActivityModelEntry]) -> [ActivityModelEntry] {
        let name = row.name.components(separatedBy: " (").first ?? row.name
        return models.filter { $0.modelType == row.type || $0.provider == row.name || $0.provider == name }
    }

    /// Where the provider runs, in words.
    static func whereItRuns(_ row: Row) -> String { row.isLocal ? "On this Mac" : "In the cloud, by \(row.name)" }

    /// The Add Provider button's words at the sidebar's foot.
    static let addButtonTitle = "Add Provider"
}
