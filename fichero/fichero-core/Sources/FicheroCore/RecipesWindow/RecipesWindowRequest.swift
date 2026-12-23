import Foundation
import Observation

/// The pending link to a row. A main window sets it and opens the window; the window reads it and clears it.
@MainActor
@Observable
public final class RecipesWindowRequest {
    public static let shared = RecipesWindowRequest()
    /// The row asked for, until the window has selected it.
    public var pending: RecipesWindowRow?
    /// Bumped on every request, so asking for the same row twice still opens the window.
    public private(set) var count = 0

    public func show(_ row: RecipesWindowRow) {
        pending = row
        count += 1
    }

    public func take() -> RecipesWindowRow? {
        defer { pending = nil }
        return pending
    }
}
