extension NodePopover {
    /// The node the Xcode preview renders.
    static var previewNode: WorkflowNode {
        WorkflowNode(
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
        )
    }
}
