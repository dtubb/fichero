import Foundation

/// What Project > Workflows > Run Alone acts on: the tools, the selected pages, and how a run starts.
struct RunToolAloneVerbs: Equatable {
    let tools: [ToolInfo]
    let documents: [Document]
    let run: @MainActor (_ toolName: String) -> Void

    static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.tools.map(\.name) == rhs.tools.map(\.name) && lhs.documents.map(\.id) == rhs.documents.map(\.id)
    }
}
