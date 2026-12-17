import SwiftUI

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

#Preview {
    // No focused Items selection in a preview: the menu shows its dimmed form.
    Menu("Workflows") { FocusedRunAloneMenu() }
        .padding()
}
