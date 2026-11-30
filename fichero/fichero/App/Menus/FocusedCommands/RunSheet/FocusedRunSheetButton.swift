import SwiftUI

/// Page › Run Step…: the sheet on the pages the key window has selected (`segment-actions.run-sheet-from-the-outline`, #7112).
struct FocusedRunSheetButton: View {
    @FocusedValue(\.projectMenu) private var target

    var body: some View {
        let scope = RunSheetScope.selectedPages(target?.findDocumentsScope ?? [])
        Button("Run Step…") {
            if let target { RunSheetPresenter.shared.present(scope, libraryId: target.projectId) }
        }
        .keyboardShortcut("r", modifiers: [.command, .option])
        .disabled(target == nil || scope == nil)
    }
}
