@testable import Fichero
import Foundation
import Testing

/// `recipes-window.inspector.follows-the-selection`, `recipes-window.inspector.step-groups`,
/// `recipes-window.inspector.language-group` (Step 1.4).
@MainActor
struct RecipesInspectorTests {
    @Test func aStepHasThreeTabsAndRunsAreActivitysRows() throws {
        #expect(RecipesInspectorModel.StepTab.allCases.map(\.title) == ["Step", "Teach", "Runs"])
        var root = URL(fileURLWithPath: #filePath)
        for _ in 0..<6 { root.deleteLastPathComponent() }
        let viewURL = root.appendingPathComponent("fichero/Views/RecipesWindow/RecipesInspectorView.swift")
        let view = try String(contentsOf: viewURL, encoding: .utf8)
        #expect(view.contains("Show in Activity"))
        #expect(try String(contentsOf: root.appendingPathComponent("fichero/Views/RecipesWindow/RecipesWindow.swift"), encoding: .utf8)
            .contains("RecipesInspectorView("))
    }

    @Test func theStepTabGroupsAreIngredientsInstructionsModelAndPlaceMakes() {
        #expect(RecipesInspectorModel.StepGroup.allCases.map(\.title)
            == ["Ingredients", "Instructions", "Model and Place", "Makes", "Language"])
        #expect(RecipesInspectorModel.toolGroups.map(\.title) == ["Ingredients", "Instructions", "Makes"])
    }

    @Test func anIngredientSaysWhereItComesFrom() {
        let lines = PortInfo(id: "lines", name: "lines", portType: "output", dataType: "list")
        let find = WorkflowNode(id: "a", tool: "find_lines", outputPorts: [lines])
        let linesPort = PortInfo(id: "lines", name: "lines", portType: "input", dataType: "list")
        let read = WorkflowNode(id: "b", tool: "read", inputPorts: [linesPort])
        let edge = WorkflowEdge(sourceNodeId: "a", targetNodeId: "b", sourcePortId: "lines", targetPortId: "lines")
        let flow = Workflow(name: "Read", nodes: [find, read], edges: [edge])
        let out = RecipesInspectorModel.ingredients(of: flow, tools: [:])
        #expect(out.map(\.words) == ["Lines, from find_lines"])
    }

    @Test func theLanguageGroupSaysWhereItsValueCameFrom() {
        #expect(RecipesInspectorModel.languageLine(language: "Spanish", script: "Latin", origin: "the project")
            == "Spanish, Latin script, from the project")
        #expect(RecipesInspectorModel.languageLine(language: nil, script: nil, origin: "the project") == nil)
    }

    @Test func aToolMadeOfToolsSaysItsCount() {
        #expect(RecipesInspectorModel.madeOf(count: 3) == "made of 3 tools")
        #expect(RecipesInspectorModel.madeOf(count: 1) == nil)
    }

    @Test func aStepWithNoModelNamedSaysTheProjectChooses() {
        #expect(RecipesInspectorModel.modelAndPlace(of: WorkflowNode(tool: "x")) == "The project's choice")
        let node = WorkflowNode(tool: "x", providerName: "Apple", modelName: "Vision")
        #expect(RecipesInspectorModel.modelAndPlace(of: node) == "Apple · Vision")
    }
}
