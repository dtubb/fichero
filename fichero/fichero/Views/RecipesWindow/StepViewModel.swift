import Foundation

/// A step's three views and its tools as a list, apart from any view (`recipes-window.step.list-canvas-teach`,
/// `recipes-window.step.tools-in-a-list`).
enum StepViewModel {
    /// The three views one toolbar control chooses between.
    enum Kind: String, CaseIterable, Identifiable, Sendable {
        case list = "List"
        case canvas = "Canvas"
        case teach = "Teach"
        var id: String { rawValue }
        var title: String { rawValue }
    }

    /// The view a step opens on: the one chosen for it this session, else the List for a step with one tool, else the Canvas.
    static func opening(toolCount: Int, chosen: Kind?) -> Kind {
        chosen ?? (toolCount <= 1 ? .list : .canvas)
    }

    struct ToolRow: Identifiable, Equatable, Sendable {
        var id: String
        var tool: String
        var title: String
        var ingredients: String
        var makes: String
    }

    /// The step's tools in run order: a tool comes after every tool that feeds it (the canvas's own wiring), and tools
    /// nothing orders between them keep their left-to-right place on the canvas. It reads the same definition the canvas draws.
    static func tools(of workflow: Workflow, registry: [String: ToolInfo]) -> [ToolRow] {
        var remaining = workflow.nodes.sorted { ($0.positionX, $0.id) < ($1.positionX, $1.id) }
        let ids = Set(remaining.map(\.id))
        var done = Set<String>()
        var ordered: [WorkflowNode] = []
        while !remaining.isEmpty {
            let index = remaining.firstIndex { node in
                workflow.edges.allSatisfy { $0.targetNodeId != node.id || !ids.contains($0.sourceNodeId)
                    || $0.sourceNodeId == node.id || done.contains($0.sourceNodeId) }
            } ?? 0  // a cycle: the canvas refuses it elsewhere; keep the canvas order rather than loop
            let node = remaining.remove(at: index)
            done.insert(node.id)
            ordered.append(node)
        }
        return ordered.map { node in
            let tool = registry[node.tool]
            let ins = node.inputPorts.map(RecipesInspectorModel.kindWords)
            let outs = node.outputPorts.map(RecipesInspectorModel.kindWords)
            return ToolRow(id: node.id, tool: node.tool, title: node.label ?? tool?.displayName ?? node.tool,
                           ingredients: ins.isEmpty ? "None" : ins.joined(separator: ", "),
                           makes: outs.isEmpty ? "Nothing" : outs.joined(separator: ", "))
        }
    }
}
