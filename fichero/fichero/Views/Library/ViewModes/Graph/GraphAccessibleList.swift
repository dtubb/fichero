import FicheroAPIClient
import Foundation

/// The graph's names and statements as rows a keyboard and VoiceOver can reach (#6779). The
/// drawn canvas has tap targets only; the list shows the same nodes and edges.
enum GraphAccessibleList {
    enum Target: Equatable {
        case name(String)
        case statement(claimId: String, entityId: String)
    }

    struct Row: Identifiable, Equatable {
        let id: String
        let label: String
        let target: Target
    }

    /// One row per name, then one per statement whose two ends are both names in `nodes`.
    static func rows(nodes: [GraphNode], edges: [GraphEdge], degrees: [String: Int]) -> [Row] {
        var rows: [Row] = nodes.map { node in
            let count = degrees[node.id] ?? 0
            let kind = node.kind.map { ", \($0.rawValue)" } ?? ""
            let connections = count == 1 ? "1 connection" : "\(count) connections"
            return Row(id: "name:\(node.id)", label: "\(node.name)\(kind), \(connections)", target: .name(node.id))
        }
        let names = Dictionary(nodes.map { ($0.id, $0.name) }, uniquingKeysWith: { first, _ in first })
        for edge in edges {
            guard let subject = names[edge.source], let object = names[edge.target] else { continue }
            rows.append(Row(
                id: "statement:\(edge.claimId)",
                label: "\(subject) \(edge.predicate) \(object)",
                target: .statement(claimId: edge.claimId, entityId: edge.source)
            ))
        }
        return rows
    }
}
