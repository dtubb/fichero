import Foundation

/// What one grouped read is of: a document, with or without its children (#3186).
struct ClaimGraphKey: Hashable {
    let documentId: String
    let includeChildren: Bool
}
