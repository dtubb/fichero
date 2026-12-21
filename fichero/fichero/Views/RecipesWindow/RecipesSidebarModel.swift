import Foundation

/// The Recipes window's sidebar, apart from any view (`recipes-window.sidebar.five-sections-and-search`): five sections,
/// each row with its name, count and one state, and a search that filters them. Until the one library read exists
/// (`recipes-window.library.one-read`) the sections are drawn from the step library with its folders, the tool registry and
/// the front project's recipe in its Set Up store.
enum RecipesSidebarModel {
    enum Section: String, CaseIterable, Sendable {
        case thisProject, myRecipes, builtIn, steps, tools

        var title: String {
            switch self {
            case .thisProject: "This Project"
            case .myRecipes: "My Recipes"
            case .builtIn: "Built-in"
            case .steps: "Steps"
            case .tools: "Tools"
            }
        }
    }

    enum State: String, Sendable {
        case inUse = "In Use"
        case locked = "Locked"
        case untested = "Untested"
    }

    struct StepEntry: Equatable, Sendable {
        var id: String
        var name: String
        var folder: String
        var isLocked: Bool
        var isUntested: Bool
    }

    struct ToolEntry: Equatable, Sendable {
        var name: String
        var title: String
        var category: String
        var summary: String
    }

    /// What the sidebar is drawn from.
    struct Library: Equatable, Sendable {
        /// The front project's recipe: its id and name, and its steps' names in run order; nil with no project open.
        var projectRecipe: (id: String, title: String, steps: [String])?
        var steps: [StepEntry] = []
        var tools: [ToolEntry] = []

        static func == (a: Library, b: Library) -> Bool {
            a.projectRecipe?.id == b.projectRecipe?.id && a.projectRecipe?.title == b.projectRecipe?.title
                && a.projectRecipe?.steps == b.projectRecipe?.steps && a.steps == b.steps && a.tools == b.tools
        }
    }

    struct SidebarRow: Identifiable, Equatable, Sendable {
        var id: String
        var title: String
        /// Steps in a recipe or folder, tools in a folder; nil for a leaf.
        var count: Int?
        var state: State?
        var row: RecipesWindowModel.Row?
        var children: [SidebarRow] = []
    }

    /// The sentence a section shows when it has no rows.
    static func emptyLine(_ section: Section, hasProject: Bool) -> String? {
        switch section {
        case .thisProject: hasProject ? nil : "Open a project to see its recipe."
        case .myRecipes: "Duplicate a built-in recipe or make a new one."
        case .builtIn, .steps, .tools: nil
        }
    }

    /// The five sections, each with its rows; `query` keeps the rows (and the folders and recipes holding them) whose name,
    /// or for a tool its category or summary, contains it, ignoring case and accents. Sections always appear, so the sidebar's
    /// shape does not change as a person types.
    static func sections(_ library: Library, query: String = "") -> [(section: Section, rows: [SidebarRow])] {
        let q = normalised(query)
        func keep(_ text: String...) -> Bool { q.isEmpty || text.contains { normalised($0).contains(q) } }

        var project: [SidebarRow] = []
        if let recipe = library.projectRecipe {
            let steps = recipe.steps.enumerated().filter { keep($0.element) }.map {
                SidebarRow(id: "\(recipe.id)#\($0.offset)", title: $0.element, count: nil, state: nil, row: .recipe(recipe.id))
            }
            if keep(recipe.title) || !steps.isEmpty {
                project = [SidebarRow(
                    id: recipe.id, title: recipe.title, count: recipe.steps.count, state: .inUse, row: .recipe(recipe.id),
                    children: keep(recipe.title) ? recipe.steps.enumerated().map {
                        SidebarRow(id: "\(recipe.id)#\($0.offset)", title: $0.element, count: nil, state: nil, row: .recipe(recipe.id))
                    } : steps)]
            }
        }

        let folders = Dictionary(grouping: library.steps, by: \.folder)
        let stepRows: [SidebarRow] = folders.keys.sorted().compactMap { folder in
            let all = folders[folder] ?? []
            let shown = all.filter { keep($0.name) || keep(folder) }
            guard !shown.isEmpty else { return nil }
            let leaves = shown.map {
                SidebarRow(id: $0.id, title: $0.name, count: nil, state: state(locked: $0.isLocked, untested: $0.isUntested),
                           row: .step($0.id))
            }
            if folder.isEmpty { return nil }
            return SidebarRow(id: "folder:\(folder)", title: folder, count: all.count, state: nil, row: nil, children: leaves)
        } + (folders[""] ?? []).filter { keep($0.name) }.map {
            SidebarRow(id: $0.id, title: $0.name, count: nil, state: state(locked: $0.isLocked, untested: $0.isUntested),
                       row: .step($0.id))
        }

        let toolFolders = Dictionary(grouping: library.tools, by: \.category)
        let toolRows: [SidebarRow] = toolFolders.keys.sorted().compactMap { category in
            let all = toolFolders[category] ?? []
            let shown = all.filter { keep($0.title, $0.summary) || keep(category) }
            guard !shown.isEmpty else { return nil }
            return SidebarRow(
                id: "tools:\(category)", title: category, count: all.count, state: nil, row: nil,
                children: shown.sorted { $0.title < $1.title }.map {
                    SidebarRow(id: "tool:\($0.name)", title: $0.title, count: nil, state: nil, row: .tool($0.name))
                })
        }

        return [
            (.thisProject, project),
            (.myRecipes, []),
            (.builtIn, []),
            (.steps, stepRows),
            (.tools, toolRows),
        ]
    }

    private static func state(locked: Bool, untested: Bool) -> State? {
        locked ? .locked : untested ? .untested : nil
    }

    private static func normalised(_ text: String) -> String {
        text.folding(options: [.caseInsensitive, .diacriticInsensitive], locale: nil)
            .trimmingCharacters(in: .whitespaces)
    }
}
