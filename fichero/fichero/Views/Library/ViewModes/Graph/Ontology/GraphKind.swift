import FicheroAPIClient
import Foundation

/// The kinds the graph's kinds control offers (kg-rendering:
/// `kg.render.graph-shows-chosen-kinds`, `kg.render.first-focus-is-a-person`; #6774).
enum GraphKind: String, CaseIterable, Identifiable {
    case people, places, organisations, events, keywords

    var id: String { rawValue }

    var label: String {
        switch self {
        case .people: "People"
        case .places: "Places"
        case .organisations: "Organisations"
        case .events: "Events"
        case .keywords: "Keywords"
        }
    }

    /// The engine's entity type each kind shows.
    var entityType: Components.Schemas.EntityTypeOutput {
        switch self {
        case .people: .person
        case .places: .location
        case .organisations: .organization
        case .events: .event
        case .keywords: .concept
        }
    }

    /// People, organisations and places are on until changed; events and keywords are off.
    static let defaults: Set<GraphKind> = [.people, .organisations, .places]

    /// Persisted form: the raw values, sorted, comma-joined.
    static func encode(_ kinds: Set<GraphKind>) -> String {
        kinds.map(\.rawValue).sorted().joined(separator: ",")
    }

    /// `nil` raw (never chosen) is the defaults; an empty string is "none chosen".
    static func decode(_ raw: String?) -> Set<GraphKind> {
        guard let raw else { return defaults }
        return Set(raw.split(separator: ",").compactMap { GraphKind(rawValue: String($0)) })
    }

    /// Whether a node of this entity type is drawn. A node with no type is not a chosen kind.
    static func shows(
        _ type: Components.Schemas.EntityTypeOutput?,
        in kinds: Set<GraphKind>
    ) -> Bool {
        guard let type else { return false }
        return kinds.contains { $0.entityType == type }
    }

    /// The entity the graph opens on with nothing chosen: the most corroborated person,
    /// else the most corroborated name of a shown kind. Ties keep the list order.
    static func firstFocus(
        among entities: [Components.Schemas.KnowledgeEntity],
        shown kinds: Set<GraphKind>
    ) -> String? {
        func best(_ list: [Components.Schemas.KnowledgeEntity]) -> String? {
            var pickId: String?
            var pickCount = -1
            for entity in list {
                guard let id = entity.id else { continue }
                let count: Int = entity.corroborationCount ?? 0
                if count > pickCount {
                    pickId = id
                    pickCount = count
                }
            }
            return pickId
        }
        return best(entities.filter { $0.entityType == .person })
            ?? best(entities.filter { shows($0.entityType, in: kinds) })
    }
}
