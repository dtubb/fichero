import Observation
import SwiftUI

enum SidebarBrowserDestination: String, Hashable {
    case activity
    case workflows
    case batches
    case entities
    /// The library-wide claims table (P4) — the peer of `.entities`.
    case claims
    case comparison
}

/// A knowledge-graph collection shown at LIBRARY level — the two peer node kinds
/// (entities, claims) that flow through the same library table as documents.
enum KnowledgeCollectionKind: String, Hashable, CaseIterable {
    case entities
    case claims
}

enum SidebarDestination: Hashable {
    case document(String)
    case search(String)
    case chat(String)
    case workflow(String)
    case chain(String)
    case schedule(String)
    case trigger(String)
    case batch(String)
    case run(String)
    /// A model-comparison history row ("comparison:<id>", #4335). Routes to the
    /// comparison detail surface like `browser(.comparison)` does for the empty
    /// state — without this case the row id fell through to the `.document`
    /// fallback ("doc:comparison:…") and clicking it routed to nothing.
    case comparisonItem(String)
    case structure(documentId: String, nodeId: String)
    /// A virtual section folder (saved-search / chat / workflow). The payload is
    /// the folder item's id minus the "folder:" prefix, i.e. "<path>:<Category>",
    /// so `serializedID` round-trips back to the sidebar item's id and
    /// `findItemById` can resolve it (#11).
    case folder(String)
    case browser(SidebarBrowserDestination)
    case library(UUID)
    /// A library's knowledge-graph collection (P4, per-library): its own Entities
    /// or Claims table, scoped to `libraryId`. Distinct per library so each
    /// library's rows carry their own selection identity and open THAT library's
    /// library-wide table.
    case knowledgeCollection(KnowledgeCollectionKind, libraryId: UUID)
    /// A model Fichero trained, inside a project's Models node (#5439,
    /// `source.model.node-in-sidebar`). Carries `libraryId` so each project's row has its own
    /// selection identity, like the knowledge rows.
    case trainedModel(String, libraryId: UUID)
    /// A project's Trash (#2077, #5243, `safety.trash.a-place-in-the-sidebar`): the row at the end of
    /// each project's section. Carries `libraryId` so each project's Trash is its own row.
    case trash(libraryId: UUID)

    /// One prefix → constructor per case. Table-driven so adding a node kind
    /// (e.g. "comparison:", #4335) is one row, not another branch in an
    /// if-chain the complexity gate rejects. NOTE the "folder:" row: virtual
    /// folder rows use id "folder:<path>:<Category>"; without it the id fell
    /// through to the `.document(id)` fallback in `SidebarItem.destination`,
    /// so `serializedID` re-prefixed it to "doc:folder:…" and `findItemById`
    /// never matched — clicking a workflow (or search/chat) folder routed to
    /// nothing (#11).
    private static let prefixedCases: [(String, @Sendable (String) -> SidebarDestination?)] = [
        ("doc:", { .document($0) }),
        ("search:", { .search($0) }),
        ("chat:", { .chat($0) }),
        ("workflow:", { .workflow($0) }),
        ("chain:", { .chain($0) }),
        ("schedule:", { .schedule($0) }),
        ("trigger:", { .trigger($0) }),
        ("batch:", { .batch($0) }),
        ("run:", { .run($0) }),
        ("comparison:", { .comparisonItem($0) }),
        ("structure:", { payload in
            let parts = payload.split(separator: ":", maxSplits: 1).map(String.init)
            guard parts.count == 2 else { return nil }
            return .structure(documentId: parts[0], nodeId: parts[1])
        }),
        ("folder:", { .folder($0) }),
        ("library:", { id in UUID(uuidString: id).map { .library($0) } }),
        ("kg-entities:", { id in UUID(uuidString: id).map { .knowledgeCollection(.entities, libraryId: $0) } }),
        ("kg-claims:", { id in UUID(uuidString: id).map { .knowledgeCollection(.claims, libraryId: $0) } }),
        ("trash:", { id in UUID(uuidString: id).map { .trash(libraryId: $0) } }),
        // "trained-model:<library uuid>:<model id>"; a model id may hold "/" (fichero-trained/<name>).
        ("trained-model:", { payload in
            let parts = payload.split(separator: ":", maxSplits: 1).map(String.init)
            guard parts.count == 2, let libraryId = UUID(uuidString: parts[0]) else { return nil }
            return .trainedModel(parts[1], libraryId: libraryId)
        })
    ]

    private static let browserCases: [String: SidebarBrowserDestination] = [
        "activity-browser": .activity,
        "workflows-browser": .workflows,
        "batches-browser": .batches,
        "entities-browser": .entities,
        "claims-browser": .claims,
        "comparison-browser": .comparison
    ]

    init?(serializedID: String) {
        if let browser = Self.browserCases[serializedID] {
            self = .browser(browser)
            return
        }
        for (prefix, make) in Self.prefixedCases {
            guard let payload = serializedID.stripPrefix(prefix) else { continue }
            guard let destination = make(payload) else { return nil }
            self = destination
            return
        }
        return nil
    }

    var serializedID: String {
        switch self {
        case .document(let id): return "doc:\(id)"
        case .search(let id): return "search:\(id)"
        case .chat(let id): return "chat:\(id)"
        case .workflow(let id): return "workflow:\(id)"
        case .chain(let id): return "chain:\(id)"
        case .schedule(let id): return "schedule:\(id)"
        case .trigger(let id): return "trigger:\(id)"
        case .batch(let id): return "batch:\(id)"
        case .run(let id): return "run:\(id)"
        case .comparisonItem(let id): return "comparison:\(id)"
        case .structure(let documentId, let nodeId): return "structure:\(documentId):\(nodeId)"
        case .folder(let id): return "folder:\(id)"
        case .browser(.activity): return "activity-browser"
        case .browser(.workflows): return "workflows-browser"
        case .browser(.batches): return "batches-browser"
        case .browser(.entities): return "entities-browser"
        case .browser(.claims): return "claims-browser"
        case .browser(.comparison): return "comparison-browser"
        case .library(let id): return "library:\(id.uuidString)"
        case .knowledgeCollection(.entities, let libraryId): return "kg-entities:\(libraryId.uuidString)"
        case .knowledgeCollection(.claims, let libraryId): return "kg-claims:\(libraryId.uuidString)"
        case .trainedModel(let modelId, let libraryId): return "trained-model:\(libraryId.uuidString):\(modelId)"
        case .trash(let libraryId): return "trash:\(libraryId.uuidString)"
        }
    }

    /// The knowledge-graph collection a serialized id names, if any — recognizing
    /// BOTH the per-library ids ("kg-entities:<uuid>"/"kg-claims:<uuid>", P4
    /// per-library) and the legacy global sentinels ("entities-browser"/
    /// "claims-browser"). The one place ContentView and the outline-fetch guard
    /// agree on "is this a KG collection, not a document?".
    static func knowledgeCollectionKind(forSerializedID id: String) -> KnowledgeCollectionKind? {
        if id.hasPrefix("kg-entities:") || id == "entities-browser" { return .entities }
        if id.hasPrefix("kg-claims:") || id == "claims-browser" { return .claims }
        return nil
    }

    /// Whether a serialized id names a KG collection (so it is NOT a document to
    /// outline / fetch).
    static func isKnowledgeCollectionId(_ id: String) -> Bool {
        knowledgeCollectionKind(forSerializedID: id) != nil
    }

    /// The project whose Trash a serialized id names, if it names one ("trash:<uuid>").
    static func trashLibraryId(forSerializedID id: String?) -> UUID? {
        guard case .trash(let libraryId)? = id.flatMap(SidebarDestination.init(serializedID:)) else { return nil }
        return libraryId
    }
}

private extension String {
    func stripPrefix(_ prefix: String) -> String? {
        hasPrefix(prefix) ? String(dropFirst(prefix.count)) : nil
    }
}

/// Manages rename state for sidebar items.
/// Use @State in parent view, pass as @Bindable to children.
@MainActor
@Observable
class RenameStateManager {
    var renamingItemId: String?
    var editingName: String = ""

    func startRename(itemId: String, currentName: String) {
        renamingItemId = itemId
        editingName = currentName
    }

    func cancelRename() {
        renamingItemId = nil
        editingName = ""
    }
}

/// Manages delete confirmation state for sidebar items.
/// Use @State in parent view, pass as @Bindable to children.
@MainActor
@Observable
class DeleteStateManager {
    var showingDeleteConfirmation = false
    var showingDeleteError = false
    /// The items pending deletion. One element for a single-row delete, several
    /// for a multi-selection batch delete. `itemToDelete` stays as the
    /// single-item convenience (nil for a batch) so existing single-delete
    /// callers/messages keep working.
    var itemsToDelete: [SidebarItem] = []
    var itemToDelete: SidebarItem? { itemsToDelete.count == 1 ? itemsToDelete.first : nil }
    var deleteErrorMessage = ""
    /// The row the APP selected after a delete (next sibling, previous, else the parent), not one the person chose:
    /// no delete gesture acts on it until a fresh click selects something (`delete.after-delete-selection-is-never-a-delete-target`,
    /// #6175: the parent folder was deleted by the next Backspace).
    var inheritedSelectionId: String?

    func showDeleteConfirmation(for item: SidebarItem) {
        showDeleteConfirmation(for: [item])
    }

    func showDeleteConfirmation(for items: [SidebarItem]) {
        guard !items.isEmpty else { return }
        itemsToDelete = items
        showingDeleteConfirmation = true
    }

    func cancelDelete() {
        showingDeleteConfirmation = false
        showingDeleteError = false
        itemsToDelete = []
        deleteErrorMessage = ""
    }

    func showError(message: String) {
        deleteErrorMessage = message
        showingDeleteError = true
        showingDeleteConfirmation = false
    }
}

/// The single node that drives the detail pane, derived from the multi-row
/// highlight set. A one-row selection routes to that row; an empty selection
/// clears; a multi-row (batch) selection keeps the previous primary so the
/// detail view doesn't thrash while the user builds up a selection — UNLESS
/// that previous primary was just removed from the set, in which case it falls
/// back to a remaining member (never routes to an unhighlighted row).
func sidebarPrimaryDestination(
    for selection: Set<SidebarDestination>,
    previous: SidebarDestination?
) -> SidebarDestination? {
    switch selection.count {
    case 0: return nil
    case 1: return selection.first
    default:
        // Batch selection: keep the primary stable if it's still selected;
        // otherwise pick any remaining member so the detail matches a
        // highlighted row (Set.first is fine — any selected row is valid).
        if let previous, selection.contains(previous) { return previous }
        return selection.first
    }
}

/// Collapse a multi-row selection back to a single anchor — used by Escape
/// (and any plain-click path). A nil primary clears the selection entirely.
func sidebarCollapsedSelection(primary: SidebarDestination?) -> Set<SidebarDestination> {
    guard let primary else { return [] }
    return [primary]
}

/// Shared live selection for the sidebar tree.
/// Keep this as the single runtime source of truth so the List selection,
/// row taps, and content routing all observe the same value.
@MainActor
@Observable
class SidebarSelectionState {
    /// Rows highlighted in the sidebar. Bound to `List(selection:)` so macOS
    /// gives shift-click contiguous range, cmd-click toggle, and shift+arrow
    /// extend natively — the priority multi-select feature. Kept in sync with
    /// `selectedDestination` (the routed primary) so single-selection consumers
    /// are unaffected.
    var selectedDestinations: Set<SidebarDestination> = []

    /// The single node that drives the detail pane. Existing navigation,
    /// persistence, and creation code read/write this (via `selectedItemId`)
    /// unchanged; the multi-row highlight set is kept in sync at the two write
    /// seams — this `selectedItemId` setter (programmatic single-selection) and
    /// the `List(selection:)` binding in `SidebarView.unifiedContent` (native
    /// mouse/keyboard multi-select). Deliberately a plain stored property (no
    /// `didSet`): the List binding legitimately holds `selectedDestinations`
    /// different from `[selectedDestination]` during a batch selection, so a
    /// didSet that force-synced them would clobber the multi-row set.
    var selectedDestination: SidebarDestination?

    /// How long a click's routing waits after its highlight (`routeAfterHighlight`). A timer, not a
    /// plain main-queue block: a block queued while AppKit handles the click can run before that
    /// turn's drawing commit, while a timer fires only after the run loop has drawn and slept.
    /// Longer than one 60 Hz frame (16.7 ms), so the highlight's frame has been committed by then.
    nonisolated static let routingDelay: TimeInterval = 0.02

    /// The latest click's routing; an older one that is still waiting does nothing.
    @ObservationIgnored private var routingToken = 0
    /// When the app last chose a row itself (`selectedItemId`'s setter): a List that cannot render that row yet drops it
    /// at once, and that drop is not the person's deselect (`sidebar.deselect-always-works`).
    @ObservationIgnored private(set) var programmaticSelectionAt: Date = .distantPast

    /// A click's highlight first, its routing after (#4228, `sidebar.selection.highlight-first`).
    /// The caller has already written `selectedDestinations`, which is all the List needs to draw
    /// the highlight; writing `selectedDestination` here sets off the routing (the view mode, the
    /// detail document, the folder load), which re-renders most of the window. Deferring it lets
    /// the highlight reach the screen first. Only the latest click routes.
    func routeAfterHighlight(_ primary: SidebarDestination?) {
        routingToken &+= 1
        let token = routingToken
        Self.afterHighlight { [weak self] in
            guard let self, self.routingToken == token else { return }
            InteractionProfile.lap(.selectionCommit, "highlight")
            if self.selectedDestination != primary { self.selectedDestination = primary }
        }
    }

    /// Runs `work` after the highlight's frame is drawn (`routingDelay`): the one scheduling seam for every
    /// click's follow-up, sidebar or Library pane.
    static func afterHighlight(_ work: @escaping @MainActor () -> Void) {
        DispatchQueue.main.asyncAfter(deadline: .now() + routingDelay) {
            MainActor.assumeIsolated(work)
        }
    }

    /// Whether the event being handled is a pointer click, as opposed to a key press or a programmatic write.
    @MainActor static var currentEventIsPointerClick: Bool {
        #if os(macOS)
        switch NSApp.currentEvent?.type {
        case .leftMouseDown, .leftMouseUp, .rightMouseDown, .rightMouseUp, .otherMouseDown, .otherMouseUp: return true
        default: return false
        }
        #else
        return false
        #endif
    }

    var selectedItemId: String? {
        get { selectedDestination?.serializedID }
        set {
            let dest = newValue.flatMap(SidebarDestination.init(serializedID:))
            routingToken &+= 1  // a programmatic selection overrides any click still waiting to route
            programmaticSelectionAt = Date()
            selectedDestination = dest
            // Programmatic single-selection (or clear) drives the highlight to
            // match: exactly this row, or nothing.
            selectedDestinations = sidebarCollapsedSelection(primary: dest)
        }
    }

    /// A click on a project (library) row (#5422). The row sits outside `List(selection:)`
    /// (#160), so its tap is the one writer of both halves: the highlight and the routed primary.
    func selectProject(_ libraryId: UUID) {
        let destination = SidebarDestination.library(libraryId)
        programmaticSelectionAt = Date()
        selectedDestinations = sidebarCollapsedSelection(primary: destination)  // the highlight, at once
        routeAfterHighlight(destination)  // the routing, after the highlight is drawn
        revealGeneration &+= 1  // choosing the row that is already selected writes nothing, yet still goes in (#5964)
    }

    /// Bumped on every project choice: the window moves a compact (iPhone) split view to its content column on it
    /// (`ContentView.decoratedNavigationSplitColumn`, `m2p.ios.sidebar-to-library`).
    private(set) var revealGeneration = 0

    /// Bumped when a breadcrumb opens the node that is ALREADY the sidebar's whole selection
    /// (#5633). Selecting it again writes nothing, so neither `.onChange` a click runs would
    /// fire; the window re-runs those same handlers on this instead (`SidebarView.reopenCurrentSelection`,
    /// `ContentView.decoratedNavigationSplitColumn`).
    private(set) var reopenGeneration = 0

    /// Whether opening `destination` needs a reopen rather than a selection write: true, and
    /// `reopenGeneration` bumped, when it already is the one selected row.
    func reopenIfSelected(_ destination: SidebarDestination) -> Bool {
        guard selectedDestination == destination, selectedDestinations == [destination] else { return false }
        reopenGeneration &+= 1
        return true
    }
}
