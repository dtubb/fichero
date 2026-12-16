import Foundation

/// `claim.transition`: move one statement to another curation state. The engine records the old
/// state, so the audited undo moves it back.
struct ClaimTransitionParams: Encodable {
    let claimId: String
    let toState: String
    var reason: String?

    enum CodingKeys: String, CodingKey { case claimId = "claim_id", toState = "to_state", reason }
}
