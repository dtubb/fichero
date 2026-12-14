import SwiftUI

// MARK: - Page › Names Checked on This Page (`kg.teach.page-is-checked-for-names`, #5545)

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

    /// Published by the primary Reader pane for the page it shows.
    struct Publisher: ViewModifier {
        let document: Document?
        @Environment(DocumentService.self) private var documentService: DocumentService?
        @Environment(ActionStore.self) private var actionStore: ActionStore?
        @Environment(WindowSteps.self) private var windowSteps: WindowSteps?

        func body(content: Content) -> some View {
            content.focusedSceneValue(\.pageNamesChecked, target)
        }

        private var target: PageNamesChecked.Target? {
            guard let document, document.docType != .folder,
                  let service = documentService else { return nil }
            let undo = actionStore?.actionsService, steps = windowSteps
            return PageNamesChecked.Target(documentId: document.id, isMarked: PageNamesChecked.isMarked(document)) {
                Task { await PageNamesChecked.toggle(document, using: service, undo: undo, steps: steps) }
            }
        }
    }
}
