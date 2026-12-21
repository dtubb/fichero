import Foundation

/// The taxonomy as a table (`proto.taxonomy.browser-is-a-table-with-counts`, #7936): the engine's tree
/// (`GET /api/taxonomy/trees/{tree}`) read as rows, each category at its depth with the count of what is in
/// it, beneath it, and proposed. The engine computes the counts; this only orders and indents them.
struct TaxonomyRow: Equatable, Identifiable {
    let key: String
    let label: String
    let depth: Int
    let own: Int
    let beneath: Int
    let proposed: Int
    let retired: Bool
    var id: String { key }
}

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

/// The card's taxonomy lines on an entity (`EntityCardSection`): its kinds, the sources' word, and each category
/// with its state, so a proposal reads as proposed and not as a fact.
enum EntityCardSection {
    static func lines(kinds: [String], sourceWord: String?, memberships: [(category: String, state: String)]) -> [String] {
        var out: [String] = []
        if !kinds.isEmpty { out.append("Kind: " + kinds.joined(separator: ", ")) }
        if let sourceWord, !sourceWord.isEmpty { out.append("Sources' word: " + sourceWord) }
        for m in memberships where m.state != "rejected" {
            out.append("Category: " + m.category + (m.state == "proposed" ? " (proposed)" : ""))
        }
        return out
    }
}
