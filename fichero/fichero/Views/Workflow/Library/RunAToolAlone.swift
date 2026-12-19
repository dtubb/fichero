import Foundation

/// recipe-tools.surface.run-alone-from-the-bar-and-the-menu: when "Run Alone" is offered, and why not.
enum RunAToolAlone {
    static let title = String(localized: "Run Alone", comment: "Runs one recipe tool alone on the selected pages")
    static let nothingSelected = String(localized: "Select a page", comment: "Why Run Alone is dimmed: no page is selected")
    static let needsReading = String(localized: "Needs a reading", comment: "Why Run Alone is dimmed: no selected page has been read")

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
