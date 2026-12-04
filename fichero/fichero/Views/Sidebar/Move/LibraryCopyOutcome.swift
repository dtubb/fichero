import Foundation

/// How many copies a batch made, and why it stopped if it did.
struct LibraryCopyOutcome: Equatable {
    var copied = 0
    var failure: String?
}
