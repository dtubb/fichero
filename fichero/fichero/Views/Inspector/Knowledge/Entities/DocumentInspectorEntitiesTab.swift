import FicheroAPIClient
import OSLog
import SwiftUI
import UniformTypeIdentifiers

// MARK: - Document Entities Tab

// `internal` (was `private`): the tab's helpers/actions were split across
// `DocumentInspectorEntitiesTab+*.swift` extension files, which cannot see a
// file-`private` global.
let inspectorEntitiesLogger = Logger(
    subsystem: "app.fichero.fichero",
    category: "DocumentInspectorEntitiesTab"
)

struct DocumentInspectorEntitiesTab: View {
    // NOTE: The stored properties below are `internal` (not `private`). This
    // view's helpers and actions live in `DocumentInspectorEntitiesTab+*.swift`
    // extension files, and a same-type extension in a *different* file cannot
    // reference a `private` member — so every stored member touched by a moved
    // helper is `internal`.
    let document: Document
    let documentId: String
    var selectedEntityId: String?
    var onEntitySelect: ((String) -> Void)?

    /// The single endpoint accessor for this document's entities (#1885). The
    /// view no longer owns a fetched copy or calls the services directly — it
    /// observes the store and routes mutations through its named actions; the
    /// store (and, once it emits, the change-stream) republishes the list.
    @Environment(EntityStore.self) var entityStore
    @Environment(EntityService.self) var entityService
    /// Per-window entity-search bus (#3437).
    @Environment(EntitySearchState.self) var entitySearchState: EntitySearchState?
    /// Cross-view KG focus — drives "Show in Graph" (#3452).
    @Environment(KGFocusState.self) var kgFocusState
    /// Document tree — supplies a folder's children for aggregation (#3450).
    @Environment(DocumentStore.self) var documentStore
    /// The window's step stack: a merge is one undoable step in this window (#5658); declared after the pinned reads
    /// above so the #4703 allowlist's line pins stay true.
    @Environment(WindowSteps.self) var windowSteps: WindowSteps?
    @Environment(LibraryManager.self) var libraryManager: LibraryManager?
    /// Shared with the KG tab: aggregate across a folder's children when on.
    @AppStorage("inspector.scope.includeChildren") var includeChildren = false

    @State var entitySelection: Set<String> = []
    @State var isApplyingBulkAction = false
    @State var pendingMergePlan: InspectorEntityBulkSelection.MergePlan?
    @State var pendingReclassifyPlan: PendingEntityReclassifyPlan?
    @State var pendingDeleteConfirmation: PendingEntityDeleteConfirmation?
    @State var actionMessage: String?
    /// Presents the user-driven reconciliation scope picker + merge (#3318).
    @State var showReconcile = false
    /// Presents the statement review queue (#4828), dev tier.
    @State var showStatementQueue = false
    /// Presents the same-person pair review (#5340), dev tier.
    @State var showSamePersonPairs = false
    /// Presents the graph search (#4604), dev tier.
    @State var showGraphSearch = false
    @State var dropTargetEntityId: String?
    /// In-place rename state — the id of the entity whose name is being
    /// edited inline, plus the draft text. (#1865)
    @State var renamingEntityId: String?
    @State var renameDraft = ""
    @FocusState var renameFieldFocused: Bool
    @AppStorage("inspector.entities.hiddenKinds") var hiddenKindsCSV: String = ""

    // ponytail: recompute inputs — scopedEntities, hiddenKindsCSV
    @State var grouped: [(EntityKind, [Components.Schemas.KnowledgeEntity])] = []
    /// ⇧-range anchor for the row click grammar (#4607) — SelectionGrammar
    /// owns the semantics, same as library and sidebar.
    @State var entitySelectionAnchor: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            // Top of the tab is just content — the count, filter, refresh, and
            // selection actions all live in the bottom mini-toolbar (#3461).
            if let actionMessage {
                Text(actionMessage)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .padding(.horizontal)
            }

            // STALE-WHILE-REVALIDATE (user, 2026-08-20: "the inspector
            // reloads every second or two and flashes — can't they just come
            // in as they're added?"): a running SVO/entity workflow emits a
            // change event per write, and every debounced reload used to
            // swap the WHOLE list for a spinner and back. The list now stays
            // mounted through refreshes — new rows splice in via List
            // diffing, selection and scroll survive — and the spinner shows
            // only when there is nothing to show yet.
            if isScopedLoading && scopedEntities.isEmpty {
                ProgressView()
                    .padding(.vertical, 8)
                    .padding(.horizontal)
            } else if let loadError = scopedLoadError, scopedEntities.isEmpty {
                Label(loadError, systemImage: "exclamationmark.triangle")
                    .font(.caption)
                    .foregroundStyle(.orange)
                    .padding(.horizontal)
            } else if scopedEntities.isEmpty {
                Text("No entities for this document yet.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .padding(.horizontal)
            } else if grouped.isEmpty {
                emptyVisibleGroupsState
            } else {
                VStack(spacing: 0) {
                    InspectorListDetailSplit {
                        List(selection: $entitySelection) {
                            ForEach(grouped, id: \.0) { kind, items in
                                entityKindSection(kind: kind, entities: items)
                            }
                        }
                        .listStyle(.inset)
                    } detail: {
                        entityDetailPane
                    }
                    Divider()
                    entitiesMiniToolbar
                        .padding(.horizontal, 8)
                        .padding(.vertical, 6)
                }
            }
        }
        .padding(.top)
        // The store owns fetching; the view just scopes it to this document
        // (or the folder's aggregated children when the scope toggle is on).
        .task(id: "\(documentId)-\(includeChildren)") { await loadScopedEntities() }
        .sheet(isPresented: $showReconcile) {
            EntityReconciliationSheet(documentId: documentId)
        }
        .sheet(isPresented: $showStatementQueue) {
            StatementReviewQueueSheet(
                entityService: entityService,
                actions: libraryManager?.library(owningService: entityService)?.actionsService
            )
        }
        .sheet(isPresented: $showSamePersonPairs) {
            SamePersonPairsSheet(
                entityService: entityService,
                actions: libraryManager?.library(owningService: entityService)?.actionsService
            )
        }
        .sheet(isPresented: $showGraphSearch) {
            GraphSearchSheet(entityService: entityService)
        }
        .onAppear { recomputeGrouped() }
        // Fingerprint, not the array: `.onChange(of: scopedEntities)` deep-
        // compared every generated struct (metadata dicts, per-page source
        // lists) on the main thread each observation cycle — an 8s stall on a
        // 2,600-entity Marshall folder (stall.txt 2026-08-19). The fingerprint
        // hashes (id, updatedAt) in O(n) and skips regroup + List rediff when
        // a change-stream reload returns unchanged content.
        .onChange(of: scopedEntitiesFingerprint) { _, _ in
            recomputeGrouped()
            syncSelectionToLoadedEntities()
        }
        .onChange(of: entitySelection) { _, _ in
            routeSelectionToInspector()
        }
        .onChange(of: selectedEntityId, initial: true) { _, _ in
            syncSelectionToFocusedEntity()
        }
        .onChange(of: hiddenKindsCSV) { _, _ in recomputeGrouped() }
        // ⌘A over THIS list when the inspector has focus (Daniel, 2026-08-23:
        // one chord, one owner, acting on the focused surface). Published, not
        // handled locally: `SelectAllButton` owns the chord and asks who has
        // focus — a private handler here would be the canvas's mistake again.
        // Through SelectionGrammar so ⌘A leaves a usable anchor behind, the
        // same rule the library follows (#4377).
        .focusedSceneValue(
            \.inspectorSelectAll,
            FocusedLibraryAction(
                isEnabled: !orderedEntities.isEmpty,
                run: {
                    let all = SelectionGrammar.selectAll(
                        in: orderedEntities.map(\.stableInspectorId)
                    )
                    entitySelection = all.selection
                    entitySelectionAnchor = all.anchor
                }
            )
        )
        .alert(
            pendingMergePlan.map {
                "Merge \($0.entityCount) entities into \"\($0.survivorName)\"?"
            } ?? "Merge entities?",
            isPresented: Binding(
                get: { pendingMergePlan != nil },
                set: { if !$0 { pendingMergePlan = nil } }
            ),
            presenting: pendingMergePlan
        ) { plan in
            Button("Merge") {
                Task { await applyMerge(plan) }
            }
            Button("Cancel", role: .cancel) {
                pendingMergePlan = nil
            }
        } message: { plan in
            Text("This keeps \(plan.survivorName) as the canonical entity and folds the others into it.")
        }
        .alert(
            pendingReclassifyPlan?.title ?? "Change entity type?",
            isPresented: Binding(
                get: { pendingReclassifyPlan != nil },
                set: { if !$0 { pendingReclassifyPlan = nil } }
            ),
            presenting: pendingReclassifyPlan
        ) { plan in
            // spec: kg-tables, kg.tables.entity.retype [OK] — the reclassify
            // confirmation triggered by dragging an entity onto a different-kind
            // entity (see `handleEntityDrop` in +Actions.swift).
            Button("Change Type") {
                Task { await applyReclassify(plan) }
            }
            .accessibilityIdentifier("kg.entity.retype.confirm")
            Button("Cancel", role: .cancel) {
                pendingReclassifyPlan = nil
            }
        } message: { plan in
            Text(plan.message)
        }
        .alert(
            pendingDeleteConfirmation?.title ?? "Delete entity?",
            isPresented: Binding(
                get: { pendingDeleteConfirmation != nil },
                set: { if !$0 { pendingDeleteConfirmation = nil } }
            ),
            presenting: pendingDeleteConfirmation
        ) { pending in
            // spec: kg-tables, kg.tables.entity.delete [OK] — confirms the
            // delete requested via `kg.entity.menu.delete` (context menu) or
            // `kg.entity.delete` (mini-toolbar bulk delete).
            Button("Delete", role: .destructive) {
                Task { await applyDelete(pending) }
            }
            .accessibilityIdentifier("kg.entity.delete.confirm")
            Button("Cancel", role: .cancel) {
                pendingDeleteConfirmation = nil
            }
        } message: { pending in
            Text(pending.message)
        }
    }
}
