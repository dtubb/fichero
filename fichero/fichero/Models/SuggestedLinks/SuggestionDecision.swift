import Foundation

/// How a suggestion is decided. `Not Now` is the engine's `deferred`.
enum SuggestionDecision: String {
    case accepted, rejected, deferred

    var verb: String {
        switch self {
        case .accepted: "Accept"
        case .rejected: "Reject"
        case .deferred: "Not Now"
        }
    }
}
