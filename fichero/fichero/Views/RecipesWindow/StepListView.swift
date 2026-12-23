#if os(macOS)
import SwiftUI

/// A step's tools in run order, one row each with the tool's name, its ingredients and what it makes
/// (`recipes-window.step.tools-in-a-list`). Choosing a row shows the tool in the Inspector.
struct StepListView: View {
    let workflow: Workflow
    let registry: [String: ToolInfo]
    let onSelectTool: (String) -> Void

    var body: some View {
        let rows = StepViewModel.tools(of: workflow, registry: registry)
        List(Array(rows.enumerated()), id: \.element.id) { index, row in
            Button { onSelectTool(row.tool) } label: {
                HStack {
                    Text("\(index + 1) \(row.title)")
                    Spacer()
                    Text(row.ingredients).foregroundStyle(.secondary)
                    Text(row.makes).foregroundStyle(.secondary)
                }
            }
            .buttonStyle(.plain)
            .accessibilityIdentifier("recipes-window.step.list.tool.\(row.id)")
        }
        .accessibilityIdentifier("recipes-window.step.list")
    }
}

#Preview("A step's tools as a list") {
    StepListView(workflow: Workflow(name: "Read", description: ""), registry: [:], onSelectTool: { _ in })
        .frame(width: 600, height: 240)
}
#endif
