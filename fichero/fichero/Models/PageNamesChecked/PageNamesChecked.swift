import Foundation

/// A page marked checked for names (`kg.teach.page-is-marked-by-a-person`, #5545). The engine keeps the mark and
/// decides whether it still stands: it answers `GET /api/pages/{id}/checked` with who, when and, once a correction of
/// the reading changed the text under the mark, the words saying so. The app words that answer and writes the mark
/// through the audited actions `page.mark_checked` and `page.unmark_checked`, one undo step each.
enum PageNamesChecked {
    static let menuTitle = "Names Checked on This Page"
    /// What a reading correction that cleared the mark says in the reader (the engine's reason, shortened).
    static let clearedLine = "Names check cleared: the text changed"
    /// The undo steps' names: Edit > Undo says "Undo Mark Names Checked".
    static let markStepName = "Mark Names Checked"
    static let clearStepName = "Clear Names Checked Mark"
    static let markAction = "page.mark_checked"
    static let unmarkAction = "page.unmark_checked"

    /// The engine's answer for one page.
    struct State: Equatable {
        let checked: Bool
        let markedBy: String?
        let markedAt: String?
        let cleared: String?
    }

    /// What Page > Names Checked on This Page acts on: the page, whether it carries the mark, and the toggle.
    struct Target: Equatable {
        let documentId: String
        let isMarked: Bool
        let toggle: () -> Void

        static func == (lhs: Self, rhs: Self) -> Bool {
            lhs.documentId == rhs.documentId && lhs.isMarked == rhs.isMarked
        }
    }

    /// The reader's one line: who and when while the mark stands, the clearing in words after a correction, else nil.
    static func readerLine(for state: State?) -> String? {
        guard let state else { return nil }
        if state.checked {
            let who = state.markedBy ?? "someone"
            guard let time = state.markedAt.flatMap(parse) else { return "Names checked by \(who)" }
            return "Names checked by \(who), \(time.formatted(date: .abbreviated, time: .shortened))"
        }
        return state.cleared == nil ? nil : clearedLine
    }

    /// The params both actions take.
    private static func actionParams(_ documentId: String) -> [String: String] {
        ["document_id": documentId, "work": "names"]
    }

    /// Set the mark when the page has none, take it away when it has one: one audited action, one undo step.
    /// `afterChange` re-reads the state after the action and after each undo and redo.
    @MainActor
    @discardableResult
    static func toggle(
        documentId: String, isMarked: Bool, actions: ActionsService, steps: WindowSteps?,
        afterChange: @escaping @MainActor () async -> Void
    ) async -> Bool {
        do {
            try await UndoableChange.invoke(
                isMarked ? unmarkAction : markAction, params: actionParams(documentId),
                named: isMarked ? clearStepName : markStepName, service: actions, steps: steps,
                afterEach: afterChange)
            await afterChange()
            return true
        } catch {
            return false
        }
    }

    private static func parse(_ text: String) -> Date? {
        let fractional = ISO8601DateFormatter()
        fractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return fractional.date(from: text) ?? ISO8601DateFormatter().date(from: text)
    }
}
