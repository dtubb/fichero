import Foundation

/// What the Recipes window's Inspector says about its selection, apart from any view (`recipes-window.inspector.follows-the-selection`,
/// `recipes-window.inspector.step-groups`, `recipes-window.inspector.language-group`). The words are Recipe, Step, Tool, Ingredients,
/// Instructions and Makes (`recipes-window.words.*`); the engine's own names for the same things never reach a label.
enum RecipesInspectorModel {
    /// A step's three tabs, in order.
    enum StepTab: String, CaseIterable, Identifiable, Sendable {
        case step = "Step"
        case teach = "Teach"
        case runs = "Runs"
        var id: String { rawValue }
        var title: String { rawValue }
    }

    /// The Step tab's groups, in order.
    enum StepGroup: String, CaseIterable, Identifiable, Sendable {
        case ingredients = "Ingredients"
        case instructions = "Instructions"
        case modelAndPlace = "Model and Place"
        case makes = "Makes"
        case language = "Language"
        var id: String { rawValue }
        var title: String { rawValue }
    }

    /// A tool's tab labels when a tool is selected.
    static let toolGroups: [StepGroup] = [.ingredients, .instructions, .makes]

    struct Line: Equatable, Sendable {
        var kind: String
        var source: String?
        /// "Lines, from Find Lines"; "Lines" with no source.
        var words: String { source.map { "\(kind), from \($0)" } ?? kind }
    }

    /// The words for a port's data type; the port's own name when it has no better.
    static func kindWords(_ port: PortInfo) -> String {
        let name = port.name.replacingOccurrences(of: "_", with: " ")
        return name.prefix(1).uppercased() + name.dropFirst()
    }

    /// What a step takes in: each tool's input ports that no other tool of the step feeds, and those that another tool feeds, with
    /// where they come from.
    static func ingredients(of workflow: Workflow, tools: [String: ToolInfo]) -> [Line] {
        func title(_ node: WorkflowNode) -> String { node.label ?? tools[node.tool]?.displayName ?? node.tool }
        let nodes = Dictionary(workflow.nodes.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        return workflow.nodes.flatMap { node in
            node.inputPorts.map { port in
                let edge = workflow.edges.first { $0.targetNodeId == node.id && $0.targetPortId == port.id }
                return Line(kind: kindWords(port), source: edge.flatMap { nodes[$0.sourceNodeId] }.map(title))
            }
        }
    }

    /// What a step writes: each tool's outputs, in words, from the registry's `writes` else its output ports.
    static func makes(of workflow: Workflow, tools: [String: ToolInfo]) -> [String] {
        var seen = Set<String>()
        return workflow.nodes.flatMap { node -> [String] in
            guard let tool = tools[node.tool] else { return node.outputPorts.map(kindWords) }
            return tool.writes.isEmpty ? tool.outputPorts.map(kindWords) : tool.writes.map { $0.prefix(1).uppercased() + $0.dropFirst() }
        }
        .filter { seen.insert($0).inserted }
    }

    /// The prompt a tool is told: the node's own, else the tool's built-in; nil for a tool with none.
    static func instructions(of node: WorkflowNode, tool: ToolInfo?) -> (text: String, isBuiltIn: Bool)? {
        if let own = node.config?["prompt"]?.stringValue, !own.isEmpty { return (own, own == tool?.defaultPrompt) }
        return tool?.defaultPrompt.map { ($0, true) }
    }

    /// Who runs a node and where: the model it names, else the project's choice.
    static func modelAndPlace(of node: WorkflowNode) -> String {
        [node.providerName, node.modelName].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
            .nonEmpty ?? "The project's choice"
    }

    /// The Language group's line, naming where the value came from ("Spanish, Latin script, from the project").
    static func languageLine(language: String?, script: String?, origin: String) -> String? {
        let parts = [language, script.map { "\($0) script" }].compactMap { $0 }
        return parts.isEmpty ? nil : parts.joined(separator: ", ") + ", from " + origin
    }

    /// A tool made of other tools says how many ("made of 3 tools"), as secondary text.
    static func madeOf(count: Int) -> String? {
        count > 1 ? "made of \(count) tools" : nil
    }
}

private extension String {
    var nonEmpty: String? { isEmpty ? nil : self }
}
