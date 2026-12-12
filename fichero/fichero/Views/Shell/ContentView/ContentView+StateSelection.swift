import SwiftUI

// MARK: - ContentView Selection & Visibility State

extension ContentView {

    /// Documents for the browser based on current library selection.
    ///
    /// During a transient search the RESULTS are the browsed set (user, live
    /// 2026-08-19: ⌘A selected 90 results but preview/inspector/title said
    /// "5 items" — every downstream consumer resolved the selection against
    /// the underlying folder instead of what was on screen, and Run Workflow
    /// received one document instead of the batch).
    var selectedDocuments: [Document] {
        activeSearchQuery != nil
            ? searchResultDocuments
            : TrashActionsTarget.browsed(trash: openTrashStore, folder: documentStore.currentDocuments)
    }

    /// The Trash the sidebar has selected, if any: its documents are what the folder view lists
    /// (`safety.trash.opens-like-any-folder`).
    var openTrashStore: TrashStore? {
        SidebarDestination.trashLibraryId(forSerializedID: sidebarSelectionState.selectedItemId)
            .flatMap { libraryManager.getLibrary(id: $0)?.trashStore }
    }

    /// Document to show in inspector. Precedence:
    ///   1. Grid selection — the leaf the user just clicked in the grid.
    ///   2. The viewMode's associated doc — the folder the user has open
    ///      in the sidebar (set by handleSelection on sidebar click).
    ///   3. detailDocument — legacy fallback for navigated-into doc state
    ///      that may not be cleared on every sidebar transition.
    /// (#712)
    var inspectorDocument: Document? {
        // What folder, if any, is the sidebar pointing at right now?
        let currentSidebarFolder: Document? = {
            if case .library(let doc) = viewMode { return doc }
            return nil
        }()

        // 0. A card chosen on the selected folder's canvas in the Preview (#5305): the Inspector
        //    shows that item while the Preview keeps the folder's board.
        // Same condition the Reader uses (`readerDocument`): the card's folder is the one shown.
        if let focus = folderCanvasFocus, let parentId = focus.parentId,
           parentId == detailDocument?.id || browserSelection.contains(parentId) {
            return focus
        }
        // 1. Grid selection — but ONLY if the selected doc actually
        //    belongs to the current sidebar folder. A stale or cross-
        //    folder browserSelection (e.g. left over from a previous
        //    folder, or auto-set when the grid first loaded) must NOT
        //    shadow the sidebar-selected folder. (#712)
        // Document-order primary, never Set.first (F3, 2026-08-09): the
        // inspector must name the SAME member of a multi-selection as the
        // preview and detail — a hash-order draw here is 'the inspector
        // shows another page'.
        if let firstId = shellPrimarySelectionId(
               in: browserSelection, orderedBy: selectedDocuments
           ),
           let doc = selectedDocuments.first(where: { $0.id == firstId }),
           // Search results span folders by design, so the stale-selection
           // parent guard only applies while browsing (2026-08-19).
           // A Trash lists items from many folders, so the same exemption holds there.
           activeSearchQuery != nil || openTrashStore != nil || doc.parentId == currentSidebarFolder?.id {
            return doc
        }
        // 1b. A row the table's outline expanded (a folder's child, 2026-09-30): it is not in the
        //     open folder's own listing, so rung 1 cannot find it and the Inspector fell through to
        //     the folder while the Preview and Reader showed the row. It is what was selected.
        if let detail = detailDocument, browserSelection.contains(detail.id) {
            return detail
        }
        // 2. Page focus — updated by scroll/page-flip via syncGridSelectionToPDFPage
        //    without touching detailDocument (#1463). Shows per-page KG/content
        //    while the WebKit pane stays pinned to the parent container.
        if let pageFocusDoc = pageFocusDocument {
            return pageFocusDoc
        }
        // 2b. Legacy: detailDocument may still be a page doc if set by direct
        //    navigation (double-click a page child) rather than scroll sync.
        if let pageDoc = detailDocument, pageDoc.docType == .page {
            return pageDoc
        }
        // 2c. An EXTRACTED node the user opened (a diary entry from a data
        //    view). Its parent is the PAGE, not the sidebar folder, so rung 1's
        //    parent guard can never accept it and it used to fall through to
        //    the folder — "the inspector should let me inspect the extracted
        //    node. right now it seems to have it highlighted on the parent"
        //    (Daniel 2026-08-16). Opening the entry is pointing at it.
        if let entry = detailDocument, entry.nodeKind == "entry" {
            return entry
        }
        // 3. Sidebar viewMode's folder doc.
        if let folder = currentSidebarFolder {
            return folder
        }
        // 4. Legacy fallback.
        return detailDocument
    }

    /// Whether we're in workflow mode
    var isWorkflowMode: Bool {
        if case .workflow = viewMode { return true }
        return false
    }

    /// Whether to show the navigation toolbar (layout/view pickers, add button)
    /// Only show for content modes (library, search, chat, workflows)
    var showNavigationToolbar: Bool {
        switch viewMode {
        case .library, .chat, .comparison, .workflow, .chain:
            return true
        case .batches, .automation, .schedule, .trigger, .activity:
            return false
        }
    }

    /// Whether to show the inspector toggle button.
    /// Keep this available across modes so inspector visibility is
    /// controlled by persistent window state, not current selection/view.
    var showInspectorToggle: Bool {
        true
    }

    /// Whether to show the view mode picker (icon/list/table/map)
    /// Shown for modes that support multiple content presentations.
    var showViewModePicker: Bool {
        switch sidebarMode {
        case .library, .workflows:
            return true
        case .chat, .automation, .activity, .research:
            return false
        }
    }

    /// Whether to show the layout mode picker (none/standard/widescreen)
    /// Only show for modes that have preview panes
    var showLayoutPicker: Bool {
        availablePreviewModes.count > 1
    }
}
