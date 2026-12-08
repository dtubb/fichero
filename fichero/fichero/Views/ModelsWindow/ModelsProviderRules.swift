import Foundation

/// The rules of the Models and Cluster window's Providers section, apart from any view (`models.providers.in-sidebar`,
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
        var id: String { type }
    }

    /// One row per catalog entry, in the catalog's order. A provider not added is `.notAdded`; an added one is an error
    /// when it carries one, off when disabled, "needs a key" when it is a cloud provider with no key, "key saved" with a
    /// key, and "ready" when it takes none (a local runtime or a built-in).
    static func rows(catalog: [CatalogLine], added: [AddedLine]) -> [Row] {
        let addedByType = Dictionary(added.map { ($0.type, $0) }, uniquingKeysWith: { first, _ in first })
        return catalog.map { line in
            guard let mine = addedByType[line.type] else {
                return Row(type: line.type, name: line.name, summary: line.summary, isAdded: false, state: .notAdded)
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
            return Row(type: line.type, name: line.name, summary: line.summary, isAdded: true, state: state)
        }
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

    /// The Add Provider button's words at the sidebar's foot.
    static let addButtonTitle = "Add Provider"
}
