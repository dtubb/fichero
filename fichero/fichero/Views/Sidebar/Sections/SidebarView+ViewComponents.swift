import OSLog
import SwiftUI

private let selectionLogger = Logger(subsystem: "app.fichero.fichero", category: "SidebarSelection")

// MARK: - View Components

extension SidebarView {
    @ViewBuilder
    var sidebarContent: some View {
        standardSidebarContent
    }

    @ViewBuilder
    var standardSidebarContent: some View {
        VStack(spacing: 0) {
            // The persistent shell sidebar (the library/folder tree) stays
            // visible in EVERY mode — Research included. Research no longer
            // swaps the sidebar out for its project list; that list now renders
            // in the content column (ContentView+Navigation.contentView), so
            // switching to Research keeps the shell sidebar like Knowledge Graph,
            // Activity, etc. (sidebar-persistence fix).
            unifiedContent
                // Bottom toolbar — owns the sidebar filter field + sidebar-scoped actions as one unified bottom
                // toolbar (#4061). The list's bottom bar, not a row after it, so the rows scroll under it in the
                // sidebar's own material (`sidebar.bottom-bar.flush-in-sidebar-material`, owner 2026-11-13).
                .safeAreaBar(edge: .bottom, spacing: 0) {
                    if shouldShowBottomToolbar {
                        VStack(spacing: 0) {
                            if SidebarBottomToolbar.drawsHairlineAbove { Divider() }
                            SidebarBottomToolbar(
                                itemRegistry: itemRegistry,
                                deleteItem: handleDeleteSelection,
                                // Enabled for what Delete will take, as Edit > Delete is (#6235): a
                                // project header or the row inherited after a delete is no target.
                                hasSelection: !sidebarDeleteTargets(
                                    selectedItems, inheritedSelectionId: deleteState.inheritedSelectionId).isEmpty,
                                sidebarFilterText: $sidebarFilterText,
                                knowledgeRowStores: libraryManager.openLibraries.map(\.knowledgeRowCountsStore)
                            )
                        }
                    }
                }
                #if os(macOS)
                .scrollEdgeEffectStyle(.hard, for: .bottom)  // Xcode's navigator edge, not the soft fade
                #endif
        }
    }

    /// Whether to show the bottom toolbar.
    var shouldShowBottomToolbar: Bool {
        true
    }

    /// Unified sidebar content with feature-gated sections per library.
    @ViewBuilder
    var unifiedContent: some View {
        // Mail/Finder (ruled 2026-10-10): the always-there project's own items at the top with no
        // heading row, then the projects a person set up under Projects
        // (`sidebar.top-section-is-the-always-there-project`, `sidebar.projects-heading`).
        let sections = SidebarProjectSections.split(
            filteredLibraryHeaders, libraryId: { $0.libraryId }, alwaysThereId: LibraryManager.globalLibraryId
        )
        // A remote Mac's projects are its own section, never under this Mac's Projects (#6742).
        let byMac = SidebarProjectSections.splitByMac(sections.projects) { header in
            libraryManager.openLibraries.first { $0.id == header.libraryId && $0.pinnedToHost }?.host.url.absoluteString
        }
        // A project the engine knows that is closed shows dimmed, and a click opens it (#9097, owner 2026-12-30). Local engine only:
        // a remote Mac's known list is its own.
        let closedRows = EngineConfig.requiresExternalBackendConnection ? [] : ClosedProjectRows.rows(
            known: KnownLibraryRegistryStore.shared.libraries,
            openPaths: libraryManager.openLibraries.map(\.url.path),
            exists: { FileManager.default.fileExists(atPath: $0) })
        List(selection: sidebarSelectionBinding) {
            // Its own section with no heading, so the Projects section after it is a peer, as Finder's
            // Favourites and Locations are (Daniel, 2026-10-11): a sidebar list draws a section's heading
            // between sections.
            if let top = sections.top,
               SidebarProjectSections.showsAlwaysThere(
                   requiresExternalEngine: EngineConfig.requiresExternalBackendConnection,
                   alwaysTherePath: libraryManager.globalLibrary?.url.path,
                   pairedLibraryPath: RemoteAccessConfig.pairedLibraryPath
               ) {
                Section {
                    alwaysThereProjectItems(top)
                }
            }
            if !byMac.local.isEmpty || !libraryManager.hostGoneRows.isEmpty || !MissingLibraryNotice.shared.paths.isEmpty || !closedRows.isEmpty {
                Section {
                    ForEach(byMac.local) { libraryHeader in
                        unifiedLibrarySection(libraryHeader)
                    }
                    ForEach(libraryManager.hostGoneRows) { row in
                        HostGoneRowView(row: row) { libraryManager.forgetHostGoneRow(id: row.id) }
                    }
                    ForEach(MissingLibraryNotice.shared.paths, id: \.self) { MissingLibraryRow(path: $0) }
                    ForEach(closedRows) { entry in
                        ClosedProjectRow(entry: entry) { _ = libraryManager.openLibrary(at: URL(fileURLWithPath: entry.path)) }
                    }
                } header: {
                    Text(SidebarProjectSections.projectsHeading)
                        .accessibilityIdentifier(SidebarAccessibilityID.projectsHeading)
                }
            }
            ForEach(byMac.remote, id: \.host) { remote in
                let name = libraryManager.pairedMachines.first { $0.id == remote.host }?.shownName
                    ?? URL(string: remote.host)?.host ?? remote.host
                let gone = libraryManager.hostGoneRows.contains { $0.host.caseInsensitiveCompare(name) == .orderedSame }
                Section {
                    ForEach(remote.items) { libraryHeader in
                        unifiedLibrarySection(libraryHeader)
                    }
                } header: {
                    Text(SidebarProjectSections.remoteHeader(name: name, state: gone ? .offline : .connected))
                        .contextMenu {
                            Button("Disconnect") {
                                if let url = URL(string: remote.host) { libraryManager.disconnectRemoteMac(url) }
                            }
                        }
                        .accessibilityIdentifier("sidebar.remoteMac.\(remote.host)")
                }
            }
            // One section per paired Mac (one that shared nothing yet says so), titled by its name, below Projects
            // (owner 2026-11-06, `sharing.guest.machines-group`); one how-to-pair section when no Mac is paired.
            ForEach(SharedMachineSections.sections(
                libraryManager.pairedMachines, openOnHost: libraryManager.hostOpenLibraries
            )) { section in
                let machine = section.machine
                Section {
                    ForEach(section.rows, id: \.self) { row in
                        switch row {
                        case .library(let path):
                            SharedLibraryRowView(
                                machine: "", library: path,
                                unavailableSentence: libraryManager.greyedSharedRows
                                    .contains(SharedRowAvailability.key(host: machine.id, library: path))
                                    ? "Not available: \(machine.shownName) no longer shares this" : nil,
                                onForget: { machineToForget = ForgetMachinePrompt(machine: machine) },
                                onOpen: {
                                    guard let open = libraryManager.openSharedLibrary else {
                                        libraryManager.connectToLibraryRequested = true
                                        return
                                    }
                                    Task { await open(machine, path) }
                                }
                            )
                        case .nothingShared(let sentence):
                            Text(sentence).foregroundStyle(.secondary)
                        }
                    }
                } header: {
                    // The person's name for this Mac, with Rename… (#6556).
                    SharedMachineHeader(
                        machine: machine,
                        onRename: { libraryManager.renamePairedMachine(machine.id, to: $0) },
                        onForget: { machineToForget = ForgetMachinePrompt(machine: machine) })
                }
            }
            // No "Shared Libraries" section until a Mac is paired (`sharing.guest.no-section-until-paired`);
            // File > Connect to Project… is the way in.
            // App-level destinations pinned once at the bottom, not repeated
            // under every library (#1456).
            pinnedGlobalNavigationRows()
        }
        .listStyle(.sidebar)
        .accessibilityIdentifier(SidebarAccessibilityID.list)
        // The sidebar reads the engine's known list again every few seconds, so a project made from the CLI, MCP or
        // AppleScript shows without Finder (#9097).
        .task {
            while !Task.isCancelled {
                await KnownLibraryRegistryStore.shared.refresh()
                try? await Task.sleep(for: .seconds(5))
            }
        }
        .confirmationDialog(
            machineToForget?.question ?? "",
            isPresented: Binding(get: { machineToForget != nil }, set: { if !$0 { machineToForget = nil } }),
            titleVisibility: .visible,
            presenting: machineToForget
        ) { prompt in
            Button("Forget", role: .destructive) { prompt.confirm(in: libraryManager) }
            Button("Cancel", role: .cancel) {}
        } message: { _ in
            Text(ForgetMachinePrompt.message)
        }
        // A right-click on no row offers the always-there project's menu (New Folder, Import
        // Files…, Edit Document Types…, Show in Finder): it lost its header row, which held them
        // (`sidebar.top-section.empty-area-menu`). Rows keep their own `.contextMenu`; for a
        // clicked row this builds nothing, so no menu is added to rows that have none.
        .contextMenu(forSelectionType: SidebarDestination.self) { clicked in
            alwaysThereProjectMenu(clicked: clicked)
        }
        // File's and Project's project verbs when the window shows the always-there project (#5652).
        .focusedSceneValue(\.projectVerbs, windowAlwaysThereProjectVerbs)
        // NO .tint on this List. #4371 tinted the selection to the grey fill;
        // on the current SDK that tint did not hold for the FOCUSED
        // (emphasized) selection, which rendered the saturated accent platter
        // — the "bright green background" Daniel rejected twice on
        // 2026-08-08 (#4563). The native .sidebar source-list selection IS
        // Finder's grey material, focused or not; the experiment is to let
        // it be. Row content colors (accent name/icon when selected) are set
        // explicitly in SidebarItemRow+Label via rowContentColor.
        // NO background override either (Daniel, 2026-08-08: "get sidebar
        // background color like Finder, the gray"): a bar-material background
        // painted the column with the light bar material, replacing the
        // split view's own translucent sidebar material — which IS Finder's
        // grey. Hide the scroll content's white and let the column show.
        .scrollContentBackground(.hidden)
        #if os(macOS)
        // Silence the NATIVE selection at the TABLE level (Daniel,
        // 2026-08-10: keep the current grey-platter look, "except that
        // flash"). One setting on the NSTableView, applied once — no
        // per-row probes, no row-recycling races (the failure mode of the
        // reverted SidebarRowChromeFixer): with selectionHighlightStyle
        // .none AppKit draws NO selection and never flips the row to the
        // emphasized appearance, so (a) the dark-accent platter cannot
        // flash before our grey lands, and (b) the disclosure chevron
        // keeps its normal dark-grey template rendering instead of
        // invisible white. Selection TRACKING is unaffected — our
        // listRowBackground platter is the one selected look.
        .background(SidebarNativeSelectionSilencer(selectionToken: selectionState.selectedDestinations.hashValue))
        #endif
        #if os(macOS)
        // Double-click expands or collapses the row (#5278; it opened a new tab
        // or window, which stays on the row context menu). Attached to the List,
        // NOT per row: a row-level TapGesture(count: 2) holds every single click
        // and breaks native List selection (#612).
        .onTapGesture(count: 2) {
            handleSidebarDoubleClick()
        }
        // Delete key removes the whole (deletable) multi-selection, confirming once.
        .onDeleteCommand {
            handleDeleteSelection()
        }
        // Escape collapses a multi-row selection back to the single routed
        // anchor ("shift to stop it"). Plain-click collapse is already native.
        .onExitCommand {
            selectionState.selectedDestinations =
                sidebarCollapsedSelection(primary: selectionState.selectedDestination)
        }
        // Right-arrow on a LEAF row hands keyboard focus to the content pane
        // (Finder-column feel) — the reciprocal of LibraryView's left-arrow
        // handoff into the sidebar. `.ignored` passes every other case
        // (folders, no selection) through to the List's native handling.
        .onKeyPress(.rightArrow, phases: .down) { _ in
            guard sidebarShouldExitFocusRight(selectedItem: selectedItem),
                  let onRequestNextPaneFocus else { return .ignored }
            onRequestNextPaneFocus()
            return .handled
        }
        #endif
    }

    /// Bridges the sidebar tree's native multi-selection to the state.
    ///
    /// macOS `List(selection: Binding<Set>)` gives shift-click contiguous
    /// range, cmd-click toggle, and shift+arrow extend for free. The setter is
    /// the one seam that derives the routed primary (`selectedDestination`,
    /// which drives the detail pane and `.onChange` routing) from the highlight
    /// set. Write ORDER matters: set `selectedDestinations` first so the primary
    /// is derived from the current set, never a stale one.
    private var sidebarSelectionBinding: Binding<Set<SidebarDestination>> {
        Binding(
            get: { selectionState.selectedDestinations },
            set: { proposed in applySidebarSelectionProposal(proposed) }
        )
    }

    /// The ONE selection-commit seam, callable from the List binding AND the
    /// draggable-row tap fallback (2026-08-09): resilience filter, timeline
    /// interval, primary derivation. Extracted from the binding setter so the
    /// fallback cannot drift from the native path.
    func applySidebarSelectionProposal(_ proposed: Set<SidebarDestination>) {
        // Every selection proposal, for "why did this row get selected" (#6528 follow-up): debug level, so it costs
        // nothing unless streamed (`log stream --level debug --predicate 'category == "SidebarSelection"'`).
        let proposedIds = proposed.map(\.serializedID).sorted().joined(separator: ",")
        let currentIds = selectionState.selectedDestinations.map(\.serializedID).sorted().joined(separator: ",")
        selectionLogger.debug("proposed=\(proposedIds, privacy: .public) current=\(currentIds, privacy: .public)")
            // A click that triggers the lazy child load rebuilds the tree,
            // and while the clicked row is momentarily absent from the
            // rendered rows the List writes the selection back WITHOUT it
            // (#4297). Keep any dropped tree row that is currently
            // unresolvable — that drop is the rebuild talking, not the
            // user; the row re-selects itself when it re-materialises. A
            // deselect of a row that IS resolvable is a real user action
            // and passes through untouched.
            // Ids removed by a delete this session, across every open library —
            // a dropped row in this set is genuinely gone, not a rebuild gap, so
            // the resilience filter must NOT resurrect it (spec: sidebar-crud,
            // delete.selection-safe).
            let recentlyDeleted = Set(
                libraryManager.openLibraries.flatMap(\.documentStore.recentlyDeletedDocumentIds)
            )
            let newValue = Self.sidebarResilientSelection(
                current: selectionState.selectedDestinations,
                proposed: proposed,
                isMomentarilyMissing: { destination in
                    SidebarView.droppedRowIsMomentarilyMissing(
                        destination,
                        cachedItemMissing: cachedItem(id: destination.serializedID) == nil,
                        wasRecentlyDeleted: recentlyDeleted.contains(destination.serializedID),
                        rebuiltRecently: SidebarView.rebuiltRecently(
                            at: max(lastTreeRebuildAt, selectionState.programmaticSelectionAt))
                    )
                },
                isAncestor: { ancestor, descendant in
                    guard let item = cachedItem(id: ancestor.serializedID) else { return false }
                    return Self.sidebarItem(item, containsDescendantId: descendant.serializedID)
                }
            )
            if newValue == selectionState.selectedDestinations, newValue != proposed {
                // Pure spurious clear — nothing changed; don't open a
                // click-timeline interval for a write the user never made.
                return
            }
            deleteState.inheritedSelectionId = inheritedSelection(
                afterProposing: proposed.map(\.serializedID), inherited: deleteState.inheritedSelectionId)
            // Start of the click timeline (#4228). The setter is the first
            // of OUR code the click reaches; everything before it is AppKit
            // hit-testing. Closed in `handleSelectionChange` once the routed
            // destination has been written.
            InteractionProfile.begin(.selectionCommit)
            selectionState.selectedDestinations = newValue
            let primary = sidebarPrimaryDestination(
                for: newValue,
                previous: selectionState.selectedDestination
            )
            // Only reroute when the primary actually changes — a >1 batch
            // selection returns the same primary, so this is a no-op and the
            // detail pane stays put while the selection is built.
            if selectionState.selectedDestination != primary {
                // The highlight is drawn first, the routing after (`routeAfterHighlight`).
                selectionState.routeAfterHighlight(primary)
            } else {
                // No reroute — `.onChange` will not fire, so close the
                // interval here rather than leaving it open until the next
                // click supersedes it. An extend-selection click IS a
                // measurable interaction; it just ends early.
                InteractionProfile.end(.selectionCommit, detail: "highlight only")
                // RE-clicking the place you already are means "take me back
                // there" (Daniel, 2026-09-02): while search results are
                // showing, that click exits the search. Posted, not handled —
                // the transient-search state lives on ContentView.
                NotificationCenter.default.post(
                    name: .sidebarReselectedCurrent, object: nil
                )
            }
    }

    /// Selection survives tree rebuilds (#4297): the sanitized selection the
    /// binding setter commits. A destination the proposal DROPS is kept when
    /// `isMomentarilyMissing` says its row cannot currently be resolved — the
    /// List is reconciling a tag that vanished mid-rebuild, not relaying a user
    /// deselect. Additions and drops of resolvable rows pass through unchanged.
    /// Pure so the resilience rule is testable without a rendered List.
    static func sidebarResilientSelection(
        current: Set<SidebarDestination>,
        proposed: Set<SidebarDestination>,
        isMomentarilyMissing: (SidebarDestination) -> Bool,
        isAncestor: (_ ancestor: SidebarDestination, _ descendant: SidebarDestination) -> Bool
    ) -> Set<SidebarDestination> {
        // A write that ADDS a row is always a genuine gesture — the List's
        // rebuild reconciliation only ever REMOVES tags it cannot resolve. So a
        // replacement click (new row in, old row out) wins outright, even if
        // the old row is mid-rebuild.
        guard proposed.subtracting(current).isEmpty else { return proposed }
        let dropped = current.subtracting(proposed)
        guard !dropped.isEmpty else { return proposed }
        // #7079: a carried-over row is never an ancestor of a newly proposed row; a row in the proposal stays.
        let spurious = dropped.filter { row in isMomentarilyMissing(row) && !proposed.contains { child in isAncestor(row, child) } }
        return proposed.union(spurious)
    }

    /// Whether a DROPPED sidebar row should be treated as "momentarily missing"
    /// (a rebuild gap to restore) rather than a genuine removal. Pinned/static
    /// rows (library, browser, run, KG collection, trained model) are never cache-resolved, so a
    /// drop of one is always the user. Any other row is momentarily missing ONLY
    /// when its cache entry is absent AND it was not just deleted: a deleted row
    /// is gone, not rebuilding, so it must drop out of the selection instead of
    /// being resurrected — which was what routed a child-delete's selection onto
    /// its parent (spec: sidebar-crud, delete.selection-safe). Pure, so the rule
    /// is testable without a rendered List.
    static func droppedRowIsMomentarilyMissing(
        _ destination: SidebarDestination,
        cachedItemMissing: Bool,
        wasRecentlyDeleted: Bool,
        rebuiltRecently: Bool = true
    ) -> Bool {
        // Outside a rebuild a dropped row is the person's deselect, whatever the index holds
        // (`sidebar.deselect-always-works`, owner 2026-11-13): a lazily loaded folder the index could not
        // resolve was restored on every deselect, so it could never be deselected.
        guard rebuiltRecently else { return false }
        switch destination {
        case .library, .browser, .run, .knowledgeCollection, .trainedModel, .trash:
            return false
        default:
            return cachedItemMissing && !wasRecentlyDeleted
        }
    }

    /// Whether the tree's item index was rebuilt within the moment a List takes to reconcile its rows (#4297).
    nonisolated static func rebuiltRecently(at rebuilt: Date, now: Date = Date()) -> Bool {
        now.timeIntervalSince(rebuilt) < 1.0
    }
}

extension Notification.Name {
    /// The user clicked the sidebar row they were ALREADY on (no reroute).
    /// ContentView answers by exiting an active transient search — the
    /// "take me back to browsing" gesture (Daniel, 2026-09-02).
    static let sidebarReselectedCurrent = Notification.Name("sidebarReselectedCurrent")
}
