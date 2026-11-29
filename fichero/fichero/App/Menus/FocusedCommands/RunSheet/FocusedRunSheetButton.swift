import SwiftUI

/// Page › Run Step…: the sheet on the pages the key window has selected (`segment-actions.run-sheet-from-the-outline`, #7112).
struct FocusedRunSheetButton: View {
    @FocusedValue(\.projectMenu) private var target

    var body: some View {
        let entry = RunSheetEntry.selectedPages(target?.findDocumentsScope ?? [])
        Button("Run Step…") {
            if let target { RunSheetPresenter.shared.present(entry, libraryId: target.projectId) }
        }
        .keyboardShortcut("r", modifiers: [.command, .option])
        .disabled(target == nil || entry.scope == nil)
    }
}
