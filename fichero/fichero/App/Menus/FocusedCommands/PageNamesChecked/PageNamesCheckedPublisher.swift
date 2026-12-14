import SwiftUI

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
