import CryptoKit
import Foundation

/// What a pane is scoped to. All fields optional: a `nil` field means "follow the
/// window's current selection" for that dimension. A non-nil `libraryId` is what
/// lets one pane show a DIFFERENT library than another in the same window.
public struct PaneScope: Codable, Sendable, Hashable {
    public var libraryId: String?
    public var documentId: String?
    public var folderId: String?

    public init(libraryId: String? = nil, documentId: String? = nil, folderId: String? = nil) {
        self.libraryId = libraryId
        self.documentId = documentId
        self.folderId = folderId
    }

    /// Follow the window's current selection on every dimension.
    public static let current = PaneScope()

    /// Whether this scope pins any dimension (vs. following the current selection).
    public var isPinned: Bool { libraryId != nil || documentId != nil || folderId != nil }
}

