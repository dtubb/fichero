import SwiftUI

/// recipe-tools.surface.run-alone-from-the-bar-and-the-menu: when "Run Alone" is offered, and why not.
enum RunAToolAlone {
    static let title = "Run Alone"
    static let nothingSelected = "Select a page"
    static let needsReading = "Needs a reading"

    /// Why the tool cannot run alone on this selection, or nil when it can. A tool whose required input is
    /// text has nothing to read until a selected page has a reading.
    static func reason(tool: ToolInfo, selectedCount: Int, readCount: Int) -> String? {
        if selectedCount == 0 { return nothingSelected }
        let needsText = tool.inputPorts.contains { $0.required && $0.dataType == "text" }
        if needsText && readCount == 0 { return needsReading }
        return nil
    }
}

extension RunAToolAlone {
    /// How many of these pages have a reading (text the tool can take).
    static func readCount(_ documents: [Document]) -> Int {
        documents.filter { !($0.pageContent ?? "").isEmpty }.count
    }

    static func reason(tool: ToolInfo, documents: [Document]) -> String? {
        reason(tool: tool, selectedCount: documents.count, readCount: readCount(documents))
    }
}

/// What Project > Workflows > Run Alone acts on: the tools, the selected pages, and how a run starts.
struct RunToolAloneVerbs: Equatable {
    let tools: [ToolInfo]
    let documents: [Document]
    let run: @MainActor (_ toolName: String) -> Void

    static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.tools.map(\.name) == rhs.tools.map(\.name) && lhs.documents.map(\.id) == rhs.documents.map(\.id)
    }
}

/// Project > Workflows > Run Alone ▸: each tool, dimmed with the reason it cannot run on the selection.
struct FocusedRunAloneMenu: View {
    @FocusedValue(\.itemVerbs) private var items

    var body: some View {
        if let alone = items?.runAlone, !alone.tools.isEmpty {
            Menu(RunAToolAlone.title) {
                ForEach(alone.tools) { tool in
                    let reason = RunAToolAlone.reason(tool: tool, documents: alone.documents)
                    Button(tool.displayName) { alone.run(tool.name) }
                        .disabled(reason != nil)
                        .help(reason ?? "")
                }
            }
        } else {
            Menu(RunAToolAlone.title) {}
                .disabled(true)
            Text(RunAToolAlone.nothingSelected)
        }
    }
}
