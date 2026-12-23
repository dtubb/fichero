import Foundation

/// The taxonomy as a table (`proto.taxonomy.browser-is-a-table-with-counts`, #7936): the engine's tree
/// (`GET /api/taxonomy/trees/{tree}`) read as rows, each category at its depth with the count of what is in
/// it, beneath it, and proposed. The engine computes the counts; this only orders and indents them.
public struct TaxonomyRow: Equatable, Identifiable, Sendable {
    public let key: String
    public let label: String
    public let depth: Int
    public let own: Int
    public let beneath: Int
    public let proposed: Int
    public let retired: Bool
    public var id: String { key }

    public init(key: String, label: String, depth: Int, own: Int, beneath: Int, proposed: Int, retired: Bool) {
        self.key = key
        self.label = label
        self.depth = depth
        self.own = own
        self.beneath = beneath
        self.proposed = proposed
        self.retired = retired
    }
}
