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

    /// The steps' names as the menu shows them (#7327): a name used twice carries its own steps, and two that are still
    /// alike carry their place among them, so no two items read the same.
    nonisolated static func distinctNames(_ steps: [(name: String, steps: [String])]) -> [String] {
        let named = steps.map { step in
            steps.filter { $0.name == step.name }.count > 1 ? "\(step.name) (\(step.steps.joined(separator: ", ")))" : step.name
        }
        var seen: [String: Int] = [:]
        return named.map { label in
            let total = named.filter { $0 == label }.count
            guard total > 1 else { return label }
            seen[label, default: 0] += 1
            return String(label.dropLast()) + ", \(seen[label]!) of \(total))"
        }
    }

    var body: some View {
        // Always offered (#7223); off only when there is nothing to run on or no step to run.
        if let library {
            Menu(Self.title) {
                let steps = library.recipeSetupStore.redoSteps
                let names = Self.distinctNames(steps.map { (name: $0.name, steps: $0.steps) })
                ForEach(Array(steps.enumerated()), id: \.offset) { index, step in
                    Button(Self.itemTitle(step: names[index], count: pages.count)) { Task { await run(step.steps, library: library) } }
                }
                Divider()
                Button("Run Step…") { RunSheetPresenter.shared.present(RunSheetScope.selectedPages(pages), libraryId: library.id) }
            }
            .disabled(pages.isEmpty)
            // The steps were read once at open; read them again as the menu appears, so a project started since shows them.
            .task { await library.recipeSetupStore.loadRedoSteps() }
        }
    }

    private func run(_ redo: [String], library: LibraryManager.LibraryReference) async {
        let store = library.recipeSetupStore
        _ = await store.startAndShow(libraryId: library.id, openWindow: openWindow) { await store.start(redo: redo, documents: pages) }
    }
}
