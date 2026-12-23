import Foundation

/// A row of the Recipes window a link can select.
public enum RecipesWindowRow: Hashable, Sendable {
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
