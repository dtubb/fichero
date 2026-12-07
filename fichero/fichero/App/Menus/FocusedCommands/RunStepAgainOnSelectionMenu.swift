import SwiftUI

/// "Run a Step Again on the Selection" (#6744): the saved recipe's step run again as one run on the pages under
/// the selected folders and items (`RecipeFolderScope.redoPages`). Offered on every selection and surface (#7223).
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
        // Always offered (#7223); off only when there is nothing to run on or no step to run.
        if let library {
            Menu(Self.title) {
                ForEach(library.recipeSetupStore.redoSteps, id: \.steps) { step in
                    Button(Self.itemTitle(step: step.name, count: pages.count)) { Task { await run(step.steps, library: library) } }
                }
                Divider()
                Button("Run Step…") { RunSheetPresenter.shared.present(RunSheetScope.selectedPages(pages), libraryId: library.id) }
            }
            .disabled(pages.isEmpty)
        }
    }

    private func run(_ redo: [String], library: LibraryManager.LibraryReference) async {
        let store = library.recipeSetupStore
        _ = await store.startAndShow(libraryId: library.id, openWindow: openWindow) { await store.start(redo: redo, documents: pages) }
    }
}
