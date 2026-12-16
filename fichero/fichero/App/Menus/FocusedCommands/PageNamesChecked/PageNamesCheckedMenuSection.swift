import SwiftUI

// MARK: - Page › Names Checked on This Page (`kg.teach.page-is-marked-by-a-person`, #5545)

extension FocusedValues {
    /// The open page's names mark and the call that sets or clears it, published by the focused Reader.
    @Entry var pageNamesChecked: PageNamesChecked.Target?
}

/// A checkmark item that is enabled when a page is open and shows the mark; choosing it sets or clears the mark.
struct PageNamesCheckedMenuSection: View {
    @FocusedValue(\.pageNamesChecked) private var target

    var body: some View {
        Toggle(PageNamesChecked.menuTitle, isOn: Binding(
            get: { target?.isMarked ?? false }, set: { _ in target?.toggle() }
        ))
        .disabled(target == nil)
    }

    /// Published by the primary Reader pane for the page it shows; it also reads the page's state from the engine
    /// whenever the page, or the page's text, changes.
    struct Publisher: ViewModifier {
        let document: Document?
        let model: PageNamesCheckedModel
        @Environment(DocumentService.self) private var documentService: DocumentService?
        @Environment(ActionStore.self) private var actionStore: ActionStore?
        @Environment(WindowSteps.self) private var windowSteps: WindowSteps?

        func body(content: Content) -> some View {
            content
                .focusedSceneValue(\.pageNamesChecked, target)
                .task(id: reloadKey) { await reload() }
        }

        private var reloadKey: String { "\(document?.id ?? "")|\(document?.updatedAt.timeIntervalSince1970 ?? 0)" }

        private func reload() async { await model.load(document?.id, using: documentService) }

        private var target: PageNamesChecked.Target? {
            guard let document, document.docType != .folder, let actions = actionStore?.actionsService else { return nil }
            let isMarked = model.documentId == document.id && model.state?.checked == true
            let steps = windowSteps
            return PageNamesChecked.Target(documentId: document.id, isMarked: isMarked) {
                Task {
                    await PageNamesChecked.toggle(
                        documentId: document.id, isMarked: isMarked, actions: actions, steps: steps,
                        afterChange: { await reload() })
                }
            }
        }
    }
}
