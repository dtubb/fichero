import SwiftUI

/// "Run a Step Again on the Selection" (#6744): the saved recipe's step run again as one run on the pages under
/// the selected folders and items (`RecipeFolderScope.redoPages`). Shown when the selection is not the one folder
/// "Run a Step Again on This Folder" already covers.
struct RunStepAgainOnSelectionMenu: View {
    let pages: [String]
    let library: LibraryManager.LibraryReference?
    @Environment(\.openWindow) private var openWindow

    /// One name on every surface: Run Step ▸ the recipe's steps, on exactly what is selected (#7087).
    nonisolated static let title = "Run Step"

    /// "Run Read on 3 pages": the step by its own name and the count of pages it will run on (#6069).
    nonisolated static func itemTitle(step: String, count: Int) -> String {
        "Run \(step) on \(count) \(count == 1 ? "page" : "pages")"
    }

    var body: some View {
        if let library, !pages.isEmpty, !library.recipeSetupStore.redoSteps.isEmpty {
            Menu(Self.title) {
                ForEach(library.recipeSetupStore.redoSteps, id: \.steps) { step in
                    Button(Self.itemTitle(step: step.name, count: pages.count)) { Task { await run(step.steps, library: library) } }
                }
                Divider()
                Button("Run Step…") { RunSheetPresenter.shared.present(.selectedPages(pages), libraryId: library.id) }
            }
        }
    }

    private func run(_ redo: [String], library: LibraryManager.LibraryReference) async {
        let store = library.recipeSetupStore
        guard await store.start(redo: redo, documents: pages) else {
            RunRefusalAlert.show(RunRefusalAlert.words(startError: store.errorMessage, planRefusals: []))
            return
        }
        #if os(macOS)
        if let selection = FirstRunWindow.startedRunSelection(jobId: store.startedRunJobId, projectId: library.id) {
            ActivityWindowSelectionState.shared.select(selection)
            openWindow(id: ActivityWindowSelectionState.monitorWindowID)
        }
        #endif
    }
}
