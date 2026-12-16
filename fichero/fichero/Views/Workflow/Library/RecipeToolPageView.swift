import SwiftUI

/// A tool's page: shown as a sheet from the library's Tools section.
struct RecipeToolPageView: View {
    let tool: ToolInfo

    var body: some View {
        let page = RecipeToolPage(tool)
        Form {
            Section {
                Text(page.name).font(.title2.bold())
                Text(page.sentence).foregroundStyle(.secondary)
            }
            Section("Takes") { lines(page.takes) }
            Section("Makes") { lines(page.makes) }
            Section("Model") { Text(page.modelKind) }
            Section("Tested") { Text(page.testedLine) }
            if let instructions = page.instructions {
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
