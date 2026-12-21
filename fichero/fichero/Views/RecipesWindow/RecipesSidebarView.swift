#if os(macOS)
import SwiftUI

/// The sidebar: search, then the five sections.
struct RecipesSidebarView: View {
    let library: LibraryManager.LibraryReference?
    @Binding var query: String
    @Binding var selection: RecipesWindowModel.Row?

    private var content: RecipesSidebarModel.Library {
        guard let library else { return .init() }
        let store = library.recipeSetupStore
        let steps = (store.recipe?.steps ?? []).map { store.title(of: $0) }
        return .init(
            projectRecipe: steps.isEmpty ? nil : (id: library.id.uuidString, title: library.displayName, steps: steps),
            steps: library.workflowStore.workflows.map {
                .init(id: $0.id, name: $0.displayName, folder: $0.folderPath, isLocked: $0.isSystem, isUntested: $0.isUntested)
            },
            tools: library.workflowStore.toolRegistry.values.map {
                .init(name: $0.name, title: $0.displayName, category: $0.category, summary: $0.description)
            })
    }

    var body: some View {
        let sections = RecipesSidebarModel.sections(content, query: query)
        List(selection: $selection) {
            ForEach(sections, id: \.section) { entry in
                Section(entry.section.title) {
                    if entry.rows.isEmpty, let line = RecipesSidebarModel.emptyLine(entry.section, hasProject: library != nil) {
                        Text(line).foregroundStyle(.secondary)
                    }
                    OutlineGroup(entry.rows, children: \.optionalChildren) { row in
                        RecipesSidebarRowView(row: row)
                    }
                }
            }
        }
        .searchable(text: $query, placement: .sidebar, prompt: "Search")
        .accessibilityIdentifier("recipes-window.sidebar.search")
        .task(id: library?.id) {
            await library?.workflowStore.loadWorkflowsIfNeeded()
            _ = try? await library?.workflowStore.loadToolRegistry()
        }
    }
}

private extension RecipesSidebarModel.SidebarRow {
    var optionalChildren: [RecipesSidebarModel.SidebarRow]? { children.isEmpty ? nil : children }
}

private struct RecipesSidebarRowView: View {
    let row: RecipesSidebarModel.SidebarRow

    var body: some View {
        HStack {
            Text(row.title)
            Spacer()
            if let state = row.state { Text(state.rawValue).font(.caption).foregroundStyle(.secondary) }
            if let count = row.count { Text("\(count)").font(.caption).foregroundStyle(.secondary) }
        }
        .tag(row.row)
        .accessibilityIdentifier("recipes-window.sidebar.row.\(row.id)")
    }
}

#Preview("The Recipes sidebar") {
    RecipesSidebarView(library: LibraryPreviewFixtures.library, query: .constant(""), selection: .constant(nil))
        .frame(width: 260, height: 500)
}
#endif
