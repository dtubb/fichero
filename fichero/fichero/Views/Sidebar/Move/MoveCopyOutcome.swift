import Foundation

/// What a Move To or Copy To did: the words for a refusal or failure (nil when all went) and how many items landed.
struct MoveCopyOutcome {
    var message: String?
    var appliedCount: Int
}
