import Foundation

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
