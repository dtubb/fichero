@testable import Fichero
import Foundation
import Testing

/// Locks the multi-item drop feedback contract (#7 from the drag audit):
/// partially-applied drops summarise what was skipped and why; clean drops
/// stay silent; the Inbox empty-id sentinel never counts as a skipped item.
struct SidebarDropFeedbackTests {

    @Test("clean drop produces no banner")
    func cleanDropIsSilent() {
        #expect(sidebarDropOutcomeMessage(applied: 3, failed: 0, skips: SidebarDropSkipSummary()) == nil)
        #expect(sidebarDropOutcomeMessage(applied: 0, failed: 0, skips: SidebarDropSkipSummary()) == nil)
    }

    @Test("partial drop reports applied-of-total with reasons")
    func partialDropSummarises() {
        var skips = SidebarDropSkipSummary()
        skips.crossSection = 2
        skips.circular = 1
        let message = sidebarDropOutcomeMessage(applied: 2, failed: 0, skips: skips)
        #expect(message == "Dropped 2 of 5 items (2 in a different section, 1 would nest a folder inside itself).")
    }

    @Test("async copy/alias failures count as real outcomes, not successes")
    func asyncFailuresAreCounted() {
        // Review finding: the old banner counted dispatched Tasks as applied.
        let message = sidebarDropOutcomeMessage(applied: 1, failed: 2, skips: SidebarDropSkipSummary())
        #expect(message == "Dropped 1 of 3 items (2 failed).")
        let allFailed = sidebarDropOutcomeMessage(applied: 0, failed: 3, skips: SidebarDropSkipSummary())
        #expect(allFailed == "Nothing was dropped (3 items: 3 failed).")
    }

    @Test("fully-rejected non-self drop says nothing was dropped")
    func fullyRejectedDropSummarises() {
        var skips = SidebarDropSkipSummary()
        skips.circular = 1
        let message = sidebarDropOutcomeMessage(applied: 0, failed: 0, skips: skips)
        #expect(message == "Nothing was dropped (1 item: 1 would nest a folder inside itself).")
    }

    // MARK: - #4980: self-drop is refused silently, never an alert

    @Test("sidebarDropIsSelfTarget: pure identity check every drop site shares")
    func selfTargetCheck() {
        #expect(sidebarDropIsSelfTarget(draggedId: "doc:1", targetId: "doc:1"))
        // Dropping onto its own PARENT is a different id — allowed (no-op move).
        #expect(!sidebarDropIsSelfTarget(draggedId: "doc:1", targetId: "doc:parent"))
        // A descendant target is also a different id — self-check alone must
        // not catch it; that is `isDescendant`'s job.
        #expect(!sidebarDropIsSelfTarget(draggedId: "doc:1", targetId: "doc:child-of-1"))
    }

    @Test("a self-only drop produces no alert")
    func selfDropAloneIsSilent() {
        var skips = SidebarDropSkipSummary()
        skips.selfDrop = 1
        #expect(sidebarDropOutcomeMessage(applied: 0, failed: 0, skips: skips) == nil)
    }

    @Test("one self-drop among several dragged items stays silent about that one")
    func selfDropAmongMixedSelectionIsSilent() {
        // Three items dragged, one of them is the drop target itself: two
        // move, one is refused — and the drop as a whole must stay silent,
        // never reporting "1 dropped onto itself" as if it were a failure.
        var skips = SidebarDropSkipSummary()
        skips.selfDrop = 1
        #expect(sidebarDropOutcomeMessage(applied: 2, failed: 0, skips: skips) == nil)
    }

    @Test("a self-drop mixed with a REAL refusal still reports the real one, not the self-drop")
    func selfDropNeverAppearsAlongsideARealRefusal() {
        var skips = SidebarDropSkipSummary()
        skips.selfDrop = 1
        skips.circular = 1
        let message = sidebarDropOutcomeMessage(applied: 0, failed: 0, skips: skips)
        #expect(message == "Nothing was dropped (2 items: 1 would nest a folder inside itself).")
        #expect(!(message ?? "").contains("dropped onto itself"))
    }

    // MARK: - Option-drag copy (⌥ at drop time)

    @Test("Finder modifier grammar: plain=move, ⌥=copy, ⌘⌥=alias — documents only")
    func modifierDragGrammarIsDocumentOnly() {
        #expect(sidebarDropOperation(optionHeld: false, commandHeld: false, kind: .document) == .move)
        #expect(sidebarDropOperation(optionHeld: true, commandHeld: false, kind: .document) == .copy)
        #expect(sidebarDropOperation(optionHeld: true, commandHeld: true, kind: .document) == .alias)
        // ⌘ alone is the multi-select modifier, never a drop operation.
        #expect(sidebarDropOperation(optionHeld: false, commandHeld: true, kind: .document) == .move)
        // Kinds without targeted duplicate/alias endpoints keep move semantics.
        #expect(sidebarDropOperation(optionHeld: true, commandHeld: false, kind: .savedSearch) == .move)
        #expect(sidebarDropOperation(optionHeld: true, commandHeld: true, kind: .workflow) == .move)
        #expect(sidebarDropOperation(optionHeld: true, commandHeld: false, kind: .unknown) == .move)
    }

    @Test("alias naming follows the Finder same-folder rule")
    func aliasNamingRule() {
        // #116: this took a bare `sourceName: String`, and both production
        // callers handed it `source?.name` — a raw storage name written into
        // the engine as a new row. The parameter is now the Document itself,
        // so there is no String slot a caller can fill with an upload id.
        let inF1 = Document(parentId: "f1", name: "Paper")
        let loose = Document(parentId: nil, name: "Loose")

        #expect(sidebarAliasName(source: inF1, targetParentId: "f1") == "Paper alias")
        #expect(sidebarAliasName(source: inF1, targetParentId: "f2") == "Paper")
        #expect(sidebarAliasName(source: loose, targetParentId: nil) == "Loose alias")
    }

    /// The reason the signature changed: a storage filename must never be the
    /// name a NEW row is created with. Display leaks are fixed retroactively by
    /// changing the composer; a persisted one needs a human to rename the row.
    @Test("an alias is never created named after a storage filename")
    func aliasNeverPersistsAStorageName() {
        let upload = Document(parentId: "f1", name: "fichero_upload_9f2a3c.pdf")

        let name = sidebarAliasName(source: upload, targetParentId: "f1")

        #expect(!name.contains("fichero_upload"))
        #expect(name == "\(DocumentTitle.placeholder) alias")
    }

    /// A missing source is not a crash and not an empty name.
    @Test("a missing source still yields a usable name")
    func aMissingSourceIsHandled() {
        #expect(!sidebarAliasName(source: nil, targetParentId: "f1").isEmpty)
    }

    @Test("insertion drops route ⌥/⌘⌥ through the positioned executor")
    func insertionDropsSupportModifierGrammar() throws {
        for path in [
            "Views/Sidebar/Sections/SidebarView+UnifiedRows.swift",
            "Views/Sidebar/ItemRow/SidebarItemRow+Drop.swift"
        ] {
            let source = try appSource(path)
            #expect(source.contains("sidebarApplyInsertionDropOperation("), Comment(rawValue: path))
            // Modifiers are sampled ONCE at the drop moment and the sampled
            // value is passed through — re-reading .current() at the decision
            // site (the old grammar this pinned) can disagree with what the
            // user held when they released the drag.
            #expect(source.contains("SidebarDropModifiers.current()"), Comment(rawValue: path))
            #expect(source.contains("sidebarDropOperation(modifiers:"), Comment(rawValue: path))
            #expect(
                !source.contains("sidebarDropOperation(modifiers: .current()"),
                Comment(rawValue: "\(path): modifiers must be the drop-moment sample, not a re-read")
            )
        }
    }

    @Test("copy path routes through the audited document.duplicate action")
    func copyPathUsesAuditedAction() throws {
        let handlers = try appSource("Views/Sidebar/ItemRow/SidebarItemRow+DropHandlers.swift")
        // Modifiers sampled once at the drop moment, then per-item dispatch;
        // copy/alias outcomes are AWAITED before the banner claims anything.
        #expect(handlers.contains("let modifiersAtDrop = SidebarDropModifiers.current()"))
        #expect(handlers.contains("finishFolderDrop("))
        // The audited copy itself moved into the shared drop-operation
        // executor (SidebarDropOperation) — assert it there, not in the
        // per-row handlers file.
        let executor = try appSource("Views/Sidebar/ItemRow/SidebarDropOperation.swift")
        // Through the one undo helper since #5658: the same audited action, now a step ⌘Z takes back.
        #expect(executor.range(of: #"UndoableChange\.invoke\(\s*"document\.duplicate""#, options: .regularExpression) != nil)
        // The engine owns cycle/lock rules; failures surface on the banner.
        #expect(handlers.contains("sidebarState.dropErrorMessage = error.localizedDescription"))
    }

    @Test("a saved-search or workflow reorder the engine refuses is shown, never swallowed")
    func reorderFailureIsShown() throws {
        let rows = try appSource("Views/Sidebar/Sections/SidebarView+UnifiedRows.swift")
        for call in ["reorderSavedSearches(ordered)", "reorderWorkflows(ordered)"] {
            #expect(!rows.contains("try? await library.savedSearchService.\(call)"), Comment(rawValue: call))
            #expect(!rows.contains("try? await library.workflowService.\(call)"), Comment(rawValue: call))
            let callSite = try #require(rows.range(of: call))
            let after = rows[callSite.upperBound...].prefix(200)
            #expect(after.contains("sidebarState.dropErrorMessage = error.localizedDescription"), Comment(rawValue: call))
        }
    }

    private func appSource(_ relativePath: String) throws -> String {
        let url = try AppSource.root()
            .appendingPathComponent(relativePath)
        return try String(contentsOf: url, encoding: .utf8)
    }

    @Test("skip counts sum across reasons, but selfDrop never appears in the message")
    func skipTotals() {
        var skips = SidebarDropSkipSummary()
        skips.crossSection = 1
        skips.selfDrop = 1
        skips.circular = 1
        #expect(skips.total == 3)
        let message = sidebarDropOutcomeMessage(applied: 0, failed: 0, skips: skips)
        // selfDrop still counts toward the reported TOTAL item count (3), but
        // is never named as a reason (#4980) — only the real refusals are.
        #expect(
            message ==
                "Nothing was dropped (3 items: 1 in a different section, "
                + "1 would nest a folder inside itself)."
        )
    }
}
