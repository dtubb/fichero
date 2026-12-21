import Foundation

/// The engine's tree read as indented rows (`TaxonomyRow`).
enum TaxonomyTable {
    private struct Wire: Decodable {
        struct Category: Decodable {
            let key: String
            let label: String
            let parentKey: String?
            let retired: Bool
            let own: Int
            let beneath: Int
            let proposed: Int
            enum CodingKeys: String, CodingKey { case key, label, retired, own, beneath, proposed; case parentKey = "parent_key" }
        }
        let categories: [Category]
    }

    /// Rows in tree order (a parent, then its children in the engine's order). A category whose parent is
    /// not in the tree is shown at the top, never dropped.
    static func rows(from data: Data) throws -> [TaxonomyRow] {
        let cats = try JSONDecoder().decode(Wire.self, from: data).categories
        let known = Set(cats.map(\.key))
        var children: [String?: [Wire.Category]] = [:]
        for c in cats { children[c.parentKey.flatMap { known.contains($0) ? $0 : nil }, default: []].append(c) }
        var out: [TaxonomyRow] = []
        var seen = Set<String>()
        func walk(_ parent: String?, _ depth: Int) {
            for c in children[parent] ?? [] where seen.insert(c.key).inserted {
                out.append(TaxonomyRow(key: c.key, label: c.label, depth: depth, own: c.own, beneath: c.beneath,
                                       proposed: c.proposed, retired: c.retired))
                walk(c.key, depth + 1)
            }
        }
        walk(nil, 0)
        return out
    }
}
