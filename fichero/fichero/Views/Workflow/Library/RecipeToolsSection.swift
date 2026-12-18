import Foundation

// The Tools section of the recipe library: the engine's groups from GET /api/workflows/tools/grouped, no table in the app.

/// The sidebar's Tools section: the engine's groups, in its order, one row per tool.
enum RecipeToolsSection {
    struct Group: Equatable, Identifiable {
        let id: String
        let title: String
        let toolNames: [String]
    }

    static func groups(from categories: [CategoryTools]) -> [Group] {
        categories.compactMap { category in
            guard !category.tools.isEmpty else { return nil }
            return Group(
                id: category.category,
                title: category.displayName,
                toolNames: category.tools.sorted { $0.sortOrder < $1.sortOrder }.map(\.name)
            )
        }
    }
}
