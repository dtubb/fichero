@testable import Fichero
import Foundation
import Testing

/// The Lines row's line edit is the Mac way (owner 2026-12-10, `source.editor.reading-edit-autosaves`): no Save
/// button; typing autosaves, Escape cancels the edit in progress, Undo takes back a saved edit. Played over
/// `ReaderLinesTests`' recorded engine.
extension ReaderLinesTests {
    /// WHY (`reader.lines.edit-saves-a-persons-reading`, the line edit is the Mac way: no Save button): Escape
    /// cancels the edit in progress and puts back the words from before it began, and writes nothing, even
    /// when the debounced autosave was waiting.
    @Test func escapeRestoresTheWordsFromBeforeTheEditAndWritesNothing() async throws {
        let page = try await loaded()
        let editor = ReaderLineEditor(segment: try line("seg-0003", in: page.store))
        await editor.load(page.service)
        let before = editor.shownWords
        editor.draft = "typed and abandoned"
        var saved = false
        editor.autosave.typed(after: .milliseconds(20)) { saved = true }
        editor.escape()
        try await Task.sleep(for: .milliseconds(80))
        #expect(editor.draft == before)
        #expect(!editor.isChanged)
        #expect(!saved, "Escape cancels the pending autosave")
        #expect(RecordedEngine.invoked.isEmpty)
    }

    /// WHY (the same ruling): typing is saved without a button -- the commit (focus leaving, Return, or the
    /// debounce) is the audited `representation.create` -- and Edit > Undo takes that saved edit back through
    /// the engine's own audited undo, by the audit id the save answered.
    @Test func aCommittedEditIsOneAuditedActionThatUndoTakesBack() async throws {
        let page = try await loaded()
        let steps = WindowSteps()
        let manager = steps.undoManager
        manager.groupsByEvent = false
        let runner = ReaderTextEditRunner(
            actionsService: ActionsService(client: page.client), segmentService: page.service, steps: steps,
            refreshPage: { _ in }
        )
        let editor = ReaderLineEditor(segment: try line("seg-0003", in: page.store))
        await editor.load(page.service)
        editor.draft = "ܐܒܪܗܡ ܐܘܠܕ"
        manager.beginUndoGrouping()
        await editor.save(runner: runner, service: page.service)
        manager.endUndoGrouping()
        #expect(RecordedEngine.invoked.count == 1, "one commit, one action")
        #expect(manager.canUndo)
        manager.undo()
        for _ in 0..<200 where RecordedEngine.undone.isEmpty { try await Task.sleep(for: .milliseconds(10)) }
        #expect(RecordedEngine.undone == ["audit-1"])
    }

    /// WHY (the same ruling): keystrokes close together are ONE autosave, after the last one.
    @Test func keystrokesCloseTogetherAreOneAutosave() async throws {
        let autosave = ReadingAutosave()
        var commits = 0
        for _ in 0..<5 { autosave.typed(after: .milliseconds(40)) { commits += 1 } }
        #expect(autosave.isPending)
        try await Task.sleep(for: .milliseconds(200))
        #expect(commits == 1)
        #expect(!autosave.isPending)
    }
}
