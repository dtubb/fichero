import Foundation

/// A page marked checked for names (`kg.teach.page-is-checked-for-names`, #5545), as the page's metadata carries it:
/// `checked_for.names` with who and when while the mark stands, `checked_for_cleared.names` once a correction of the
/// reading has cleared it. The engine writes both; the app only reads them and asks the route to set or clear the mark.
enum PageNamesChecked {
    static let menuTitle = "Names Checked on This Page"
    /// What a reading correction that cleared the mark says in the reader (the engine's reason, shortened).
    static let clearedLine = "Names check cleared: the text changed"
    /// The undo step's names: Edit > Undo says "Undo Mark Names Checked".
    static let markStepName = "Mark Names Checked"
    static let clearStepName = "Clear Names Checked Mark"

    /// What Page > Names Checked on This Page acts on: the page, whether it carries the mark, and the toggle.
    struct Target: Equatable {
        let documentId: String
        let isMarked: Bool
        let toggle: () -> Void

        static func == (lhs: Self, rhs: Self) -> Bool {
            lhs.documentId == rhs.documentId && lhs.isMarked == rhs.isMarked
        }
    }

    struct Mark: Equatable {
        let author: String
        let time: Date?
    }

    private static func slot(_ key: String, in document: Document) -> [String: Any]? {
        (document.metadata[key]?.value as? [String: Any])?["names"] as? [String: Any]
    }

    /// The mark the page carries now, nil without one.
    static func mark(of document: Document) -> Mark? {
        guard let slot = slot("checked_for", in: document) else { return nil }
        let time = (slot["at"] as? String).flatMap { Self.parse($0) }
        return Mark(author: slot["by"] as? String ?? "someone", time: time)
    }

    static func isMarked(_ document: Document) -> Bool { mark(of: document) != nil }

    /// The reader's one line: who and when while the mark stands, the clearing in words after a correction, else nil.
    static func readerLine(for document: Document?) -> String? {
        guard let document else { return nil }
        if let mark = mark(of: document) {
            guard let time = mark.time else { return "Names checked by \(mark.author)" }
            return "Names checked by \(mark.author), \(time.formatted(date: .abbreviated, time: .shortened))"
        }
        return slot("checked_for_cleared", in: document) == nil ? nil : clearedLine
    }

    /// Set the mark when the page has none, clear it when it has one: one route call, one undo step.
    @MainActor
    @discardableResult
    static func toggle(
        _ document: Document, using service: DocumentService, undo: (any UndoSetEngine)?, steps: WindowSteps?
    ) async -> Bool {
        await service.markChecked(document.id, checked: !isMarked(document), service: undo, steps: steps)
    }

    private static func parse(_ text: String) -> Date? {
        let fractional = ISO8601DateFormatter()
        fractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return fractional.date(from: text) ?? ISO8601DateFormatter().date(from: text)
    }
}
