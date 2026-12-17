import SwiftUI

/// A tool's page: shown as a sheet from the library's Tools section.
struct RecipeToolPageView: View {
    let tool: ToolInfo
    /// The pages the tool would run on (the focused Items selection), and how a run starts; nil run = no button.
    var documents: [Document] = []
    var runAlone: ((String) -> Void)?

    var body: some View {
        let toolPage = RecipeToolPage(tool)
        Form {
            Section {
                Text(toolPage.name).font(.title2.bold())
                Text(toolPage.sentence).foregroundStyle(.secondary)
            }
            Section("Takes") { lines(toolPage.takes) }
            Section("Makes") { lines(toolPage.makes) }
            Section("Model") { Text(toolPage.modelKind) }
            Section("Tested") { Text(toolPage.testedLine) }
            if let runAlone {
                let reason = RunAToolAlone.reason(tool: tool, documents: documents)
                Section {
                    Button(RunAToolAlone.title) { runAlone(tool.name) }
                        .disabled(reason != nil)
                        .help(reason ?? "")
                        .accessibilityIdentifier("recipeToolRunAlone")
                    if let reason { Text(reason).font(.caption).foregroundStyle(.secondary) }
                }
            }
            if let instructions = toolPage.instructions {
                Section("Instructions") { Text(instructions).font(.callout).textSelection(.enabled) }
            }
        }
        .formStyle(.grouped)
        .frame(minWidth: 420, minHeight: 420)
        .accessibilityIdentifier("recipeToolPage")
    }

    @ViewBuilder
    private func lines(_ items: [String]) -> some View {
        if items.isEmpty {
            Text("Nothing").foregroundStyle(.secondary)
        } else {
            ForEach(items, id: \.self) { Text($0) }
        }
    }
}

#Preview {
    RecipeToolPageView(
        tool: ToolInfo(
            name: "audio_transcribe", displayName: "Transcribe Audio",
            description: "Turns speech into text. It keeps the timing.", category: "audio",
            icon: "waveform", color: "blue",
            inputPorts: [PortInfo(id: "in", name: "Audio", portType: "input", dataType: "files")],
            outputPorts: [PortInfo(id: "out", name: "Reading", portType: "output", dataType: "json")],
            usesLLM: true, supportsBatch: true, supportsStreaming: false,
            supportsStructuredOutput: false, sortOrder: 1, tested: true, modelKind: "speech"
        )
    )
}
