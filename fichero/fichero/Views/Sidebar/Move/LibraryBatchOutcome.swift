import Foundation

/// How many items a move or copy batch finished, and why it stopped if it did.
struct LibraryBatchOutcome: Equatable {
    var done = 0
    var failure: String?
}
