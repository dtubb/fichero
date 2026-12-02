import Foundation

/// Rename in place in the Order list, Finder style (`source.editor.order-list-edits-like-finder`, Step 1.25;
/// `source.editor.rename-in-place`, #7111): Return, or a slow click on its name, edits the one selected row in place --
/// a line its text, through the one correction path (`CorrectLine`); any other segment its name, kept in its metadata
/// by `segment.rename`.
enum OrderRename {
    /// The name a segment was given, or nil when it has none.
    static func name(of segment: Segment?) -> String? {
        guard let name = (segment?.metadata?["name"]?.value as? String)?.trimmingCharacters(in: .whitespacesAndNewlines),
              !name.isEmpty else { return nil }
        return name
    }

    /// The words to start the edit with, or nil when it does not begin: several rows, or none. A line begins with its
    /// text, any other segment with its name.
    static func begins(on selected: [Segment]) -> String? {
        guard selected.count == 1, let only = selected.first else { return nil }
        return CorrectLine.offers(only) ? only.text ?? "" : name(of: only) ?? ""
    }

    /// What the empty field says it takes.
    static func placeholder(for segment: Segment?) -> String {
        CorrectLine.offers(segment) ? "Words" : "Name"
    }

    /// What Return in the field sends: the words to record, or nil when nothing changed (cancel-like).
    static func commit(_ typed: String, on line: Segment) -> String? {
        CorrectLine.text(typed, replacing: line.text)
    }

    /// What Return in a name field sends: one `segment.rename` with the version read, or nil when the name is the same.
    /// An emptied field clears the name.
    static func rename(_ typed: String, of segment: Segment) throws -> SegmentEdit.Call? {
        let typed = typed.trimmingCharacters(in: .whitespacesAndNewlines)
        guard typed != name(of: segment) ?? "" else { return nil }
        guard let version = segment.version else { throw SegmentEdit.Refusal.versionUnknown }
        return SegmentEdit.Call(action: "segment.rename", params: .batch(.rename(SegmentRenameRequest(
            segmentId: segment.id, expectedVersion: version, name: typed
        ))))
    }

    /// Whether a click on a row's name begins the edit (Finder's slow click): the row has been the one selected for
    /// longer than a double-click takes, and this is not the second click of a double-click (which reveals).
    static func slowClick(selectedSince: Date?, lastClick: Date?, now: Date, doubleClick: TimeInterval) -> Bool {
        guard let selectedSince, now.timeIntervalSince(selectedSince) > doubleClick else { return false }
        return lastClick.map { now.timeIntervalSince($0) > doubleClick } ?? true
    }

    /// Send what was typed on `row`: nil when it was sent or nothing changed, else why not. A line's words go through
    /// the one correction path; a name goes through the audited runner (one ⌘Z).
    @MainActor
    static func send(
        _ typed: String, on row: Segment, segmentService: SegmentService, actions: ActionsService?, steps: WindowSteps?
    ) async -> String? {
        do {
            if CorrectLine.offers(row) {
                guard let words = commit(typed, on: row) else { return nil }
                try await CorrectLine.send(row, words: words, segmentService: segmentService)
                return nil
            }
            guard let call = try rename(typed, of: row) else { return nil }
            guard let actions else { return "This window cannot edit." }
            try await SegmentEditRunner(actionsService: actions, store: SegmentStore.shared(for: segmentService))
                .run(call, documentId: row.documentId, actionName: "Rename", steps: steps)
            return nil
        } catch let refusal as SegmentEdit.Refusal {
            return SegmentEdit.notSentWords("Rename", refusal)
        } catch {
            return "\(CorrectLine.offers(row) ? "The line was not corrected" : "The name was not changed"): \(error.localizedDescription)"
        }
    }
}
