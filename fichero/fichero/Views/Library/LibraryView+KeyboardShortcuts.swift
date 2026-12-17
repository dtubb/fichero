import OSLog
import SwiftUI

private let libraryKeysLogger = Logger(
    subsystem: "app.fichero.fichero",
    category: "LibraryKeys"
)

// MARK: - Keyboard Shortcuts Extension

extension LibraryView {
    /// Whether `mode` can service the ROW keyboard grammar — arrows, type-ahead,
    /// Return-to-open, Space-to-preview (#4412).
    ///
    /// These handlers used to be applied to every mode, because they wrap
    /// `libraryContent` as a whole. On the canvas and in 3D that meant an arrow
    /// key moved the LIST selection while the user was looking at a spatial
    /// arrangement: the app changed state behind their back, with no visible
    /// cause, and they found out later. That is worse than the feature being
    /// absent — a missing key does nothing and says so.
    ///
    /// Spatial modes do nothing here for now. If they should get their own
    /// arrow behaviour (move the selected node? pan the camera?) that is a real
    /// design question and its own issue, not a default inherited by accident.
    ///
    /// Exhaustive switch on purpose: a new mode must decide, rather than
    /// silently inheriting row semantics the way canvas and space did.
    static func servicesRowKeyboardGrammar(_ mode: ViewDisplayMode) -> Bool {
        switch mode {
        case .icon, .list, .table, .columns: return true
        // The Data mode's renderers own their interactions (calendar day
        // cells, map pins); inheriting row semantics by accident is the
        // regression class this switch exists to prevent.
        case .canvas, .space, .grid, .cards, .timeline, .calendar, .geoMap, .words: return false
        // Not changed here: `.workspace` keeps today's behaviour because I could
        // not establish what it renders without running it, and removing a key
        // that DOES work is its own regression (#4412).
        case .workspace: return true
        }
    }

    /// Applies the row keyboard grammar — but only to modes that can service it.
    @ViewBuilder
    func withKeyboardShortcuts(_ content: some View) -> some View {
        if Self.servicesRowKeyboardGrammar(displayMode) {
            applyDeleteConfirmation(
                to: applyFocusedActions(
                    to: applyArrowKeyHandlers(
                        to: applyPrimaryKeyHandlers(to: applyQuickLookHandlers(to: content))
                    )
                )
            )
        } else {
            // Delete + focused actions still apply: ⌫ and the menu commands act
            // on the selection, which is shared across modes and meaningful on a
            // canvas. It is the ROW-ordinal handlers (arrows, type-ahead) that
            // have no meaning in a spatial arrangement. Space → Quick Look is
            // SELECTION-based, not row-ordinal, so it applies everywhere too —
            // on the canvases it used to fall off the end of the responder
            // chain and beep (#4601, Daniel 2026-08-19: "space is for quick
            // look").
            applyDeleteConfirmation(
                to: applyFocusedActions(to: applyQuickLookHandlers(to: content))
            )
        }
    }

    /// Space → Quick Look + the panel presenter, shared by BOTH branches of
    /// `withKeyboardShortcuts`: the presenter must be attached wherever
    /// `quickLook(_:)` can run (the context menu offers it in every mode).
    @ViewBuilder
    private func applyQuickLookHandlers(to content: some View) -> some View {
        content
            // Space → Quick Look of the cursor document, Finder-style
            // (#4160). Toggles: a second press closes the panel.
            .onKeyPress(.space) {
                guard !isTextEntryActive else { return .ignored }
                return quickLookSelectedDocument()
            }
            .quickLookPreview($quickLookURL)
    }

    /// The row keyboard grammar stands down while the user is TYPING
    /// somewhere: an inline rename, the quick-filter field, or the summoned
    /// search field (#4521). Ancestor `.onKeyPress` handlers intercept keys
    /// BEFORE a focused descendant TextField sees them, so any handler that
    /// claims a printable key (or Return/Space/arrows) makes that field look
    /// dead unless it yields here (2026-08-11: "it won't even let me search
    /// by typing into search box").
    var isTextEntryActive: Bool {
        renamingDocumentId != nil || filterFieldFocused || searchFieldFocused
    }

    @ViewBuilder
    private func applyPrimaryKeyHandlers(to content: some View) -> some View {
        content
            #if os(macOS)
            .onDeleteCommand(perform: promptDeleteSelected)
            #endif
            .onKeyPress(.return) {
                // Yield Return to a focused text field — there the key means
                // `.onSubmit`, not open-the-selected-row.
                guard !isTextEntryActive else { return .ignored }
                openSelectedDocument()
                return .handled
            }
            // ⌘A, through the RESPONDER CHAIN (2026-09-02, Daniel: "⌘A works
            // in icon view but not in list view; Edit ▸ Select All works but
            // shows no keyboard shortcut").
            //
            // The Edit menu's `SelectAllButton` is still the owner of the ⌘A
            // MENU key equivalent and still the only one — this is not a
            // second key equivalent, and `MenuShortcutBoundaryTests` is
            // unaffected. `.onKeyPress` sits in the responder chain, which
            // AppKit reaches only AFTER menu key equivalents have all
            // declined. So this fires in exactly the case that was broken:
            // the menu item's shortcut is missing or its route declined,
            // while the library list is the surface the user is typing at.
            // When the menu item does fire, the event never reaches here, so
            // there is no double-run.
            //
            // Scoped as tightly as the menu route: only when this view holds
            // keyboard focus, only when no text entry is live, and only when
            // there are rows — an empty surface still declines, so ⌘A falls
            // through the way `SelectAllRoute.none` intends.
            .onKeyPress(keys: ["a"], phases: .down) { keyPress in
                guard !isTextEntryActive,
                      keyPress.modifiers == .command else { return .ignored }
                guard !selectAllIds.isEmpty else { return .ignored }
                selectAll()
                return .handled
            }
            // Space + the Quick Look presenter live in
            // `applyQuickLookHandlers` — attached in BOTH branches of
            // `withKeyboardShortcuts` so the canvases get them too (#4601).
            .onKeyPress(characters: .alphanumerics.union(.punctuationCharacters)) { keyPress in
                guard !isTextEntryActive else { return .ignored }
                // Type-to-select is for BARE characters. Without this it
                // claimed ⌘-anything too, so any command chord the menu bar
                // declined (a disabled ⌘A, say) landed here and jumped the
                // selection to a row beginning with "a" — a keystroke that
                // should have fallen through to the responder chain instead
                // silently moved the user's selection.
                guard keyPress.modifiers.isDisjoint(with: [.command, .control, .option]) else {
                    return .ignored
                }
                handleTypeToSelect(keyPress.characters)
                return .handled
            }
    }

    @ViewBuilder
    private func applyArrowKeyHandlers(to content: some View) -> some View {
        content
            .onKeyPress(.upArrow, phases: .down) { _ in
                guard !isTextEntryActive else { return .ignored }
                return handleArrowKey(direction: .upDir)
            }
            .onKeyPress(.downArrow, phases: .down) { _ in
                guard !isTextEntryActive else { return .ignored }
                return handleArrowKey(direction: .down)
            }
            .onKeyPress(.leftArrow, phases: .down) { _ in
                guard !isTextEntryActive else { return .ignored }
                return handleArrowKey(direction: .left)
            }
            .onKeyPress(.rightArrow, phases: .down) { _ in
                guard !isTextEntryActive else { return .ignored }
                return handleArrowKey(direction: .right)
            }
            .onKeyPress(.pageUp, phases: .down) { _ in
                guard !isTextEntryActive else { return .ignored }
                return handleArrowKey(direction: .pageUp)
            }
            .onKeyPress(.pageDown, phases: .down) { _ in
                guard !isTextEntryActive else { return .ignored }
                return handleArrowKey(direction: .pageDown)
            }
            .onKeyPress(.home, phases: .down) { _ in
                guard !isTextEntryActive else { return .ignored }
                return handleArrowKey(direction: .home)
            }
            .onKeyPress(.end, phases: .down) { _ in
                guard !isTextEntryActive else { return .ignored }
                return handleArrowKey(direction: .end)
            }
            #if os(macOS)
            .onMoveCommand { direction in
                handleMoveCommand(direction)
            }
            #endif
    }

    /// Space → Quick Look (#4160): fetch the cursor document's source file
    /// through the storage service to a temp file (the engine may be remote —
    /// never a local path) and hand it to `.quickLookPreview`.
    func quickLookSelectedDocument() -> KeyPress.Result {
        if quickLookURL != nil {
            quickLookURL = nil
            return .handled
        }
        guard !isShowingEntitiesCollection,
              let primaryId = orderedPrimarySelectionId,
              let doc = navigableDocument(for: primaryId),
              !doc.isFolderLike else { return .ignored }  // a group has no file to Quick Look (#5570)
        quickLook(doc)
        return .handled
    }

    /// Shared Quick Look entry — Space and the context menu item (#4160)
    /// both land here.
    func quickLook(_ doc: Document) {
        Task { @MainActor in
            do {
                quickLookURL = try await SidebarDragID.exportSourceFile(
                    for: SidebarDragID(document: doc, libraryId: windowState.libraryId)
                )
            } catch {
                libraryKeysLogger.error(
                    "Quick Look fetch for \(doc.id, privacy: .public) failed: \(error.localizedDescription)"
                )
            }
        }
    }

    @ViewBuilder
    private func applyFocusedActions(to content: some View) -> some View {
        // ONE writer per focused key (2026-08-12): a horizontal/vertical
        // library split mounts TWO LibraryViews, and both wrote
        // librarySelectAll/librarySortField/… every frame — SwiftUI's
        // "FocusedValue update tried to update multiple times per frame"
        // fault, which re-invalidated the scene graph recursively at launch
        // and deepened the stack under the #4331 menu-build crash. The
        // PRIMARY pane owns the menu commands; a secondary split renders
        // rows only.
        if isSecondarySplitPane {
            content
        } else {
            applyPrimaryFocusedActions(to: content)
        }
    }

    // No `@ViewBuilder`: the body is one modifier chain behind an explicit
    // `return`, which opts out of the builder transform anyway.
    private func applyPrimaryFocusedActions(to content: some View) -> some View {
        // Computed ONCE per pass: it is both the enablement and the identity
        // below, and the two must be the same answer (see `selectAllIds`).
        let rowIds = selectAllIds
        return content
            .focusedSceneValue(
                \.librarySelectAll,
                FocusedLibraryAction(
                    // Enabled by the SAME list ⌘A will act on. Asking a
                    // different question here than `selectAllIds` answers is
                    // how a command comes up enabled and then does nothing —
                    // or comes up dead over a surface full of rows.
                    isEnabled: !rowIds.isEmpty,
                    // The row set is the action's IDENTITY, not just its
                    // enablement (2026-09-01, Daniel: "⌘A still does nothing").
                    // `FocusedLibraryAction` compares equal on `isEnabled` +
                    // `target`, and SwiftUI keeps the OLD value — closure and
                    // all — when the new one compares equal. With enablement
                    // alone, the first `isEnabled: true` publish pinned a
                    // closure over a snapshot of this view, so ⌘A kept
                    // selecting the rows of whatever folder and view mode were
                    // open at that instant. Naming the row set here republishes
                    // exactly when the target changes and never per frame.
                    target: focusedActionTarget(mode: displayMode.rawValue, ids: rowIds),
                    run: { selectAll() }
                )
            )
            .focusedSceneValue(
                \.libraryDeleteSelection,
                FocusedLibraryAction(
                    isEnabled: !isShowingEntitiesCollection && !selection.isEmpty,
                    // Same staleness, same fix: Delete's closure captures the
                    // selection it was published with, so the menu item has to
                    // republish when the selection changes.
                    target: focusedActionTarget(mode: displayMode.rawValue, selection: selection),
                    run: { promptDeleteSelected() }
                )
            )
            .focusedSceneValue(
                \.librarySortField,
                FocusedSortField(
                    // The EFFECTIVE field, not the stored one: while results
                    // are showing unsorted, the rows are in the engine's
                    // ranking and this menu must say so.
                    value: libraryToolbar.effectiveSortField.rawValue,
                    // …and route the choice through `apply`, which is what
                    // decides whether a mid-search pick overrides relevance.
                    // Writing `sortFieldRaw` directly left the override unset,
                    // so picking Name here checked Name and changed nothing —
                    // the same disagreement in the other direction.
                    set: { raw in
                        libraryToolbar.apply(
                            libraryToolbar.sortMenuModel
                                .selecting(LibrarySortField(rawValue: raw) ?? .name)
                        )
                    },
                    isSearching: libraryToolbar.searchIsActive
                )
            )
            .focusedSceneValue(
                \.librarySortAscending,
                FocusedSortAscending(
                    value: libraryToolbar.sortAscending,
                    set: { libraryToolbar.sortAscending = $0 }
                )
            )
    }

    @ViewBuilder
    private func applyDeleteConfirmation(to content: some View) -> some View {
        // ONE presentation modifier serves both the normal confirmation and
        // the #4198 child-only-selection notice (empty `documentsToDelete`
        // → "Nothing Deleted" + OK). Stacking a second `.alert` on this node
        // trapped non-deterministically at launch — same attribute-machinery
        // family as #3163 (duplicate .searchable) and #4189 (Optional view
        // under .safeAreaInset). Never add a sibling presentation here.
        content
            .confirmationDialog(
                documentsToDelete.isEmpty
                    ? "Nothing Deleted"
                    : "Delete \(documentsToDelete.count) document\(documentsToDelete.count == 1 ? "" : "s")?",
                isPresented: $showDeleteConfirmation,
                titleVisibility: .visible
            ) {
                if documentsToDelete.isEmpty {
                    Button("OK", role: .cancel) { deleteSkippedNote = nil }
                } else {
                    Button("Delete", role: .destructive) {
                        Task {
                            await performDeleteSelected()
                        }
                    }
                    Button("Cancel", role: .cancel) {
                        documentsToDelete = []
                        deleteSkippedNote = nil
                    }
                }
            } message: {
                if !documentsToDelete.isEmpty {
                    deleteConfirmationMessage
                }
                // #4198: the selection held child outline rows — say plainly
                // that they are not part of this delete.
                if let note = deleteSkippedNote {
                    Text(note)
                }
            }
    }

    // #603 Part 2: branch the copy by ingest mode so users see
    // an accurate description of what delete actually does for
    // their file. LINK preserves the original; COPY removes our
    // copy but the user's source file is untouched; MOVE is the
    // only mode where delete is genuinely terminal.
    @ViewBuilder
    private var deleteConfirmationMessage: some View {
        if documentsToDelete.count == 1, let doc = documentsToDelete.first {
            // #4416: the raw `name` is the engine's upload temp name for every
            // page child, and this is the last thing shown before a delete the
            // user cannot undo. Naming the file `fichero_upload_c84fgjke.pdf`
            // here asks them to confirm the destruction of something they have
            // no way to recognise.
            let title = DocumentTitle.displayName(for: doc)
            switch doc.ingestMode {
            case .link, .index:
                if let path = doc.path {
                    Text(
                        "Remove the Fichero reference to \"\(title)\"? "
                            + "The original file at \(path) will stay on disk."
                    )
                } else {
                    Text(
                        "Remove the Fichero reference to \"\(title)\"? "
                            + "The original file will stay on disk."
                    )
                }
            case .copy:
                Text(
                    "Delete Fichero's copy of \"\(title)\"? "
                        + "The file you imported from is untouched."
                )
            case .move:
                Text(
                    "Permanently delete \"\(title)\"? "
                        + "This file was moved into Fichero, so there's no other copy."
                )
            }
        } else {
            let modes = Set(documentsToDelete.map { $0.ingestMode })
            if modes == [.link] {
                Text(
                    "Remove \(documentsToDelete.count) Fichero references? "
                        + "The original files will stay on disk."
                )
            } else if modes == [.move] {
                Text(
                    "Permanently delete \(documentsToDelete.count) documents? "
                        + "These files were moved into Fichero, so there are no other copies."
                )
            } else {
                Text(
                    "Delete \(documentsToDelete.count) documents from Fichero? "
                        + "Items imported via LINK reference originals on disk; "
                        + "COPY items are removed; MOVE items are gone for good."
                )
            }
        }
    }
}
