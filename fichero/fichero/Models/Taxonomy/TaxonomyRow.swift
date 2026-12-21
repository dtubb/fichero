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
