#if os(macOS)
import SwiftUI

/// The editor: a step shows the canvas editor that exists, and a built-in step is read-only there.
struct RecipesEditorView: View {
    let library: LibraryManager.LibraryReference
    let selection: RecipesWindowRow?
    @State private var workflow = Workflow(name: "", description: "")

    var body: some View {
        switch selection {
        case .step(let id):
            let item = library.workflowStore.workflows.first { $0.id == id }
            WorkflowEditor(
                workflow: item, editingWorkflow: $workflow, displayMode: .icon, selectedDocumentIds: [])
                .accessibilityIdentifier("recipes-window.step.canvas")
                .task(id: id) {
                    if let full = try? await library.workflowStore.getWorkflow(id) { workflow = Workflow(from: full) }
                }
        case .recipe:
            RecipeStepListView(store: library.recipeSetupStore, title: library.displayName)
        default:
            ContentUnavailableView("Choose a recipe, step or tool.", systemImage: "list.bullet.rectangle")
        }
    }
}

#Preview("The Recipes editor with nothing chosen") {
    RecipesEditorView(library: LibraryPreviewFixtures.library, selection: nil)
        .frame(width: 600, height: 400)
}
#endif
