import Foundation
import Observation

/// The pending link to a row. A main window sets it and opens the window; the window reads it and clears it.
@MainActor
@Observable
final class RecipesWindowRequest {
    static let shared = RecipesWindowRequest()
    /// The row asked for, until the window has selected it.
    var pending: RecipesWindowModel.Row?
    /// Bumped on every request, so asking for the same row twice still opens the window.
    private(set) var count = 0

    func show(_ row: RecipesWindowModel.Row) {
        pending = row
        count += 1
    }

    func take() -> RecipesWindowModel.Row? {
        defer { pending = nil }
        return pending
    }
}
