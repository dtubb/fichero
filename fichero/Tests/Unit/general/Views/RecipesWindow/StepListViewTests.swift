@testable import Fichero
import Foundation
import Testing

/// `recipes-window.step.tools-in-a-list` (Step 2.2).
@MainActor
struct StepListViewTests {
    @Test func theListIsTheCanvasToolsInRunOrder() {
        let lines = PortInfo(id: "lines", name: "lines", portType: "output", dataType: "list")
        let linesIn = PortInfo(id: "lines", name: "lines", portType: "input", dataType: "list")
        let reading = PortInfo(id: "reading", name: "reading", portType: "output", dataType: "text")
        // The reader sits left of the finder on the canvas, but takes the finder's lines, so it runs second.
        let read = WorkflowNode(id: "b", tool: "read", positionX: 0, inputPorts: [linesIn], outputPorts: [reading])
        let find = WorkflowNode(id: "a", tool: "find_lines", positionX: 200, outputPorts: [lines])
        let edge = WorkflowEdge(sourceNodeId: "a", targetNodeId: "b", sourcePortId: "lines", targetPortId: "lines")
        let flow = Workflow(name: "Read", nodes: [read, find], edges: [edge])
        let rows = StepViewModel.tools(of: flow, registry: [:])
        #expect(rows.map(\.tool) == ["find_lines", "read"])
        #expect(rows.map(\.ingredients) == ["None", "Lines"])
        #expect(rows.map(\.makes) == ["Lines", "Reading"])
    }

    @Test func toolsNothingOrdersKeepTheirPlaceOnTheCanvas() {
        let right = WorkflowNode(id: "r", tool: "right", positionX: 300)
        let left = WorkflowNode(id: "l", tool: "left", label: "Left one", positionX: 10)
        let rows = StepViewModel.tools(of: Workflow(name: "x", nodes: [right, left]), registry: [:])
        #expect(rows.map(\.title) == ["Left one", "right"])
    }
}
