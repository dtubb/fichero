import FicheroAPIClient
import SwiftUI

/// Whether a library click on `clicked` should move the page-focus cursor
/// (onPageFocus) instead of re-rooting `detailDocument` — true exactly when
/// it is a PAGE of the PDF the preview is already rooted on, directly or via
/// an earlier page of the same parent. Re-rooting on a sibling page reloads
/// the transcript pane under a click meant to move within it (#1463 class);
/// table mode has moved the cursor since the sidebar page-click fix, and the
/// grid modes now match (2026-08-09, #100 sibling sweep).
///
/// Never while SEARCH RESULTS are showing (2026-09-02). The cursor-only path
/// assumes the list you are clicking in IS the rooted PDF — sibling pages of
/// the document already open — so moving the cursor rather than re-rooting is
/// the same document either way. A result list is not that list: its rows come
/// from anywhere in the library, and the one thing a click on a hit means is
/// "show me THIS result". A hit that happened to be a page of the currently
/// rooted PDF took the cursor branch and never re-rooted the reader, which is
/// what "the reader doesn't show the selected result" was.
///
/// FILE SCOPE deliberately: a static on a `View` inherits MainActor under the
/// macOS 26 SDK and SIGTRAPs Swift Testing off-main (DocumentThumbnailKind
/// precedent).
///
/// `isShowingSearchResults` is REQUIRED rather than defaulted: a new call site
/// must state which list its click came from, because getting it wrong is
/// silent — the reader simply does not move.
func pageClickMovesCursorOnly(
    clicked: Document,
    detailDocument: Document?,
    isShowingSearchResults: Bool
) -> Bool {
    guard !isShowingSearchResults else { return false }
    guard clicked.docType == .page, let root = detailDocument else { return false }
    let clickedParent = pdfParentDocumentId(of: clicked)
    guard clickedParent != nil else { return false }
    if root.fileType == .pdf { return clickedParent == root.id }
    if root.docType == .page { return clickedParent == pdfParentDocumentId(of: root) }
    return false
}

/// A page's owning PDF id: the explicit `pdf_parent_id` metadata when present
/// (virtual page cursors), else its `parentId` — the same ladder
/// `resolvedParentPDFDocumentId` reads.
func pdfParentDocumentId(of doc: Document) -> String? {
    doc.metadata["pdf_parent_id"]?.value as? String ?? doc.parentId
}

// MARK: - Selection, Tap Handling, and Open Affordances

extension LibraryView {

    // MARK: - Canvas / Spatial selection bridge (#4192)

    /// The canvas and spatial view modes speak `SpatialNode` ids (`doc:<id>`)
    /// and hold ONE selected node; every other view mode speaks raw document
    /// ids and holds a `Set`. They used to be two separate pieces of state —
    /// the canvas kept a private `spatialSelectedNodeId` that nothing read back
    /// — so selecting a row in List and switching to Canvas showed nothing
    /// selected, and clicking a card in Canvas never reached the inspector,
    /// the toolbar, or any of the selection-driven commands.
    ///
    /// This is the one binding both halves share: the canvas reads and writes
    /// the SAME `selection` the list, table, icon and column modes use.
    var canvasSelectedNodeIds: Binding<Set<String>> {
        Binding(
            get: { Self.canvasNodeIds(forSelection: selection) },
            set: { newNodeIds in
                // A canvas click is a click in this pane: the same three effects as `handleTap`
                // (#7114) — the shared selection, pane focus (the Inspector follows the focused
                // pane), and the preview rooted through the same seam. A multi-select or a clear
                // leaves the preview where it is: no one document a range is "about".
                let outcome = Self.canvasClickOutcome(forCanvasNodeIds: newNodeIds)
                selection = Self.librarySelection(forCanvasNodeIds: newNodeIds)  // == outcome.selection
                if outcome.claimsPaneFocus { onRequestFocus() }
                if let docId = outcome.previewDocumentId,
                   let doc = documents.first(where: { $0.id == docId })
                    ?? documentStore.currentDocuments.first(where: { $0.id == docId }) {
                    previewSelectedDocument(doc)
                }
            }
        )
    }

    /// What a write of `nodeIds` from the canvas does to the window. `nonisolated`: pure, testable off-main.
    nonisolated struct CanvasClickOutcome: Equatable {
        let selection: Set<String>
        let previewDocumentId: String?
        let claimsPaneFocus: Bool
    }

    nonisolated static func canvasClickOutcome(forCanvasNodeIds nodeIds: Set<String>) -> CanvasClickOutcome {
        CanvasClickOutcome(
            selection: librarySelection(forCanvasNodeIds: nodeIds),
            previewDocumentId: singleSelectedDocumentId(forCanvasNodeIds: nodeIds),
            claimsPaneFocus: true
        )
    }

    /// The one document a canvas selection is "about", or nil when the selection
    /// is empty, a multi-select, or a non-document node (an entity orb / canvas
    /// item that has no row in any list mode). Only a single document click roots
    /// the preview. `nonisolated`: pure, testable off-main (#4201).
    nonisolated static func singleSelectedDocumentId(forCanvasNodeIds nodeIds: Set<String>) -> String? {
        let docIds = librarySelection(forCanvasNodeIds: nodeIds)
        return docIds.count == 1 ? docIds.first : nil
    }

    /// The nodes the canvas should show as selected for a library selection.
    ///
    /// This used to return `String?` and map any multi-selection to nil, on the
    /// stated grounds that "the canvas's model is a single node" (#4409). That
    /// premise was false: `LibraryView.selection` is a `Set<String>` and
    /// `CanvasInteractionController.selectionSet` is a `Set<String>` — this
    /// bridge was the ONLY single-valued link in the chain, and it discarded
    /// the rest. Both ends were right and the adapter threw the answer away.
    ///
    /// `nonisolated` is LOAD-BEARING: a static on a `View` inherits the type's
    /// MainActor isolation under the macOS 26 SDK, and the Swift Testing suite
    /// that calls this runs on a cooperative thread — the off-main call SIGTRAPs
    /// the whole test process (#4201).
    nonisolated static func canvasNodeIds(forSelection selection: Set<String>) -> Set<String> {
        Set(selection.map { SpatialLibraryProjector.nodeId(forDocument: $0) })
    }

    /// The library selection for a node the user clicked on the canvas. A
    /// non-document node (an entity orb, a standalone canvas item) selects no
    /// document — it has no row in any list mode to select.
    nonisolated static func librarySelection(forCanvasNodeIds nodeIds: Set<String>) -> Set<String> {
        Set(nodeIds.compactMap { SpatialLibraryProjector.documentId(fromNodeId: $0) })
    }

    // MARK: - Tap Handling

    func canNavigateInto(_ doc: Document) -> Bool {
        doc.isNavigableContainer
    }

    /// Go into a container unless this pane already shows it. A double-click is also two single
    /// clicks (the double tap is simultaneous, #5276), so where a plain tap navigates (sidebar
    /// hidden, compact width) the same folder was entered two or three times: once per click and
    /// again by the double-click.
    func navigateIntoUnlessThere(_ doc: Document) {
        guard !Self.paneAlreadyShows(doc.id, folderId: folderId) else { return }
        onNavigateInto(doc)
    }

    /// `folderId` is the sidebar item id, which prefixes documents "doc:".
    nonisolated static func paneAlreadyShows(_ documentId: String, folderId: String?) -> Bool {
        folderId == "doc:\(documentId)" || folderId == documentId
    }

    /// Finder-style double-click: keep the source row selected in THIS window,
    /// then open it in place — navigate into containers, otherwise preview the
    /// document. Explicit New Tab / New Window affordances stay in the context
    /// menu. (#3364)
    func handleDoubleClick(_ doc: Document) {
        // While search RESULTS are showing, a double-click means "take me to
        // this hit's real home" (#4106): open the folder or reveal the file in
        // its container, leaving the results so Back returns to them. In-place
        // preview (single click) already showed it here; the double-click is
        // the navigate gesture. Folder browsing keeps the ordinary open below.
        if activeSearchQuery != nil {
            onRevealSearchResult(doc)
            return
        }
        // O10 (2026-08-09): only icon and list CONSUME the center target;
        // writing it in table/columns left a stale id that fired a spurious
        // center-scroll on the next switch to a consuming mode — the exact
        // bug the list consumer's comment says was fixed once already.
        if displayMode == .icon || displayMode == .list {
            listScrollCenterTarget = doc.id
        }
        openDocument(doc)
    }

    /// The modifiers currently held, translated for `SelectionGrammar`.
    /// `NSEvent.modifierFlags` is the live modifier state, still valid inside a
    /// tap callback; iOS has no equivalent on a tap, so it reports none and the
    /// grammar collapses to plain selection there.
    var currentSelectionModifiers: SelectionGrammar.Modifiers {
        #if os(macOS)
        let flags = NSEvent.modifierFlags
        var modifiers: SelectionGrammar.Modifiers = []
        if flags.contains(.shift) { modifiers.insert(.shift) }
        if flags.contains(.command) { modifiers.insert(.command) }
        // ⌥ was DROPPED here, which is why ⌥⇧-click read as a plain ⇧-click
        // and collapsed a full selection into a range instead of dropping the
        // clicked row (Daniel, 2026-09-01). The grammar ranks ⌥ above ⇧; this
        // is the seam that has to tell it ⌥ was held at all.
        if flags.contains(.option) { modifiers.insert(.option) }
        return modifiers
        #else
        return []
        #endif
    }

    /// Did the selection change that just fired come from the USER acting in
    /// this pane, or from state written elsewhere?
    ///
    /// The Table has no tap handler of its own to answer with — `NSTableView`
    /// owns its clicks — so its `onChange(of: selection)` is the only seam that
    /// sees a table click at all. But that same seam also fires for selections
    /// written by navigation and restore, and claiming pane focus on THOSE
    /// would let the library steal ⌘A from the sidebar the moment a folder
    /// click cleared the browser selection. `NSApp.currentEvent` is the live
    /// event being dispatched — the same seam `currentSelectionModifiers` reads
    /// for the modifier flags — so a click reads as a click and a programmatic
    /// write reads as nothing.
    var selectionChangeIsUserDriven: Bool {
        #if os(macOS)
        switch NSApp.currentEvent?.type {
        case .leftMouseDown, .leftMouseUp, .rightMouseDown, .rightMouseUp,
             .otherMouseDown, .otherMouseUp, .keyDown:
            return true
        default:
            return false
        }
        #else
        return true
        #endif
    }

    /// One click, one grammar (#4377).
    ///
    /// This used to be three private methods with their own anchor handling,
    /// and the ⇧ branch silently did NOTHING whenever the anchor was missing or
    /// no longer visible — after a filter change, a re-sort, a columns-mode
    /// switch, or a selection restored from state rather than clicked. That is
    /// why shift-click read as "not enabled". `SelectionGrammar` always returns
    /// a selection; there is no path back to a no-op.
    func handleTap(_ doc: Document) {
        onRequestFocus()
        // ⇧-click ranges in EVERY mode, icon included (Daniel, 2026-08-28:
        // "in icon view you can shift click to select continuously in either
        // direction"). This reverses #4582 (2026-08-19), which remapped ⇧ to
        // ⌘ in icon mode on the theory that a reading-order range reads wrong
        // across a 6-wide grid. Finder ranges in icon view too, and reaching
        // for ⇧ to take everything between two tiles turned out to be the
        // commoner intent than toggling one. ⌘-click still toggles a single
        // tile, so nothing was lost. The grammar's range is min...max, so
        // either direction works without further help.
        let result = SelectionGrammar.click(
            id: doc.id,
            in: keyboardNavigationDocuments.map(\.id),
            selection: selection,
            anchor: selectionAnchor,
            modifiers: currentSelectionModifiers
        )
        apply(result)

        // The preview follows the row you just acted on — unless the click
        // DESELECTED it, in which case previewing it would contradict the
        // selection.
        if result.selection.contains(doc.id) {
            previewSelectedDocument(doc)
        }

        // Drill-in is a PLAIN-click behaviour only: a ⇧ or ⌘ click is building
        // a selection, and navigating away mid-build would throw it out.
        guard currentSelectionModifiers.isEmpty else { return }
        if Self.plainTapNavigatesInto(
            isNavigableContainer: canNavigateInto(doc),
            sidebarHidden: sidebarHidden,
            isCompactWidth: horizontalSizeClass == .compact
        ) {
            navigateIntoUnlessThere(doc)
        }
    }

    /// Root the preview/inspector on a document the user just selected — the ONE
    /// seam every selecting surface shares (grid handleTap and the 2D canvas), so
    /// they behave identically (#1463 one-seam rule).
    ///
    /// A page of the ALREADY-rooted PDF moves the page-focus cursor only
    /// (2026-08-09, #100 sibling sweep): table mode has done this via onPageFocus
    /// since the sidebar page-click fix, while the grid modes re-rooted
    /// detailDocument — reloading the transcript pane under a click meant to move
    /// within it (#1463 class) and leaving the preview's page label to a stale
    /// cursor. Everything else re-roots the preview.
    func previewSelectedDocument(_ doc: Document) {
        let cursorOnly = pageClickMovesCursorOnly(
            clicked: doc,
            detailDocument: detailDocument,
            // The SAME condition the mode-scoping fix uses: while a query is up
            // this pane is showing hits, not a folder listing.
            isShowingSearchResults: activeSearchQuery != nil
        )
        NavTrace.log(
            "preview.tap",
            "\(doc.id) type=\(doc.docType.rawValue) search=\(activeSearchQuery != nil) "
                + "-> \(cursorOnly ? "onPageFocus(cursor)" : "detailDocument=doc")"
        )
        // INSTANT FEEDBACK (Daniel, 2026-09-28: clicking an item "takes too long"; the click should
        // answer at once even if the item takes a moment). The selection highlight is set by the
        // caller in THIS event; the panes that follow the preview (Preview, Inspector, Reader) rebuild
        // on the NEXT turn of the main run loop, so the highlight draws first instead of waiting for
        // the heaviest pane. FIFO: a quicker second click still lands last.
        DispatchQueue.main.async {
            if cursorOnly {
                onPageFocus(doc)
            } else {
                detailDocument = doc
            }
        }
    }

    /// Commit a grammar result to the three pieces of selection state, which
    /// always move together.
    func apply(_ result: SelectionGrammar.Result) {
        selection = result.selection
        selectionAnchor = result.anchor
        selectionCursor = result.cursor
    }

    /// Whether a PLAIN tap opens a navigable container in place (#2666).
    /// Regular width drills in only when the sidebar is hidden — the sidebar is
    /// the primary folder navigator there, so a single click is selection.
    /// Compact width (iPhone) has NO persistent sidebar even though the shell's
    /// `showSidebar` state stays true, so the row tap is the only way into a
    /// folder — without the compact clause, folders on iPhone highlighted but
    /// never opened, cutting off every document nested below the root.
    /// nonisolated: pure, testable off-main (#4201).
    nonisolated static func plainTapNavigatesInto(
        isNavigableContainer: Bool,
        sidebarHidden: Bool,
        isCompactWidth: Bool
    ) -> Bool {
        isNavigableContainer && (sidebarHidden || isCompactWidth)
    }

    /// The entity browser reads the SAME grammar over its own ordered ids —
    /// one rulebook, two lists (#4377).
    func handleEntityTap(_ entity: Components.Schemas.KnowledgeEntity) {
        onRequestFocus()
        apply(SelectionGrammar.click(
            id: entitySelectionId(for: entity),
            in: filteredEntities.map { entitySelectionId(for: $0) },
            selection: selection,
            anchor: selectionAnchor,
            modifiers: currentSelectionModifiers
        ))
        focusEntityIfPossible(entity)
    }

    /// Open an entity picked from the entities library table (Phase 2). An entity
    /// is not a single page, so a click does NOT jump to a source document — it
    /// FOCUSES the entity (so the inspector's KG view surfaces it with its claims)
    /// and roots the preview on one of its source documents when that document is
    /// loaded, giving the detail pane a document context. The per-claim
    /// "go to source" then happens inside that editor.
    func openEntityFromLibrary(_ entity: Components.Schemas.KnowledgeEntity) {
        onRequestFocus()
        if let id = entity.id {
            kgFocusState.focusEntity(entityId: id)
        }
        if let firstSource = entity.sourceDocumentIds?.first,
           let doc = documents.first(where: { $0.id == firstSource }) {
            detailDocument = doc
        }
    }

    func handleEntityDoubleClick(_ entity: Components.Schemas.KnowledgeEntity) {
        let entityId = entitySelectionId(for: entity)
        withAnimation(.easeInOut(duration: 0.2)) {
            apply(SelectionGrammar.click(
                id: entityId,
                in: filteredEntities.map { entitySelectionId(for: $0) },
                selection: selection,
                anchor: selectionAnchor,
                modifiers: []
            ))
        }
        listScrollCenterTarget = entityId
        focusEntityIfPossible(entity)
    }

    // MARK: - Open Affordances (#1685)

    /// In-window "Open": navigate into containers, otherwise show the doc in
    /// the detail/preview pane. Mirrors the existing double-click open path.
    func openDocument(_ doc: Document) {
        // Opening is a plain selection of one row — cursor included, so the
        // arrows resume from what you just opened rather than from wherever
        // the previous anchor was (#4377).
        // #4882: a workflow mirror's special case is GONE — `apply(...)`
        // above already makes this row the single selection, and
        // `ContentView.activeWorkflowItem` (`workflowCanvasSelection`)
        // picks up a single-selected workflow row directly, showing its
        // canvas/run log/Inspector in place with no mode flip. Double-click
        // used to flip `viewMode` into `.workflow(_)` via a
        // `.sidebarRevealDocument` post — a SECOND way to open a workflow,
        // now removed: double-click converges on the same result single-
        // click already gives (traced: `doc.isNavigableContainer` is false
        // for a workflow mirror — `docType: .file`, no `fileType` — so the
        // ordinary path below takes its `else`, `detailDocument = doc`,
        // which is inert here since `activeWorkflowItem` resolves first).
        apply(SelectionGrammar.select(doc.id))
        if canNavigateInto(doc) {
            navigateIntoUnlessThere(doc)
        } else {
            detailDocument = doc
        }
    }

    /// "Open in New Tab / New Window": open a fresh window on this library via
    /// the shared Safari new-window path, asking it to focus this document
    /// once its rows load.
    func openDocumentInNewWindow(_ doc: Document, asTab: Bool) {
        WindowOpener.open(
            libraryId: windowState.libraryId,
            documentId: doc.id,
            asTab: asTab,
            using: openWindow
        )
    }

    /// Hand-off consumer for a cross-window open intent. When a window is
    /// opened via "Open in New Tab/Window" with a pending document id, select
    /// and preview that document here, then clear the intent so sibling
    /// windows don't also consume it.
    func consumePendingOpen() {
        // Per-window intent first (#1685): the freshly opened window claimed
        // the id into its own WindowState at init, so only IT consumes — a
        // background window sharing this library's documentStore never hijacks
        // the open on a revision tick.
        if let pendingId = windowState.pendingOpenDocumentId {
            consumeWindowPendingOpen(pendingId)
            return
        }
        consumeSharedPendingOpen()
    }

    /// Production "Open in New Tab/Window" hand-off for the freshly opened
    /// window. `openDocument` routes a container (folder / PDF) through
    /// `onNavigateInto` — so the new window opens ALREADY NAVIGATED INTO the
    /// folder, its contents shown — and a file through the detail pane, exactly
    /// as the in-window Open does. Fetches the target by id when it is not in
    /// this pane's listing (a nested folder, or a search hit's source, #4106),
    /// which is what previously stranded new windows at the library root.
    private func consumeWindowPendingOpen(_ pendingId: String) {
        if let doc = documents.first(where: { $0.id == pendingId }) {
            windowState.pendingOpenDocumentId = nil
            openDocument(doc)
            return
        }
        // Claim the id (nil it) before the async fetch so overlapping revision
        // ticks don't each launch one; on failure — e.g. the engine isn't
        // connected yet — restore it so a later tick retries.
        windowState.pendingOpenDocumentId = nil
        Task { @MainActor in
            if let doc = try? await documentStore.documentService.getDocument(pendingId) {
                openDocument(doc)
            } else {
                windowState.pendingOpenDocumentId = pendingId
            }
        }
    }

    /// XCUITest hand-off (UITestSupport sets the SHARED id directly rather than
    /// through a fresh-window open). Unchanged behaviour: a UI test runs one
    /// window, so there is no cross-window race; the seeded document is shown
    /// straight in the detail/inspector, never navigated into.
    private func consumeSharedPendingOpen() {
        guard let pendingId = libraryManager.pendingOpenDocumentId else { return }
        if let doc = documents.first(where: { $0.id == pendingId }) {
            libraryManager.pendingOpenDocumentId = nil
            openDocument(doc)
            return
        }
        guard isUITesting() else { return }
        libraryManager.pendingOpenDocumentId = nil
        Task { @MainActor in
            if let doc = try? await documentStore.documentService.getDocument(pendingId) {
                // Full open (selection + detail + inspector), matching the
                // in-listing branch above. Setting `detailDocument` alone loaded
                // the document's data but left the sidebar selection nil and the
                // view in library mode, so the DocumentInspector section bar
                // (inspectorSection-*) never rendered — the seeded document must
                // actually OPEN, exactly as a user click does, for the KG UI test.
                openDocument(doc)
            } else {
                libraryManager.pendingOpenDocumentId = pendingId
            }
        }
    }
}
