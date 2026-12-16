import Foundation

/// The four queues the engine keeps (`/api/claims/queues/{state}`), named as the engine names them.
enum StatementQueueState: String, CaseIterable, Identifiable {
    case unreviewed, shortlisted, curated, rejected

    var id: String { rawValue }

    var title: String {
        switch self {
        case .unreviewed: "To Check"
        case .shortlisted: "Shortlisted"
        case .curated: "Accepted"
        case .rejected: "Rejected"
        }
    }
}
