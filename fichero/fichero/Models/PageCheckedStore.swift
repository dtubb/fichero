import FicheroAPIClient
import Foundation

/// Marking a page's names checked, or taking the mark away (`kg.teach.page-is-checked-for-names`, #5545).
/// The engine records who and when and answers the audit row, so the mark is one Edit > Undo step in the
/// window that made it. The control that calls this (the page's toolbar) is a later step of the stage.
@MainActor
final class PageCheckedStore {
    private let client: FicheroClient
    private let undo: (any UndoSetEngine)?

    init(client: FicheroClient, undo: (any UndoSetEngine)? = nil) {
        self.client = client
        self.undo = undo
    }

    /// Mark `documentId` checked for names (`checked: false` takes the mark away); true when the engine took it.
    @discardableResult
    func mark(_ documentId: String, checked: Bool = true, steps: WindowSteps? = nil) async -> Bool {
        guard case .ok(let done)? = try? await client.api.setPageCheckedApiDocumentsDocumentIdCheckedPost(
                path: .init(documentId: documentId), body: .json(.init(checked: checked))),
              let answer = try? done.body.json else { return false }
        registerUndo(answer.auditId, checked: checked, steps: steps)
        return true
    }

    /// The mark is one step: Edit > Undo takes the audit row back and restores the earlier mark.
    private func registerUndo(_ auditId: String?, checked: Bool, steps: WindowSteps?) {
        UndoableChange.register(
            [auditId].compactMap { $0 }, named: checked ? "Mark Page Checked" : "Clear Page Checked Mark",
            service: undo, steps: steps)
    }
}
