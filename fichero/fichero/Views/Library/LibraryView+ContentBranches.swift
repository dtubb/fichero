import Combine
import FicheroAPIClient
import OSLog
import SwiftUI

// MARK: - LibraryView content branches (file-length split, 2026-08-13)
//
// The engine-failure / loading / rows-or-empty branch stack `body` hosts.

private let libraryAccessGrantLogger = Logger(subsystem: "app.fichero.fichero", category: "LibraryAccessGrant")

extension LibraryView {
    @ViewBuilder
    var libraryContent: some View {
        // #4372: a failed engine is an error affordance, never a spinner. This
        // branch has to come FIRST, because `isAwaitingFirstLoad` is true
        // whenever no load has succeeded AND no load has failed — which is
        // exactly the shape of "the engine never answered, so nothing was ever
        // asked for". Without it the pane spins forever over a dead engine.
        if let engineFailure = engineFailureDetail {
            connectionErrorState(message: engineFailure)
        } else if isCollectionLoading || isAwaitingFirstLoad {
            loadingState
        } else {
            libraryFailureOrRows
        }
    }

    /// The failure branches, split out of `libraryContent` so no single
    /// `@ViewBuilder` body carries seven branches plus a nested switch.
    ///
    /// Purely a factoring: the chain order is unchanged, so the precedence
    /// (access denial → engine outage → generic error → rows) is exactly what
    /// it was. `LibraryWindow.body` has a documented type-check-timeout history
    /// in this codebase and #4372 added a branch to this chain, so it is
    /// bounded now rather than after a failed build.
    @ViewBuilder
    private var libraryFailureOrRows: some View {
        if appState.engine.phase == .starting {
            // FIRST LAUNCH, engine still booting (Daniel's screenshot,
            // 2026-08-10 5:57pm): the pane showed "No Access to Local /
            // You're not signed in" while the toolbar said "Starting
            // engine…" — a stale AccessError from the pre-boot probe
            // rendered as if the running engine had denied us. While the
            // engine is STARTING there is nothing to be signed in to; show
            // the calm truth, and the phase change re-evaluates this branch
            // the moment the engine is up.
            // "Starting engine…" alone read as a stall (Daniel, 2026-08-25:
            // "it's a server, and maybe say it might take a few moments") —
            // name what is actually happening and set the time expectation.
            let words = ConnectionPresentation.startingWords(
                ownership: ConnectionPresentation.EngineOwnership.current(), host: EngineConfig.host.host)
            VStack(spacing: 10) {
                ProgressView()
                    .controlSize(.small)
                Text(words.title)
                    .font(.callout)
                    .foregroundStyle(.secondary)
                Text(words.detail)
                    .font(.caption)
                    .foregroundStyle(.tertiary)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if !isShowingEntitiesCollection, let denial = documentStore.error as? AccessError {
            // Never a silent 403 / blank pane (F6): a denied library read lands on
            // the explicit access state — which library, why, who you are, and the
            // next action — instead of the generic "couldn't load" text.
            LibraryAccessDeniedView(
                libraryName: libraryReference?.displayName ?? "this project",
                error: denial,
                libraryPath: libraryReference?.url.path,
                identity: appState.identityStore,
                onRetry: { onRetry() },
                onSignIn: nil,
                onResetPin: { RemoteCertificatePinning.clearPersistedSPKIPin(hostString: EngineConfig.hostString) },
                onGrantAccess: grantAccessAction,
                onAllowFolder: DevLocalEngineLauncher.allowAction(for: libraryReference?.url, retry: { onRetry() })
            )
        } else if !isShowingEntitiesCollection, Self.isEngineOutage(documentStore.error) {
            connectionErrorState(message: engineUnreachableDetail)
        } else if let activeErrorMessage {
            errorState(message: activeErrorMessage)
        } else {
            libraryRowsOrEmptyState
        }
    }

    /// Grant Access… (#5198): choose the library, hand the engine the grant, load again. macOS only --
    /// on iOS a document picker is what grants, so the view falls back to Try Again.
    private var grantAccessAction: (@MainActor () async -> Void)? {
        #if os(macOS)
        guard let libraryURL = libraryReference?.url else { return nil }
        let retry = onRetry
        return {
            do {
                try await LibraryAccessGrant.live(retry: { retry() }).run(for: libraryURL)
            } catch {
                libraryAccessGrantLogger.error(
                    "Grant Access failed for \(libraryURL.path, privacy: .public): \(error.localizedDescription)"
                )
            }
        }
        #else
        return nil
        #endif
    }

    /// The final answer: rows, or the empty/placeholder state.
    @ViewBuilder
    private var libraryRowsOrEmptyState: some View {
        if effectiveContentKind == .claims {
            // Claims are nodes that flow through the library the way documents do
            // (the node-model IA, Phase 1): the folder's — or, when the sidebar's
            // Claims section drives it, the whole library's — claims as a sortable,
            // searchable table, each row a door to its source page.
            claimsContent
        } else if effectiveContentKind == .entities {
            // Entities, likewise — every one shown (duplicates + messy NER
            // included), curatable in place from the row (Phase 2 / P4).
            entitiesContent
        } else if isCollectionEmpty {
            // "Empty folder" and "contents not here yet" looked identical, so a
            // folder click or a drop showed "No Documents" and then relaid out
            // when the data landed (#4235). Show what is already in flight.
            let placeholder = emptyCollectionPlaceholder
            if placeholder == .empty, LibraryEmptyFolder.looksLikeAnEmptyFolder(emptyReason) {
                // An empty folder looks like an empty Finder window (2026-10-11): header, stripes, "0 items".
                emptyFolderView
            } else if placeholder == .empty {
                emptyState
            } else {
                contentPlaceholderState(placeholder)
            }
        } else {
            switch displayMode {
            case .icon:
                iconsView
            case .list:
                listView
            case .table:
                tableView
            case .columns:
                columnsView
            case .grid:
                datasetModeView(.grid)
            case .cards:
                datasetModeView(.cards)
            case .timeline:
                datasetModeView(.timeline)
            case .calendar:
                datasetModeView(.calendar)
            case .geoMap:
                datasetModeView(.map)
            case .words:
                wordsModeView
            case .canvas, .workspace:
                canvasModeView
            case .space:
                spaceModeView
            }
        }
    }

    /// "Live updates paused" pill (F7), shown only when this library's change
    /// stream has dropped. Reading `stream.liveUpdatesUnavailable` (a nested
    /// @Observable) makes the pill appear/disappear reactively.
    @ViewBuilder
    var liveUpdatesPausedInset: some View {
        if let ref = libraryReference {
            // Remote change delivery rides the activity stream (#3159/#2479), so
            // a 403 there means this device has no role on the library — a
            // terminal state with no reconnect (retrying can't mint access).
            if ref.changeStream.accessDenied || ref.activityStore.liveUpdatesAccessDenied {
                HStack {
                    Spacer(minLength: 0)
                    LiveUpdatesPausedPill(
                        message: "No access to live updates",
                        systemImage: "lock.slash",
                        onReconnect: nil
                    )
                    Spacer(minLength: 0)
                }
                .padding(.top, 8)
                .padding(.bottom, 4)
            } else if ref.changeStream.liveUpdatesUnavailable || ref.activityStore.liveUpdatesPaused {
                // Either the dedicated change stream (local) or the folded
                // activity stream (remote) dropped — say so instead of quietly
                // going stale, and offer a one-tap resubscribe of both.
                HStack {
                    Spacer(minLength: 0)
                    LiveUpdatesPausedPill(onReconnect: {
                        ref.changeStream.stop()
                        ref.changeStream.start()
                        ref.activityStore.reconnectLiveUpdates()
                    })
                    Spacer(minLength: 0)
                }
                .padding(.top, 8)
                .padding(.bottom, 4)
            }
        }
    }

    /// The content kind actually shown. #4884: an EXPLICIT per-pane kind (set
    /// via the chip — `paneContentKind` for a slotted pane, else the local
    /// `libraryContentKind` fallback) now WINS over the sidebar's collection
    /// unconditionally, including when the explicit choice is `.documents` —
    /// the maintainer's "Library panes are not linked" ruling: a pane the
    /// user has explicitly set stays what they set it to, even while the
    /// window's sidebar selects a different KG collection. A pane that has
    /// never had its chip touched keeps following the window exactly as
    /// before. One call to the pure decision function, directly testable.
    var effectiveContentKind: LibraryContentKind {
        Self.effectiveKind(
            paneKind: paneContentKind,
            localOverride: libraryContentKind,
            contentCollection: contentCollection,
            searchAutoSurfaceKind: searchAutoSurfaceKind
        )
    }

    /// The pure decision (#4884, spec panes.model.per-pane-scope-and-kind-unread):
    /// an explicit per-pane kind (from either source — `paneKind` for a slotted
    /// pane, `localOverride` for the compact-iPhone leaf that has no slot) wins
    /// outright; otherwise the window's sidebar collection decides, falling back
    /// to `.documents` (or a search auto-surface) when the sidebar shows plain
    /// documents. `nil`/`nil` (never touched) reproduces the exact pre-#4884
    /// behavior — this is what makes `BuiltInWorkspaceLayout.read` provably
    /// unchanged: its library leaf sets neither.
    /// #4902-class trap avoided up front: `LibraryView` is a View, so its
    /// static members are @MainActor by default — `nonisolated` here is
    /// load-bearing for `LibraryEffectiveContentKindTests` (a non-@MainActor
    /// Swift Testing suite) to call this directly. Pure over its parameters.
    nonisolated static func effectiveKind(
        paneKind: LibraryContentKind?,
        localOverride: LibraryContentKind?,
        contentCollection: LibraryContentCollection,
        searchAutoSurfaceKind: LibraryContentKind?
    ) -> LibraryContentKind {
        if let explicit = paneKind ?? localOverride { return explicit }
        switch contentCollection {
        case .entities: return .entities
        case .claims: return .claims
        case .documents: return searchAutoSurfaceKind ?? .documents
        }
    }

    /// A sidebar-driven KG collection is always LIBRARY-WIDE — its `folderId` is a
    /// KG-collection sentinel ("kg-entities:<uuid>"/"kg-claims:<uuid>", per-library),
    /// not a real folder to scope to.
    var isSidebarKGCollection: Bool { contentCollection != .documents }

    /// A search that matched CLAIMS or ENTITIES but no documents auto-surfaces
    /// those hits instead of the "No Matching Documents" empty state (Daniel:
    /// "if there's stuff to show, show it"). Claims win when both matched — the
    /// claims table filters by the query, so it shows the actual matches. Only in
    /// the ordinary documents collection; a sidebar KG section already picks the
    /// kind. Returns nil when there's nothing to auto-surface.
    var searchAutoSurfaceKind: LibraryContentKind? {
        guard contentCollection == .documents,
              let query = activeSearchQuery, !query.isEmpty,
              documents.isEmpty else { return nil }
        if searchHitCounts.claims > 0 { return .claims }
        if searchHitCounts.entities > 0 { return .entities }
        return nil
    }

    /// The KG tables run LIBRARY-WIDE when the sidebar drove them OR when a search
    /// auto-surfaced them (a search is library-wide, not folder-scoped).
    var isLibraryWideKG: Bool { isSidebarKGCollection || searchAutoSurfaceKind != nil }

    /// The claims table (node-model IA). Folder-scoped when the in-pane picker
    /// drove it; LIBRARY-WIDE when the sidebar's Claims section did (P4), each row
    /// a door to its source page through the shared claim cursor.
    @ViewBuilder
    var claimsContent: some View {
        if displayMode == .geoMap {
            // Map mode over Claims: this folder's statements, or the project's (#5037).
            KGScopeMapView(folderId: folderId, projectWide: isLibraryWideKG || folderId == nil)
                .padding(.leading, browserLeadingInset)
        } else if let service = scopedLibraryReference?.entityService {
            ClaimsLibraryContent(
                folderId: isLibraryWideKG ? nil : folderId,
                entityService: service,
                documents: documents,
                searchQuery: activeSearchQuery,
                selection: $selection,
                onVisibleIds: { claimsVisibleIds = $0 },
                filterText: $kgContentFilterText,
                filterType: $kgContentFilterType,
                addRequested: $kgContentAddRequested,
                onAvailableTypesChanged: { kgContentAvailableTypes = $0 }
            )
            .padding(.leading, browserLeadingInset)
        } else {
            emptyState
        }
    }

    /// The folder's entities as a library table (node-model IA, Phase 2). All
    /// of them, folder-scoped through the SAME server-recursive aggregated
    /// seam the Inspector uses (#4885) — the whole subtree, not just direct
    /// children; a single-row click focuses the entity and opens its detail,
    /// and the row context menu curates in place.
    @ViewBuilder
    var entitiesContent: some View {
        EntitiesLibraryContent(
            folderId: (isLibraryWideKG || folderId == nil) ? nil : folderId,
            documents: documents,
            searchQuery: activeSearchQuery,
            selection: $selection,
            onOpen: { openEntityFromLibrary($0) },
            onVisibleIds: { entitiesVisibleIds = $0 },
            filterText: $kgContentFilterText,
            filterType: $kgContentFilterType,
            addRequested: $kgContentAddRequested,
            onAvailableTypesChanged: { kgContentAvailableTypes = $0 }
        )
        .padding(.leading, browserLeadingInset)
    }

    /// One dataset renderer as a FULL view mode (Daniel 2026-08-14), over
    /// the dataset query scoped to the browsed folder (recursive).
    /// Double-click resolves the row to its live Document and opens it.
    @ViewBuilder
    func datasetModeView(_ renderer: DatasetRenderer) -> some View {
        if let service = scopedLibraryReference?.documentService {
            DatasetModeView(
                renderer: renderer,
                folderId: folderId,
                // Under an active search, data views show ONLY the hits —
                // `documents` IS the result set then (#4118 swap upstream).
                searchHitIds: activeSearchQuery != nil ? documents.map(\.id) : nil,
                documentService: service,
                entityService: scopedLibraryReference?.entityService,
                onOpen: { row in
                    Task { @MainActor in
                        if let document = try? await service.getDocument(row.id) {
                            openDocument(document)
                        }
                    }
                },
                // The REFERENCE (Daniel 2026-08-15): an extracted row is one
                // click from the page it came from — resolve the parent and
                // open IT in preview. Bbox highlighting on that page is the
                // preview-layers program (#27).
                onOpenSource: { row in
                    guard let parentId = row.parentId else { return }
                    Task { @MainActor in
                        if let page = try? await service.getDocument(parentId) {
                            openDocument(page)
                        }
                    }
                },
                // Live change stream: entries pop in while a workflow runs
                // (debounced inside DatasetModeView).
                refreshToken: documentStore.revision,
                onSelectionStatus: { datasetSelectionStatus = $0 },
                onVisibleIds: { datasetVisibleIds = $0 },
                // Card selections run workflows through the SAME batch seam
                // as the grid context menu (#3820 library binding), which is
                // how "select entries, run SVO" works (2026-08-15 night).
                workflows: libraryWorkflows,
                onRunWorkflow: { workflowId, docIds, provider, model in
                    Task { @MainActor in
                        selectedDocumentIdsForBatch = docIds
                        await runBatchWorkflow(
                            workflowId: workflowId,
                            providerOverride: provider,
                            modelOverride: model
                        )
                    }
                },
                // The visible surface's selection IS the library's (Daniel,
                // 2026-08-23: "visible surface, always") — so the bottom bar
                // and the menu bar act on the rows the user picked rather than
                // on a browser selection they cannot see.
                selection: $selection,
                store: datasetStore
            )
        } else {
            ContentUnavailableView(
                "No Project",
                systemImage: "tray",
                description: Text("The Data view needs an open project.")
            )
        }
    }
}
