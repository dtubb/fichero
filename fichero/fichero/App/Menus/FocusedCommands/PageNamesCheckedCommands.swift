import SwiftUI

// MARK: - Page › Names Checked on This Page (`kg.teach.page-is-checked-for-names`, #5545)

extension FocusedValues {
    /// The open page's names mark and the call that sets or clears it, published by the focused Reader.
    @Entry var pageNamesChecked: PageNamesCheckedTarget?
}

/// What Page › Names Checked on This Page acts on: the page, whether it carries the mark, and the toggle.
struct PageNamesCheckedTarget: Equatable {
    let documentId: String
    let isMarked: Bool
    let toggle: () -> Void

    static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.documentId == rhs.documentId && lhs.isMarked == rhs.isMarked
    }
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
}

/// Published by the primary Reader pane for the page it shows.
struct PageNamesCheckedPublisher: ViewModifier {
    let document: Document?
    @Environment(DocumentService.self) private var documentService: DocumentService?
    @Environment(ActionStore.self) private var actionStore: ActionStore?
    @Environment(WindowSteps.self) private var windowSteps: WindowSteps?

    func body(content: Content) -> some View {
        content.focusedSceneValue(\.pageNamesChecked, target)
    }

    private var target: PageNamesCheckedTarget? {
        guard let document, document.docType != .folder,
              let service = documentService else { return nil }
        let undo = actionStore?.actionsService, steps = windowSteps
        return PageNamesCheckedTarget(documentId: document.id, isMarked: PageNamesChecked.isMarked(document)) {
            Task { await PageNamesChecked.toggle(document, using: service, undo: undo, steps: steps) }
        }
    }
}

/// The reader's line about the mark, where the page's status is shown.
struct PageNamesCheckedLine: View {
    let document: Document?

    var body: some View {
        if let line = PageNamesChecked.readerLine(for: document) {
            Text(line)
                .font(.caption)
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 12).padding(.vertical, 4)
                .accessibilityIdentifier("reader.namesChecked")
        }
    }
}
