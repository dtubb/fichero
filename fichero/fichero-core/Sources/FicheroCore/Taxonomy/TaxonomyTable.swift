import Foundation

/// One category as the engine's tree read has it (`CategoryRow`).
public struct TaxonomyCategoryWire: Decodable {
    public let key: String
    public let label: String
    public let parentKey: String?
    public let retired: Bool
    public let own: Int
    public let beneath: Int
    public let proposed: Int

    public init(key: String, label: String, parentKey: String?, retired: Bool, own: Int, beneath: Int, proposed: Int) {
        self.key = key
        self.label = label
        self.parentKey = parentKey
        self.retired = retired
        self.own = own
        self.beneath = beneath
        self.proposed = proposed
    }

    enum CodingKeys: String, CodingKey {
        case key, label, retired, own, beneath, proposed
        case parentKey = "parent_key"
    }
}

private struct TaxonomyTreeWire: Decodable {
    let categories: [TaxonomyCategoryWire]
}

/// The engine's tree read as indented rows (`TaxonomyRow`).
public enum TaxonomyTable {
    /// Rows in tree order (a parent, then its children in the engine's order). A category whose parent is
    /// not in the tree is shown at the top, never dropped.
    public static func rows(from data: Data) throws -> [TaxonomyRow] {
        rows(from: try JSONDecoder().decode(TaxonomyTreeWire.self, from: data).categories)
    }

    public static func rows(from categories: [TaxonomyCategoryWire]) -> [TaxonomyRow] {
        let known = Set(categories.map(\.key))
        var children: [String?: [TaxonomyCategoryWire]] = [:]
        for category in categories {
            let parent = category.parentKey.flatMap { known.contains($0) ? $0 : nil }
            children[parent, default: []].append(category)
        }
        var out: [TaxonomyRow] = []
        var seen = Set<String>()
        func walk(_ parent: String?, _ depth: Int) {
            for category in children[parent] ?? [] where seen.insert(category.key).inserted {
                out.append(TaxonomyRow(
                    key: category.key, label: category.label, depth: depth, own: category.own,
                    beneath: category.beneath, proposed: category.proposed, retired: category.retired))
                walk(category.key, depth + 1)
            }
        }
        walk(nil, 0)
        return out
    }
}
