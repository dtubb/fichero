#if os(macOS)
import SwiftUI

/// The Recipes window (`recipes-window.window.opens-on-the-row`, `recipes-window.sidebar.five-sections-and-search`,
/// `recipes-window.step.detail-is-the-canvas`): the sidebar's five sections with search, and for a step the canvas editor
/// that exists, mounted here and hidden in the main window.
struct RecipesWindow: View {
    @Environment(LibraryManager.self) private var libraryManager
    @Environment(WorkflowExecutionObserver.self) private var executionObserver
    @State private var query = ""
    @State private var selection: RecipesWindowModel.Row?
    @State private var windowState = WindowState(libraryId: LibraryManager.globalLibraryId)

    private var request: RecipesWindowRequest { .shared }

    private var library: LibraryManager.LibraryReference? {
        libraryManager.currentLibraryId.flatMap { libraryManager.getLibrary(id: $0) } ?? libraryManager.globalLibrary
    }

    var body: some View {
        NavigationSplitView {
            RecipesSidebarView(library: library, query: $query, selection: $selection)
                .navigationSplitViewColumnWidth(min: 220, ideal: 260, max: 360)
        } detail: {
            if let library {
                RecipesEditorView(library: library, selection: selection)
                    .modifier(LibraryTreeEnvironment(library: library, windowState: windowState, executionObserver: executionObserver))
                    .environment(FeatureManager.shared)
                    .inspector(isPresented: .constant(true)) {
                        RecipesInspectorView(library: library, selection: selection)
                            .inspectorColumnWidth(min: 260, ideal: 300, max: 420)
                    }
            } else {
                ContentUnavailableView("Open a project to see its recipe.", systemImage: "list.bullet.rectangle")
            }
        }
        .navigationTitle(RecipesWindowModel.windowTitle)
        .frame(minWidth: 900, minHeight: 480)
        .accessibilityIdentifier("recipes-window")
        .onAppear { if let row = request.take() { selection = row } }
        .onChange(of: request.count) { _, _ in if let row = request.take() { selection = row } }
        .onChange(of: library?.id) { _, id in if let id { windowState.libraryId = id } }
    }
}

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

/// The editor: a step shows the canvas editor that exists, and a built-in step is read-only there.
struct RecipesEditorView: View {
    let library: LibraryManager.LibraryReference
    let selection: RecipesWindowModel.Row?
    @State private var workflow = Workflow(name: "", description: "")

    var body: some View {
        switch selection {
        case .step(let id):
            let item = library.workflowStore.workflows.first { $0.id == id }
            WorkflowEditor(
                selectedWorkflow: item, editingWorkflow: $workflow, displayMode: .icon, selectedDocumentIds: [])
                .accessibilityIdentifier("recipes-window.step.canvas")
                .task(id: id) {
                    if let full = try? await library.workflowStore.getWorkflow(id) { workflow = Workflow(from: full) }
                }
        default:
            ContentUnavailableView("Choose a recipe, step or tool.", systemImage: "list.bullet.rectangle")
        }
    }
}
#endif
