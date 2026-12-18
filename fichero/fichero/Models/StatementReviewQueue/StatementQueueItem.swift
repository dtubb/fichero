import Foundation

/// One statement in an engine review queue (`GET /api/claims/queues/{state}`, `QueueClaimItem`).
struct StatementQueueItem: Identifiable, Equatable {
    let claimId: String
    let text: String
    let curationState: String
    let entityNames: [String]
    let confidence: Double?

    var id: String { claimId }
}
