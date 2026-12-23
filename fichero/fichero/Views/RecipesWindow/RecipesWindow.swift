#if os(macOS)
import SwiftUI

/// The Recipes window (`recipes-window.window.opens-on-the-row`, `recipes-window.sidebar.five-sections-and-search`,
/// `recipes-window.step.detail-is-the-canvas`): the sidebar's five sections with search, and for a step the canvas editor
/// that exists, mounted here and hidden in the main window.
struct RecipesWindow: View {
    @Environment(LibraryManager.self) private var libraryManager
    @Environment(WorkflowExecutionObserver.self) private var executionObserver
    @State private var query = ""
    @State private var selection: RecipesWindowRow?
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
                RecipesEditorView(library: library, selection: selection) { selection = $0 }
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

#Preview("The Recipes window") {
    RecipesWindow()
        .environment(LibraryManager.shared)
        .environment(WorkflowExecutionObserver())
        .frame(width: 1100, height: 600)
}
#endif
