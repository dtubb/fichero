import Combine
import FicheroAPIClient
import OSLog
import SwiftUI
import UniformTypeIdentifiers

/// WHAT the library pane is showing, driven from OUTSIDE (the sidebar): documents,
/// or a library-wide knowledge-graph collection. `.entities` predates the
/// node-model tables; `.claims` (P4) joins it so the sidebar's two peer KG
/// sections both flow through the same library. #4884: this is the WINDOW's
/// default, not the final answer for every pane — `LibraryView.effectiveContentKind`
/// lets a pane's own EXPLICIT kind (the chip) override this per-pane; see its
/// doc comment (`LibraryView+ContentBranches.swift`).
enum LibraryContentCollection {
    case documents
    case entities
    case claims
}

/// Grid/List/Table/Map view of documents
struct LibraryView: View {
    let documents: [Document]
    let contentCollection: LibraryContentCollection
    let isLoading: Bool
    let isConnected: Bool
    let errorMessage: String?
    let onRetry: () -> Void
    /// Sort field / direction / filter-bar visibility, lifted out of @State so
    /// the in-content mode rail can drive them too (#1477). Owned by ContentView.
    @Bindable var libraryToolbar: LibraryToolbarState
    @Binding var selection: Set<String>
    @Binding var detailDocument: Document?
    var isPaneFocused: Bool = false
    /// The WINDOW's mode — the default a pane starts from.
    let defaultDisplayMode: ViewDisplayMode
    /// The modes this window can offer, for the head's lens menu (Daniel,
    /// 2026-08-23: the view-mode picker leaves the window toolbar).
    var availableDisplayModes: [ViewDisplayMode] = ViewDisplayMode.allCases
    /// Per-PANE mode override (Daniel, 2026-08-23: "if you choose one
    /// library as 3D both become 3D" — the window value is shared, so a
    /// secondary split pane keeps its own choice here).
    @State var paneDisplayModeOverride: ViewDisplayMode?
    /// The layout an applied workspace requests for THIS library pane (Read = table, Browse = icons,
    /// …), published by `ContentView.paneNodeView`; nil outside a workspace. Preferred over the
    /// window's global mode, but a per-pane override the user set still wins.
    @Environment(\.paneLibraryLayout) var paneLibraryLayout
    /// The Trash this pane is listing, or nil for a folder. Non-nil is read-only (`safety.trash.opens-like-any-folder`).
    @Environment(\.libraryTrash) var libraryTrash
    /// What THIS pane shows: its own user override, else the workspace's requested layout, else the
    /// window's mode.
    var displayMode: ViewDisplayMode { paneDisplayModeOverride ?? paneLibraryLayout ?? defaultDisplayMode }
    /// Routes a lens pick through ContentView's one mode-change seam.
    var onChangeDisplayMode: ((ViewDisplayMode) -> Void)?
    /// Hides the library list pane (the toolbar toggle's seam). nil when
    /// hiding is refused (last visible pane) — the head then shows no X.
    var onClosePane: (() -> Void)?
    /// Pin to current view (Daniel, 2026-08-23): the host freezes/thaws the
    /// browsed set. nil hides the pin row.
    var isPanePinned: Binding<Bool>?
    /// False where another pane head already holds this view's choice: a folder in the Source pane is chosen in the Source
    /// head's "Show folder as" (`library.preview.folder-view-one-head`, #6562), so its rows draw no second head under it.
    var showsPaneHead = true

    let folderId: String?  // Current folder ID for per-folder sort persistence
    var onRequestFocus: () -> Void = {}  // Called on tap to pull keyboard focus into content area
    var onRequestPreviousPaneFocus: () -> Void = {}  // Left arrow in list/table — move to sidebar
    var onRequestNextPaneFocus: () -> Void = {}  // Right arrow in list/table — move to inspector
    var onNavigateInto: (Document) -> Void = { _ in }  // Double-click on folder/PDF — navigate into it
    /// Called when a page item row is selected in the outline table (#2405).
    /// Callers should set `pageFocusDocument` to drive reader + inspector focus.
    var onPageFocus: (Document) -> Void = { _ in }
    /// Double-click on a row WHILE transient search results are showing: take
    /// the user to where the item actually lives in the tree — open the folder
    /// (contents shown) or land on the file inside its containing folder — and
    /// leave the results so Back returns to them (#4106). Only invoked while
    /// `activeSearchQuery != nil`; ordinary browsing keeps the in-place open.
    var onRevealSearchResult: (Document) -> Void = { _ in }
    /// When the sidebar is hidden, single-click in the grid acts like Finder
    /// (no-sidebar fallback): plain click navigates INTO navigable containers
    /// instead of just selecting. Modified clicks (Shift/Cmd) still select
    /// only — you can't have a multi-select if one click navigates away.
    /// (#786)
    var sidebarHidden: Bool = false
    /// Submit handler for the toolbar search field. ContentView wires
    /// this to runToolbarSearch so typing+Return in library mode fires
    /// a global search and switches the sidebar into search mode —
    /// matches the behaviour of every other mode-specific .searchable.
    var onToolbarSearchSubmit: (String) -> Void = { _ in }
    /// Sidebar-parity Add to Chat (#4121): the host opens chat scoped to the
    /// current selection; nil hides the menu item (previews, non-chat hosts).
    var onAddToChat: (() -> Void)?
    /// The engine-search field's text and mode, now that the field lives in
    /// the library's own mini toolbar rather than on the window (#4407).
    /// Defaulted so the previews construct unchanged.
    var searchFieldText: Binding<String> = .constant("")
    var searchFieldMode: Binding<SearchFieldMode> = .constant(.ask)
    /// The transient search this grid is showing results for, if any (#4403).
    /// Non-nil means the empty state must talk about the SEARCH — never about
    /// choosing a collection, which is what it used to fall back to under a
    /// header reading "3 results for …".
    var activeSearchQuery: String?
    /// What that search matched, per kind. The grid can only render the
    /// document leg, so these are how the body explains a header count it
    /// cannot show.
    var searchHitCounts: SearchHitCounts = SearchHitCounts()
    /// Per-hit matched text + relevance for the active search (#11): rows
    /// show WHY a document matched ("why does 'Colombia' get us this
    /// image?") and its relevance on the right. Empty outside search.
    var searchRowHits: [String: TransientSearchRowHit] = [:]

    /// The §20.3 "Colour by" choice, written by `CanvasColourPicker` in the
    /// canvas control strips and read here to build the tint channel.
    @AppStorage(CanvasColourBy.storageKey) var canvasColourByRaw = CanvasColourBy.off.rawValue

    @State var searchText: String = ""
    /// The tools Project > Workflows > Run Alone offers (the engine's tools answer).
    @State var runAloneTools: [ToolInfo] = []
    /// Precomputed lowercased ⌘F search keys per docId (#3865). Rebuilt only when
    /// the document set changes, so keystroke filtering is a dict lookup, not a
    /// fresh full-OCR scan. See `rebuildDocumentSearchKeys`.
    @State var documentSearchKeys: [String: String] = [:]
    /// The ONE file-picker presenter every import affordance shares (#4449):
    /// the bottom-bar Import button, and the folder contextual-menu "Import
    /// Here…" item. Originally #2313 for just the bottom bar.
    @State var showingFileImporter = false
    /// The container the in-flight `showingFileImporter` picker imports into.
    /// Set immediately before flipping `showingFileImporter = true` so every
    /// presenter states its own target explicitly — nil silently lands
    /// documents at the library root, which is the "+ on a folder imports to
    /// the root" bug this issue exists to close (#4449).
    @State var fileImportTargetFolderId: String?
    /// Link/Copy/Move for the in-flight `showingFileImporter` picker (#4452)
    /// — the Data-menu Import submenu offers all three; the bottom-bar and
    /// contextual-menu affordances always want `.link` and set this
    /// explicitly rather than relying on the default.
    @State var fileImportMode: IngestMode = .link
    /// Metadata-popover choice (#18): which optional attributes list rows
    /// display. App-wide preference, comma-joined raw values.
    /// Versioned key (2026-09-02): the "Status and Date are OFF by default"
    /// ruling has always been the DEFAULT, but a stored value from before it
    /// outlives a default change. `.v2` applies the ruling once on existing
    /// installs; the Metadata menu owns it from there.
    /// Kept per pane (#5280): two Library panes used to share it.
    @PaneStorage(LibraryRowAttribute.storageKey) var rowAttributesRaw: String = LibraryRowAttribute.defaultRaw
    /// Lines of body text a list row reserves — 2 / 4 / 6, from the same
    /// Metadata control (Daniel, 2026-09-02).
    @PaneStorage(LibraryRowContentLines.storageKey)
    var rowContentLinesRaw: Int = LibraryRowContentLines.defaultValue.rawValue
    /// The Show control's narrowing half (2026-08-31): Regions / Extracted Data.
    /// Spreads-vs-Pages is NOT stored here — that is an engine tier and
    /// `DocumentStore.libraryLevel` owns it; see `LibraryShowKind`.
    @PaneStorage(LibraryShowKind.storageKey) var showKindRaw: String = LibraryShowKind.pages.rawValue
    @FocusState var filterFieldFocused: Bool
    /// The summoned engine-search field (#4521). Tracked so the row keyboard
    /// grammar can stand down while the user is TYPING — ancestor `.onKeyPress`
    /// handlers intercept keys before a focused descendant TextField sees
    /// them, so without this guard the search field looked dead (2026-08-11:
    /// "it won't even let me search by typing into search box").
    @FocusState var searchFieldFocused: Bool
    @State var sortOrder: [KeyPathComparator<Document>] = [.init(\.filedOrder, order: .forward)]  // As Filed, the default (#5570)
    // Per pane (#5280): two Library panes in one window used to share the window's sort.
    @PaneStorage("library.sortFieldsByFolder") var sortFieldsByFolderJSON: String = "{}"
    @PaneStorage("library.sortAscendingByFolder") var sortAscendingByFolderJSON: String = "{}"

    // Workflow picker state
    @State var showWorkflowPicker = false
    /// The taxonomy table, opened by the Categories… menu command (`proto.taxonomy.browser-is-a-table-with-counts`).
    @State var showTaxonomyBrowser = false
    @State var selectedDocumentIdsForBatch: [String] = []
    /// The data views' own selection numbers for the status line (nil in
    /// browse modes) — reported by DatasetModeView.
    @State var datasetSelectionStatus: DatasetSelectionStatus?
    /// The dataset facets' store — pane-owned (2026-08-24) so the ONE bottom
    /// bar's cluster and the renderer act on the same state. Per pane
    /// instance, like the split state: split panes keep independent facets.
    @State var datasetStore = DatasetModeStore()
    /// What a dataset renderer is SHOWING, in view order — what ⌘A covers in
    /// those modes (Daniel, 2026-08-23: "visible surface, always"). Empty
    /// outside them.
    @State var datasetVisibleIds: [String] = []
    /// What the Entities/Claims tables are SHOWING, post-filter (#4851/#4794)
    /// — what ⌘A covers when `contentCollection` is `.entities`/`.claims`.
    /// Reported by `EntitiesLibraryContent`/`ClaimsLibraryContent`, the SAME
    /// `onVisibleIds` shape `datasetVisibleIds` already uses. Empty outside
    /// those collections.
    @State var entitiesVisibleIds: [String] = []
    @State var claimsVisibleIds: [String] = []

    /// #4856: the Entities/Claims filter (text + type) now lives in the
    /// shared bottom bar's filter slot, not a second bar each content view
    /// drew for itself. One pair of state, reused by whichever KG content
    /// kind is active — only one is ever visible in a pane at once, and
    /// switching kind already clears `selection` (`contentKindBinding`), so
    /// reset the filter alongside it rather than leaking one kind's filter
    /// text into the other's table.
    @State var kgContentFilterText: String = ""
    @State var kgContentFilterType: String?
    /// The type menu's own rows — reported UP by whichever content view is
    /// active (the same shape `onVisibleIds` already reports through),
    /// since only the content knows what claim/entity types its loaded rows
    /// actually contain.
    @State var kgContentAvailableTypes: [String] = []
    /// Set true by the shared footer's "+" when the active content kind is
    /// Entities or Claims (§ Documents keeps its own New Folder action) —
    /// read by whichever content view is mounted to open ITS OWN create
    /// sheet, the same `NewEntitySheet`/`NewClaimSheet` each already used.
    @State var kgContentAddRequested = false
    /// #4966: true while the narrow-pane filter popover is open — the shared
    /// footer's condensed/overflow rungs both open the SAME popover (a live
    /// `TextField` has no icon-only or menu-row coat to collapse into).

    /// Document pending presentation in the Add-to-Workspace picker (#1494).
    /// Non-nil drives the `.sheet(item:)` below.
    @State var workspacePickerDocument: Document?
    /// Non-nil presents the bookmark sheet for this document (#2755).
    @State var bookmarkPickerDocument: Document?

    @Environment(AppState.self) var appState
    @Environment(LibraryManager.self) var libraryManager
    @Environment(WindowState.self) var windowState
    /// Finder-style Open in New Tab / New Window opens a fresh window on the
    /// current library via the Safari new-window path (#1685).
    @Environment(\.openWindow) var openWindow
    @Environment(WorkflowStreamService.self) var workflowStreamService
    @Environment(DocumentStore.self) var documentStore: DocumentStore
    @Environment(EntityService.self) var entityService
    @Environment(ArtifactService.self) var artifactService
    @Environment(WorkflowExecutionObserver.self) var executionObserver
    @Environment(KGFocusState.self) var kgFocusState
    /// The window's ⌘Z stack, for the answers to proposed documents (`finddocs.review.items`).
    @Environment(WindowSteps.self) var windowSteps: WindowSteps?
    /// A split's SECOND library pane must not write the shared
    /// focusedSceneValue keys — two live writers of the same key is the
    /// "FocusedValue update tried to update multiple times per frame" fault
    /// that recursed scene invalidation at launch (2026-08-12).
    @Environment(\.isSecondarySplitPane) var isSecondarySplitPane
    let featureManager = FeatureManager.shared
    @State var workflowRunProviderCache = WorkflowRunProviderCache.shared

    // Column visibility for Table view, kept per pane (#5280; was per window, shared by two panes)
    @PaneStorage("column_name") var showName = true
    @PaneStorage("column_progress") var showProgress = true
    @PaneStorage("column_output") var showOutput = true
    @PaneStorage("column_fileType") var showFileType = true
    @PaneStorage("column_path") var showPath = false
    @PaneStorage("column_createdDate") var showCreatedDate = true
    @PaneStorage("column_modifiedDate") var showModifiedDate = false
    @PaneStorage("column_size") var showSize = false
    @PaneStorage("column_artifacts") var showArtifacts = false  // #519: hidden by default

    // Per-entity-type visibility flags for the list-view lozenge rows.
    // Now driven by the same @AppStorage CSV used by the KG ontology
    // browser + document-inspector KG tab so toggling People in any
    // surface affects all of them. The CSV stores HIDDEN EntityType
    // raw values ("person", "location", "organization", "event",
    // "concept", "other"); empty CSV = show everything. (#887)
    // Kept per pane (#5280, ruled 2026-10-01); a change also writes the shared value the
    // Inspector and the ontology browser read, so they follow the last change made.
    @PaneStorage("inspector.kg.hiddenKinds") var hiddenKindsCSV: String = ""

    // "dates" doesn't have a KnowledgeEntity counterpart (dates are
    // surfaced via the timeline tool, not as KG entities) so the dates
    // lozenge stays on a Library-only flag, kept per pane (#5280).
    @PaneStorage("list_show_dates") var showDatesEntities = true

    /// Mac-native column customization for the table view (right-click on
    /// any column header → show/hide menu, drag to reorder, drag-resize).
    /// Backed by SwiftUI's TableColumnCustomization API, remembered APP-WIDE
    /// (#6540; was per window, #519/#4160): every folder, Table pane and window,
    /// across relaunch, through the one `LibraryTableColumns` store.
    var tableColumnCustomization: Binding<TableColumnCustomization<LibraryOutlineNode>> {
        LibraryTableColumns.shared.binding
    }

    /// Drives the expandable outline Table (#2258). Lazily created on
    /// first appear (needs the library's entity service from the
    /// environment); caches per-document rollup counts so collapsed rows
    /// can show "12 entities, 3 notes" without fetching the children.
    @State var outlineModel: LibraryOutlineModel?
    /// Disclosure expansion state for the outline Table, keyed by node id
    /// (document id). Expanding a document triggers its rollup fetch.
    @State var outlineExpanded: Set<String> = []
    /// Compact width (iPhone) drops the macOS/iPadOS `DisclosureTableRow`
    /// outline for a plain document list — `Table` disclosure is a
    /// regular-width affordance.
    @Environment(\.horizontalSizeClass) var horizontalSizeClass

    @State var entities: [Components.Schemas.KnowledgeEntity] = []
    // Canvas/spatial selection is NOT separate state: it is `selection`,
    // translated through `canvasSelectedNodeIds` (#4192, widened by #4409).
    @State var cachedLibraryProjection = SpatialLibraryProjection(nodes: [], links: [])
    @State var cachedLibraryFaces: [String: CanvasCardFace] = [:]
    /// Bumped when the bar's Sort is used on the Canvas or the Space: the board arranges itself once.
    @State var canvasSortArrangeToken = 0

    @State var isLoadingEntities = false
    @State var entityLoadErrorMessage: String?

    /// The one place `handleFileImport` reports an import that did not fully
    /// land (#3276). `errorMessage` above is a `let` supplied by the parent, so
    /// this path had nowhere to write and settled for a log line — which is how
    /// "imported 7 of 10" looked identical to "imported 10". Not `private`:
    /// `handleFileImport` lives in the LibraryView+BottomActionBar.swift
    /// extension, a different file.
    @State var importErrorMessage: String?

    // ponytail: recompute inputs — documents, entities, searchText, sortOrder, sortFieldRaw, sortAscending, folderId
    // Not `private`: recomputeFiltered() lives in the LibraryView+FilterAndBatch.swift
    // extension (a different file), so these must be at least internal to be visible there.
    @State var filteredDocuments: [Document] = []
    @State var filteredEntities: [Components.Schemas.KnowledgeEntity] = []
    /// Stable key for .onChange in iconsView — updated inside recomputeFiltered()
    /// to reset thumbnail prefetch state when the visible document set changes. A
    /// hash of the ids (Int), not a joined String of every id (#3870).
    @State var thumbnailPrefetchKey: Int = 0
    /// id → index in `filteredDocuments`, rebuilt in recomputeFiltered() so
    /// prefetch scheduling is an O(1) lookup, not an O(n) firstIndex per cell (#3870).
    @State var documentIndexById: [String: Int] = [:]
    /// Prefetch bookkeeping, by REFERENCE (2026-09-02). These were three
    /// `@State` properties written from every row's `.onAppear`, so scrolling
    /// down invalidated the whole library body once per appearing row — see
    /// `ThumbnailPrefetchLedger` for the full account and why scrolling UP
    /// stayed smooth.
    @State var thumbnailPrefetch = ThumbnailPrefetchLedger()

    // Delete confirmation state
    @State var showDeleteConfirmation = false
    @State var documentsToDelete: [Document] = []
    // #4198: delete acts on document rows and states what it skips; a
    // child-only selection presents the same dialog as a plain notice
    // instead of a silent no-op.
    @State var deleteSkippedNote: String?

    // Inline rename state
    @State var renamingDocumentId: String?
    @State var editingName: String = ""

    // Miller columns (#4160 step 4): the folder-ID chain below the browsed
    // root (ids, never Document snapshots — every segment resolves through
    // the live children cache each render and truncates when one dies), the
    // active column depth, and the per-folder children cache the column
    // stack's .task fills through DocumentStore.children(of:).
    @State var columnsPath: [String] = []
    @State var columnsActiveDepth: Int = 0
    @State var columnsChildren: [String: [Document]] = [:]

    // Type-to-select state
    @State var typeSelectBuffer: String = ""
    @State var typeSelectTask: Task<Void, Never>?

    // Keyboard scroll target for list view (set by arrow key nav, consumed by ScrollViewReader)
    // listScrollTarget = minimal scroll (anchor: nil) — used by arrow keys so we
    //   don't recenter on every keypress when the new item is already on-screen (#769).
    // listScrollCenterTarget = forced center scroll — used by double-click and other
    //   layout-changing actions where the user genuinely wants the item centered.
    @State var listScrollTarget: String?
    @State var listScrollCenterTarget: String?

    // Selection anchor for Shift+click range select
    @State var selectionAnchor: String?
    // Keyboard cursor (#4160): the row arrow-nav last landed on. The old code
    // used `selection.first` — Set hash order — so after a multi-select the
    // arrows resumed from, Return opened, and the list scrolled to an
    // arbitrary row.
    @State var selectionCursor: String?
    // Space → Quick Look temp-file URL (#4160); non-nil presents the panel.
    @State var quickLookURL: URL?

    // WHAT the library is browsing — documents, or the KG nodes (claims/entities)
    // that also live in a folder (the node-model IA). Orthogonal to displayMode.
    // Phase 1 lands `.claims` in the table.
    //
    // #4884: this is now ONLY the fallback for a Library leaf that has no pane
    // SLOT — concretely, the compact iPhone reader stack's leaf
    // (`compactLibraryReaderStack`, `ContentView+CompactReader.swift`), which
    // renders `LibraryView` outside the pane tree entirely (no `.leaf`, no
    // slot id, nothing for `\.paneContentKindSwitcher` to attach to). DO NOT
    // DELETE as dead — every OTHER Library leaf (reached through the pane
    // tree) is driven by `\.paneContentKind`/`\.paneContentKindSwitcher`
    // instead (`effectiveContentKind`, `LibraryView+MiniToolbar.swift`'s
    // `contentKindBinding`). `nil` = never explicitly touched, follow the
    // window; once set (INCLUDING to `.documents`) it is sticky, same
    // semantics as the pane-tree path (the maintainer's "Library panes are
    // not linked" ruling).
    @State var libraryContentKind: LibraryContentKind?
    /// The workspace/chip-set EXPLICIT kind for THIS library pane, when it has
    /// one (#4884) — see the doc comment on `libraryContentKind` above.
    /// Internal, not private: read from `LibraryView+ContentBranches.swift`'s
    /// `effectiveContentKind` — `private` is file-scoped.
    @Environment(\.paneContentKind) var paneContentKind: LibraryContentKind?
    /// Present only when this pane is hosted in a switchable slot (#4884) —
    /// the content-kind chip writes through this when non-nil, else through
    /// the local `libraryContentKind` fallback above. Internal, not private:
    /// read from `LibraryView+MiniToolbar.swift`'s `contentKindBinding`.
    @Environment(\.paneContentKindSwitcher) var paneContentKindSwitcher: PaneContentKindSwitcher?

    // Grid column count for arrow key navigation (updated by GeometryReader in iconsView)
    @State var gridColumnCount: Int = 4
    /// True while the Icon view is a one-row filmstrip (a short pane): Up and Down then step one tile, not a row of columns
    /// (`source.items.icon-filmstrip-when-short`, #6086). Set from the pane's height by `iconsView`.
    @State var gridIsFilmstrip = false

    // Zoom scale for the icon view (persisted per-app)
    @AppStorage("library.iconViewScale") var iconViewScale: Double = 1.0
    // Captures iconViewScale at the start of a pinch so the gesture's
    // multiplier multiplies against the gesture-start size, not the
    // continuously-updating scale (which would compound exponentially).
    @State var pinchBaseScale: Double = 1.0
    /// The scale while a pinch is IN FLIGHT, nil otherwise. Live layout reads
    /// this; `iconViewScale` (@AppStorage) is written ONCE when the gesture
    /// ends. Writing UserDefaults on every magnification tick was half the
    /// pinch jank (Daniel, 2026-08-29: "feels sluggish") — the other half is
    /// the per-tick cell identity change, damped by the coarser live step.
    @State var liveIconScale: Double?

    // Degraded fallback only: live activity/change-stream signals now trigger
    // the surgical pending-status refresh immediately (#3200). Keep the timer
    // only while live updates are paused/unavailable.
    // STATIC (O4, 2026-08-09): a stored `let` on a View struct re-created —
    // and .autoconnect() re-subscribed — a new publisher on EVERY LibraryView
    // init. One shared publisher serves every instance; the per-view guard
    // below still suppresses the work.

    /// Reentrancy gate for the sort chain (O1/O2, 2026-08-09): a header click
    /// used to run syncServerListingSort + recomputeFiltered THREE times —
    /// sortOrder's handler writes sortFieldRaw/sortAscending, whose handlers
    /// each re-ran the same sync. Writers that already sync set this flag so
    /// the field handlers know the work is covered.
    @State var isApplyingSortChange = false

    /// Rubber-band sweep state (icon mode, 2026-08-09) — an @Observable box
    /// so per-tick rect mutation re-renders only the overlay, never the
    /// grid; see MarqueeModel. Frames stay @State (they change on layout,
    /// not per tick).
    @State var marqueeModel = MarqueeModel()
}
