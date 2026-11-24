import SwiftUI

// MARK: - Preview

#Preview {
    let libraryManager = LibraryManager.shared
    let library = libraryManager.globalLibrary!

    NodePopover(
        node: .constant(WorkflowNode(
            tool: "transcribe",
            label: "Transcribe Text",
            positionX: 0,
            positionY: 0,
            inputPorts: [
                PortInfo(
                    id: "files", name: "Files", portType: "input",
                    dataType: "files", required: true, description: ""
                )
            ],
            outputPorts: [
                PortInfo(
                    id: "text", name: "Text", portType: "output",
                    dataType: "text", required: true, description: ""
                )
            ]
        )),
        allNodes: [],
        workflowId: "preview-workflow-id",
        onDelete: {},
        onDuplicate: {}
    )
    .libraryServiceEnvironment(library)
    .environment(FeatureManager.shared)
}
