import Foundation
import Observation

/// The Recipes window's identity and the one place a link to one of its rows is held (`recipes-window.window.opens-on-the-row`).
/// The main window no longer opens the workflow canvas (`recipes-window.main-window.opening-a-step-opens-recipes`): what
/// asked for it asks for the Recipes window on that row instead.
enum RecipesWindowModel {
    /// The scene's id: `openWindow(id: RecipesWindowModel.windowID)`.
    static let windowID = "recipes"
    /// The scene's title, which the Window menu lists.
    static let windowTitle = "Recipes"

    /// A row of the window a link can select.
    enum Row: Hashable, Sendable {
        /// A step (a saved workflow) by its id.
        case step(String)
        /// The front project's recipe (its Set Up store), by the project's id.
        case recipe(String)
        /// A tool of the registry by its name.
        case tool(String)
        /// A chain by its id.
        case chain(String)
        /// The window as it is, no row.
        case none
    }

    /// The row the Recipes window opens on when the main window is asked for a workflow view, or nil when the view
    /// is not one the Recipes window edits. A pure decision, so a test can state it.
    static func row(for mode: AppViewMode) -> Row? {
        switch mode {
        case .workflow(let item): return item.map { .step($0.id) } ?? Row.none
        case .chain(let chain): return chain.map { .chain($0.id) } ?? Row.none
        default: return nil
        }
    }

    /// The main window's view mode after a request for `mode`: Library when the Recipes window took it.
    static func mainWindowMode(for mode: AppViewMode, mainWindowWorkflows: Bool) -> AppViewMode {
        guard !mainWindowWorkflows, row(for: mode) != nil else { return mode }
        return .library(nil)
    }
}

extension RecipesWindowModel {
    /// The row of a project's recipe, as the sidebar's This Project row names it.
    static func recipeRow(libraryId: UUID) -> Row { .recipe(libraryId.uuidString) }
}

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
