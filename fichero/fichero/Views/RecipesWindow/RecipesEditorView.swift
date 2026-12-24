#if os(macOS)
import SwiftUI

/// The editor: a step shows the canvas editor that exists, and a built-in step is read-only there.
struct RecipesEditorView: View {
    let library: LibraryManager.LibraryReference
    let selection: RecipesWindowRow?
    /// Chooses a tool's row, so the Inspector shows it.
    var onSelect: (RecipesWindowRow) -> Void = { _ in }
    @State private var workflow = Workflow(name: "", description: "")
    /// The view chosen for each step this session (`recipes-window.step.list-canvas-teach`).
    @State private var chosen: [String: StepViewModel.Kind] = [:]

    var body: some View {
        switch selection {
        case .step(let id):
            let item = library.workflowStore.workflows.first { $0.id == id }
            let kind = StepViewModel.opening(toolCount: workflow.nodes.count, chosen: chosen[id])
            Group {
                switch kind {
                case .list:
                    StepListView(workflow: workflow, registry: library.workflowStore.toolRegistry) { onSelect(.tool($0)) }
                case .canvas:
                    WorkflowEditor(
                        workflow: item, editingWorkflow: $workflow, displayMode: .icon, selectedDocumentIds: [])
                        .accessibilityIdentifier("recipes-window.step.canvas")
                case .teach:
                    RecipesTeachView(library: library, stepName: item?.displayName ?? "")
                        .accessibilityIdentifier("recipes-window.step.teach")
                }
            }
            .toolbar {
                ToolbarItem {
                    Picker("View", selection: Binding(get: { kind }, set: { chosen[id] = $0 })) {
                        ForEach(StepViewModel.Kind.allCases) { Text($0.title).tag($0) }
                    }
                    .pickerStyle(.segmented)
                    .accessibilityIdentifier("recipes-window.step.view")
                }
            }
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
