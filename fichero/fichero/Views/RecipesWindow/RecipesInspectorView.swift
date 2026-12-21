#if os(macOS)
import SwiftUI

/// The Recipes window's Inspector (`recipes-window.inspector.follows-the-selection`): a recipe says what it is, a step has the tabs
/// Step, Teach and Runs, a tool shows Ingredients, Instructions and Makes. Runs are Activity's; the window keeps no job list.
struct RecipesInspectorView: View {
    let library: LibraryManager.LibraryReference
    let selection: RecipesWindowModel.Row?
    @State private var tab = RecipesInspectorModel.StepTab.step
    @State private var workflow: Workflow?
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Group {
            switch selection {
            case .step(let id):
                stepInspector(id)
            case .tool(let name):
                if let tool = library.workflowStore.toolRegistry[name] { toolInspector(tool) }
            case .recipe:
                recipeInspector
            default:
                ContentUnavailableView("Nothing selected", systemImage: "sidebar.right")
            }
        }
        .accessibilityIdentifier("recipes-window.inspector")
    }

    private var recipeInspector: some View {
        Form {
            Section("Recipe") {
                Text(library.displayName).font(.title3.bold())
                Text("\(library.recipeSetupStore.recipe?.steps.count ?? 0) steps")
                    .foregroundStyle(.secondary)
            }
        }
        .formStyle(.grouped)
    }

    private func stepInspector(_ id: String) -> some View {
        VStack(spacing: 0) {
            Picker("", selection: $tab) {
                ForEach(RecipesInspectorModel.StepTab.allCases) { Text($0.title).tag($0) }
            }
            .pickerStyle(.segmented).labelsHidden().padding(8)
            switch tab {
            case .step: stepTab
            case .teach:
                // TODO(#7705, recipes-window.inspector.follows-the-selection): Teach Step waits for the teach route that names a step.
                ContentUnavailableView("Teach this step with pages you have corrected.", systemImage: "graduationcap")
            case .runs:
                Form {
                    Button("Show in Activity") { openWindow(id: ActivityWindowSelectionState.monitorWindowID) }
                }
                .formStyle(.grouped)
            }
        }
        .task(id: id) {
            workflow = (try? await library.workflowStore.getWorkflow(id)).map { Workflow(from: $0) }
        }
    }

    private var stepTab: some View {
        let tools = library.workflowStore.toolRegistry
        return Form {
            if let workflow {
                ForEach(RecipesInspectorModel.StepGroup.allCases.filter { $0 != .language }) { group in
                    Section(group.title) { groupRows(group, workflow: workflow, tools: tools) }
                }
            } else {
                ProgressView()
            }
        }
        .formStyle(.grouped)
    }

    @ViewBuilder
    private func groupRows(_ group: RecipesInspectorModel.StepGroup, workflow: Workflow, tools: [String: ToolInfo]) -> some View {
        switch group {
        case .ingredients:
            ForEach(Array(RecipesInspectorModel.ingredients(of: workflow, tools: tools).enumerated()), id: \.offset) { Text($1.words) }
        case .instructions:
            ForEach(workflow.nodes) { node in
                if let found = RecipesInspectorModel.instructions(of: node, tool: tools[node.tool]) {
                    VStack(alignment: .leading) {
                        if workflow.nodes.count > 1 { Text(tools[node.tool]?.displayName ?? node.tool).font(.caption).foregroundStyle(.secondary) }
                        Text(found.text).textSelection(.enabled)
                    }
                }
            }
        case .modelAndPlace:
            ForEach(workflow.nodes.filter(\.usesLLM)) { Text(RecipesInspectorModel.modelAndPlace(of: $0)) }
        case .makes:
            ForEach(RecipesInspectorModel.makes(of: workflow, tools: tools), id: \.self) { Text($0) }
        case .language:
            EmptyView()
        }
    }

    private func toolInspector(_ tool: ToolInfo) -> some View {
        Form {
            Text(tool.displayName).font(.title3.bold())
            Section(RecipesInspectorModel.StepGroup.ingredients.title) {
                ForEach(tool.inputPorts) { Text(RecipesInspectorModel.kindWords($0)) }
            }
            if let prompt = tool.defaultPrompt {
                Section(RecipesInspectorModel.StepGroup.instructions.title) { Text(prompt).textSelection(.enabled) }
            }
            Section(RecipesInspectorModel.StepGroup.makes.title) {
                ForEach(tool.outputPorts) { Text(RecipesInspectorModel.kindWords($0)) }
            }
        }
        .formStyle(.grouped)
    }
}

#Preview("The Recipes Inspector on a step") {
    RecipesInspectorView(library: LibraryPreviewFixtures.library, selection: .step("preview"))
        .frame(width: 300, height: 480)
}
#endif
