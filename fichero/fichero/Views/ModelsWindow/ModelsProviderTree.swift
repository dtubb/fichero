import Foundation

/// The Models and Providers window's list as a tree (`models.window.list-is-a-tree`, #6588): one group per provider or
/// runtime, its models under it, like Finder's list view. The rules are apart from any view.
enum ModelsProviderTree {
    /// One provider's group: its models in the order given, and the totals its own row shows.
    struct Group: Equatable, Identifiable, Sendable {
        let provider: String
        let models: [ActivityModelEntry]
        var id: String { provider }

        /// The sum of the sizes the engine measured; "—" when none is.
        var sizeWords: String { Self.total(models.compactMap(\.sizeBytes), style: .file) }
        /// The sum of the memory the engine measured; "—" when none is.
        var memoryWords: String { Self.total(models.compactMap(\.memoryBytes), style: .memory) }
        /// Whether a model of the group needs the person.
        var needsYou: Bool { models.contains(where: \.needsYou) }

        private static func total(_ bytes: [Int], style: ByteCountFormatter.CountStyle) -> String {
            bytes.isEmpty ? "—" : ByteCountFormatter.string(fromByteCount: Int64(bytes.reduce(0, +)), countStyle: style)
        }
    }

    /// The groups of the rows: one per provider, in the order a provider first appears.
    static func groups(_ rows: [ActivityModelEntry]) -> [Group] {
        var order: [String] = []
        var byProvider: [String: [ActivityModelEntry]] = [:]
        for row in rows {
            if byProvider[row.provider] == nil { order.append(row.provider) }
            byProvider[row.provider, default: []].append(row)
        }
        return order.map { Group(provider: $0, models: byProvider[$0] ?? []) }
    }

    /// Which groups the person closed, per sidebar item: every group starts open and an item keeps its own choice while the
    /// window is open (`models.window.list-is-a-tree`).
    struct Expansion: Equatable, Sendable {
        private var closed: [ModelsWindowModel.Item: Set<String>] = [:]

        func isOpen(_ provider: String, in item: ModelsWindowModel.Item) -> Bool {
            !(closed[item]?.contains(provider) ?? false)
        }

        mutating func set(_ provider: String, open: Bool, in item: ModelsWindowModel.Item) {
            if open { closed[item]?.remove(provider) } else { closed[item, default: []].insert(provider) }
        }
    }
}
