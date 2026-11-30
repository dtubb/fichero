import Foundation
import Observation

/// Cross-view focus for knowledge-graph interactions.
///
/// This is intentionally separate from document/sidebar selection. KG row,
/// card, and graph clicks update this state so the WebKit graph and source
/// preview can focus the same entity/claim without moving the library tree.
@MainActor
@Observable
final class KGFocusState {
    static let shared = KGFocusState()

    var focusedEntityId: String?
    var focusedClaimId: String?
    var sourceDocumentId: String?
    var sourcePageLabel: String?

    /// The entity whose readable entry the Reader shows although a document
    /// is open — set by the Inspector's "Open in Reader" (#4838), cleared by
    /// any later focus change.
    var readerEntryEntityId: String?

    /// A request to reveal an entity in the full Knowledge Graph force graph
    /// (#3452). Inspector "Show in Graph" affordances call ``requestGraphReveal``;
    /// ContentView watches ``graphRevealRequestToken`` and switches to the
    /// Knowledge Graph mode focused on ``focusedEntityId``. The token makes
    /// repeat reveals of the same entity still fire.
    private(set) var graphRevealRequestToken = 0

    /// Focus `entityId` and ask the shell to switch into the force-graph view.
    func requestGraphReveal(entityId: String) {
        focusEntity(entityId: entityId)
        graphRevealRequestToken &+= 1
    }

    /// Entities focused so far, oldest first, and the one shown now. Back and
    /// Forward move ``historyIndex`` without recording; a new focus drops what
    /// was ahead of it.
    private(set) var focusHistory: [String] = []
    private(set) var historyIndex = -1
    var canGoBack: Bool { historyIndex > 0 }
    var canGoForward: Bool { historyIndex >= 0 && historyIndex < focusHistory.count - 1 }

    func goBack() {
        guard canGoBack else { return }
        historyIndex -= 1
        applyHistoryEntry()
    }

    func goForward() {
        guard canGoForward else { return }
        historyIndex += 1
        applyHistoryEntry()
    }

    private func applyHistoryEntry() {
        let entityId = focusHistory[historyIndex]
        focusedEntityId = entityId
        focusedClaimId = nil
        sourceDocumentId = nil
        sourcePageLabel = nil
    }

    private func recordInHistory(_ entityId: String) {
        if historyIndex >= 0, focusHistory[historyIndex] == entityId { return }
        focusHistory.removeSubrange((historyIndex + 1)...)
        focusHistory.append(entityId)
        historyIndex = focusHistory.count - 1
    }

    func focusEntity(
        entityId: String?,
        sourceDocumentId: String? = nil,
        sourcePageLabel: String? = nil
    ) {
        guard focusedEntityId != entityId
            || focusedClaimId != nil
            || self.sourceDocumentId != sourceDocumentId
            || self.sourcePageLabel != sourcePageLabel
        else { return }
        if let entityId { recordInHistory(entityId) }
        if focusedEntityId != entityId { readerEntryEntityId = nil }
        focusedEntityId = entityId
        focusedClaimId = nil
        self.sourceDocumentId = sourceDocumentId
        self.sourcePageLabel = sourcePageLabel
    }

    // `entityId` has NO DEFAULT (#4834): the previous `= nil` was a trap —
    // omitting it silently CLEARED whatever entity was already focused
    // (`focusedEntityId = entityId` below is unconditional), which is how
    // Slice A's reveal call tore the Inspector's biography down mid-click
    // (spec: kg.read.sentence-opens-source-highlighted, finding A1). Every
    // caller must now say explicitly whether it keeps the current entity
    // (`entityId: state.focusedEntityId`) or clears it (`entityId: nil`).
    func focusClaim(
        claimId: String?,
        entityId: String?,
        sourceDocumentId: String? = nil,
        sourcePageLabel: String? = nil
    ) {
        guard focusedClaimId != claimId
            || focusedEntityId != entityId
            || self.sourceDocumentId != sourceDocumentId
            || self.sourcePageLabel != sourcePageLabel
        else { return }
        focusedClaimId = claimId
        focusedEntityId = entityId
        self.sourceDocumentId = sourceDocumentId
        self.sourcePageLabel = sourcePageLabel
    }

    func clear() {
        guard focusedEntityId != nil
            || focusedClaimId != nil
            || sourceDocumentId != nil
            || sourcePageLabel != nil
        else { return }
        readerEntryEntityId = nil
        focusedEntityId = nil
        focusedClaimId = nil
        sourceDocumentId = nil
        sourcePageLabel = nil
    }

    /// Compact push/pop bridge (#3011). Pushing an entity detail focuses it;
    /// popping back to the list (a `nil` leaf) clears KG focus so the list
    /// returns unfocused. Mirrors the compact entity NavigationStack's
    /// `navigationDestination(item:)` lifecycle.
    func syncPushedEntity(_ entityId: String?) {
        if let entityId {
            focusEntity(entityId: entityId)
        } else {
            clear()
        }
    }
}

// MARK: - Cross-window handoff (#4850)

/// `KGFocusState` is PER-WINDOW (`ContentView` owns one, `@State var
/// kgFocusState = KGFocusState()`) since #4850: a single process-wide
/// `.shared` instance meant a click in one window's Entities table also drove
/// a DIFFERENT window's Inspector — which resolves entities against ITS OWN
/// library — against the wrong one, surfacing as a false "Entity Unavailable".
///
/// "Open in New Window/Tab" (#1685) still needs a one-shot handoff: the new
/// window's own `KGFocusState` does not exist until the window finishes
/// opening, so there is nowhere per-window to write the initial focus to yet.
/// `.shared` is repurposed as EXACTLY that — a single-value mailbox, written
/// once by the opener and consumed once by the new window's first appearance,
/// never read by anything else. A THIRD window opened later must never
/// inherit a stale handoff, so consuming always clears it.
extension KGFocusState {
    /// Stash the focus a newly-opened window should start with. Call
    /// immediately before `WindowOpener.open(...)`.
    static func handOffToNewWindow(
        entityId: String?,
        claimId: String?,
        sourceDocumentId: String?,
        sourcePageLabel: String?
    ) {
        shared.focusedEntityId = entityId
        shared.focusedClaimId = claimId
        shared.sourceDocumentId = sourceDocumentId
        shared.sourcePageLabel = sourcePageLabel
    }

    /// Read and clear a pending hand-off, if any. Call once, from the
    /// receiving window's own `KGFocusState` instance (never from `.shared`
    /// itself, which would be a no-op self-copy-then-clear).
    func consumePendingHandoff() {
        guard self !== Self.shared else { return }
        guard Self.shared.focusedEntityId != nil || Self.shared.focusedClaimId != nil else { return }
        focusedEntityId = Self.shared.focusedEntityId
        focusedClaimId = Self.shared.focusedClaimId
        sourceDocumentId = Self.shared.sourceDocumentId
        sourcePageLabel = Self.shared.sourcePageLabel
        Self.shared.clear()
    }
}
