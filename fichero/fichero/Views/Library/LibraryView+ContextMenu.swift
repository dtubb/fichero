import FicheroAPIClient
import OSLog
import SwiftUI

private let contextMenuLogger = Logger(
    subsystem: "app.fichero.fichero", category: "LibraryContextMenu"
)

// MARK: - Context Menu, Drag, and Workflow Menu

extension LibraryView {

    // File-export context (#4123): the drag can promise a real copy of the
    // source file, named for Finder. Page rows export just their page
    // (`sequence` is 1-based). Delegates to the shared builder so the claims
    // table's Source cell drags a document identically.
    func libraryItemDrag(for document: Document) -> LibraryItemDrag {
        LibraryItemDrag.forDocument(document, libraryId: windowState.libraryId)
    }

    var libraryWorkflows: [WorkflowSidebarItem] {
        // #3820 — source from the SAME reference the execution uses
        // (`activeLibraryReference`), so the menu can never list a workflow the
        // run would execute against a different library and 400 on.
        //
        // GLOBAL fallback (user, 2026-08-20: no Run Workflow on library rows
        // while the sidebar offered it): a freshly opened library's store can
        // load before the global library has seeded/healed the defaults, and
        // nothing reloads it. Defaults are global by design (#4450) and the
        // engine resolves a default id against the global library on run, so
        // offering them here is exactly the shipped fallback path.
        let own = activeLibraryReference?.workflowStore.workflows ?? []
        if !own.isEmpty { return own }
        return libraryManager.globalLibrary?.workflowStore.workflows ?? []
    }

    var activeLibraryReference: LibraryManager.LibraryReference? {
        if let library = libraryManager.getLibrary(id: windowState.libraryId) {
            return library
        }
        return libraryManager.globalLibrary
    }

    // MARK: - Context Menu

    @ViewBuilder
    func documentContextMenu(for document: Document) -> some View {
        if let trash = libraryTrash {
            // A Trash is read-only: its verbs are Put Back and Empty Trash….
            PutBackButton(target: TrashActionsTarget.target(
                rightClicked: document.id, selection: selection, store: trash, steps: windowState.steps
            ))
            Divider()
            EmptyTrashButton(store: trash)
        } else {
            writableDocumentContextMenu(for: document)
        }
    }

    @ViewBuilder
    private func writableDocumentContextMenu(for document: Document) -> some View {
        let excludeTargets = excludeToggleTargets(for: document)

        // Parity with the sidebar row menu (#4121): the same document gets
        // the same actions in every surface.
        addToChatMenuItem(for: document)
        importIntoFolderMenuItem(for: document)
        newFolderMenuItem(for: document)
        openAndRenameMenuItems(for: document)
        duplicateAndAliasMenuItems(for: document)
        organizeMenuItems(for: document)
        stackMenuItems(for: document)
        excludeFromProcessingMenuItem(excludeTargets: excludeTargets)
        SourceDirectionMenu(nodeId: document.id, actionsService: activeLibraryReference?.actionsService)
        deleteMenuItem(for: document)
        runWorkflowMenuItem(for: document)
    }

    /// New Folder — parity with the sidebar row menu (user, 2026-08-20:
    /// "sidebar and library contextual menus ought to be same"). Creates
    /// inside a clicked folder; beside a clicked document.
    @ViewBuilder
    private func newFolderMenuItem(for document: Document) -> some View {
        NewFolderMenuItem(create: newFolderAction(in: document.docType == .folder ? document.id : document.parentId))
    }

    /// New Folder in a folder of this pane (nil: the project's top): the one create the context menu and
    /// File › New Folder make (#5652).
    func newFolderAction(in parentId: String?) -> @MainActor () -> Void {
        let library = activeLibraryReference
        return {
            Task { @MainActor in
                guard let library else { return }
                _ = try? await library.documentStore.createFolder(name: "New Folder", parentId: parentId)
            }
        }
    }

    /// Contextual-menu import (#4449) — one of the three affordances the
    /// issue requires, alongside the Data-menu item and the bottom-bar
    /// button. Only on a folder; a plain document has nothing to import
    /// INTO. Shares `showingFileImporter`/`handleFileImport` with the
    /// bottom bar (`LibraryView+BottomActionBar.swift`) — one picker, one
    /// handler, every surface states its own target folder first.
    @ViewBuilder
    private func importIntoFolderMenuItem(for document: Document) -> some View {
        if document.docType == .folder {
            Button {
                fileImportMode = .link
                fileImportTargetFolderId = document.id
                showingFileImporter = true
            } label: {
                Label("Import Files Here…", systemImage: "square.and.arrow.down")
            }
            Divider()
        }
    }

    /// The ONE empty-area import menu (#4449), for every surface that can be
    /// right-clicked while showing no row: the icon grid's scroll gutter
    /// (`LibraryView+IconMode.swift`) and — the case the first fix missed —
    /// the `emptyState` body itself (`LibraryView+FilterAndBatch.swift`).
    ///
    /// Those are two different views, and an empty library shows the SECOND
    /// one: `libraryRowsOrEmptyState` branches to `emptyState` before the
    /// `displayMode` switch ever reaches `iconsView`. So the gutter menu was
    /// only ever reachable in a library that already had documents, and a
    /// new user right-clicking their empty library got nothing — the exact
    /// "app cannot take my files" conclusion this issue is about.
    ///
    /// Extracted rather than copied a third time: two inline duplicates is
    /// how the bottom bar and `AddItemMenu` diverged in the first place.
    /// Targets `folderId` — this pane's own container, never a bare root.
    @ViewBuilder
    var libraryEmptyAreaImportMenu: some View {
        Button {
            fileImportMode = .link
            fileImportTargetFolderId = folderId
            showingFileImporter = true
        } label: {
            Label("Import Files…", systemImage: "square.and.arrow.down")
        }
    }

    // MARK: - Sidebar-parity items (#4121)

    @ViewBuilder
    private func addToChatMenuItem(for document: Document) -> some View {
        if let onAddToChat, document.docType != .folder {
            // Project › Chat ▸ Add to Chat's own item (#5652).
            AddToChatMenuItem(add: {
                // Right-click acts on the clicked item unless it's part of
                // the current selection (Finder semantics).
                if !selection.contains(document.id) {
                    selection = [document.id]
                }
                onAddToChat()
            })
            Divider()
        }
    }

    @ViewBuilder
    private func duplicateAndAliasMenuItems(for document: Document) -> some View {
        // File's own items (#5652), on the clicked row.
        let clicked = itemVerbsTarget(for: [document])
        DuplicateItemMenuItem(target: clicked)
        MakeAliasMenuItem(target: clicked)
        #if os(macOS)
        // Export a Copy… of the source file (#4121): the shared item, as File › Export a Copy… (#5652).
        if document.docType != .folder {
            ExportCopyMenuItem(target: itemVerbsTarget(for: [document]))
        }
        #endif
    }

    @ViewBuilder
    private func deleteMenuItem(for document: Document) -> some View {
        Divider()
        // The shared item, as Edit › Delete (#5652): on the selection when the click is part of it.
        DeleteItemsMenuItem(target: itemVerbsTarget(
            for: Self.deleteTargets(for: document, selection: selection, visibleDocuments: filteredDocuments)
        ))
    }

    /// Audited document.duplicate — the SAME action path the sidebar row uses.
    func duplicateDocument(_ document: Document) {
        guard let library = activeLibraryReference else { return }
        Task { @MainActor in
            do {
                try await UndoableChange.invoke(
                    "document.duplicate", params: DocumentDuplicateActionParams(docId: document.id, parentId: nil),
                    named: "Duplicate", service: library.actionsService, steps: windowState.steps
                )
                await library.documentStore.refresh()
            } catch {
                contextMenuLogger.error(
                    "duplicate \(document.id, privacy: .public) failed: \(error.localizedDescription)"
                )
            }
        }
    }

    /// Finder-style alias beside the original — aliasing an alias targets the
    /// ORIGINAL (no alias chains), mirroring the sidebar's makeAliasAction.
    func makeAlias(for document: Document) {
        guard let library = activeLibraryReference else { return }
        let targetId = document.isAlias ? (document.aliasTargetId ?? document.id) : document.id
        Task { @MainActor in
            let created = await library.bookmarkService.createBookmark(
                targetId: targetId,
                // #116: the fourth raw-name write, and the one OUTSIDE the
                // sidebar — a sidebar-scoped audit could not have found it.
                name: AliasName.forAlias(of: document, targetParentId: document.parentId),
                parentId: document.parentId
            )
            if created {
                await library.documentStore.refresh()
            } else {
                contextMenuLogger.error(
                    "make alias for \(document.id, privacy: .public) failed"
                )
            }
        }
    }

    /// The ONE row-level delete entry point (Finder semantics via
    /// `deleteTargets`): context menu AND iOS swipe (#2501) land here, then
    /// the shared confirm dialog runs the audited `document.delete` action.
    func promptDelete(for document: Document) {
        let targets = Self.deleteTargets(
            for: document,
            selection: selection,
            visibleDocuments: filteredDocuments
        )
        confirmDelete(targets)
    }

    /// The one delete confirmation: the context menu, the iOS swipe and Edit › Delete land here.
    func confirmDelete(_ targets: [Document]) {
        guard !targets.isEmpty else { return }
        documentsToDelete = targets
        showDeleteConfirmation = true
    }

    // Finder-style open affordances (#1685). "Open" reuses the existing
    // in-window open path; New Tab / New Window reuse the Safari
    // new-window path and focus this document once the window loads.
    @ViewBuilder
    private func openAndRenameMenuItems(for document: Document) -> some View {
        OpenInMenuItems(
            open: { openDocument(document) },
            openInNewTab: { openDocumentInNewWindow(document, asTab: true) },
            openInNewWindow: { openDocumentInNewWindow(document, asTab: false) }
        )

        Divider()

        RenameItemMenuItem(target: itemVerbsTarget(for: [document]))

        // Discoverable Quick Look (#4160) — same fetch Space uses; folders
        // have no source file to preview.
        if document.docType != .folder {
            QuickLookItemMenuItem(target: itemVerbsTarget(for: [document]))
        }

        // Shared reveal policy (#4305): local engine + path resolves on this
        // machine; linked originals get the Finder-alias verb.
        RevealOriginalMenuItem(document: document)
        if document.docType != .folder { ShowInActivityMenuItem(document: document) }
        // An original that moved (#5672): find it again.
        if let originals = activeLibraryReference?.originalsStore, originals.isMissing(document.id) {
            Button { originals.begin() } label: { Label("Locate Originals…", systemImage: "magnifyingglass") }
        }
    }

    @ViewBuilder
    private func organizeMenuItems(for document: Document) -> some View {
        // Add-to-Workspace bridge (#1494): alias this document into a
        // workspace folder. Never moves the source (#1487).
        AddToWorkspaceMenuItem(target: itemVerbsTarget(for: [document]))

        // Bookmark this document — a saved pointer node (#2755).
        BookmarkItemMenuItem(target: itemVerbsTarget(for: [document]))

        // Find the Documents (#5550) on a folder or a selection of pages: the Project menu's own item.
        let findScope = FindDocumentsScope.forClick(
            on: document.id, isFolder: document.docType == .folder, selection: selection
        )
        if !findScope.isEmpty {
            FindDocumentsMenuItem(scopeIds: findScope, library: activeLibraryReference)
        }
        // Run the Recipe and Run Step on the clicked row or the selection it is in, any kind (#7223).
        let runScope = RecipeFolderScope.forClick(
            on: document.id, selection: selection,
            in: RecipeFolderScope.knownDocuments(
                filteredDocuments,
                outlineModel?.childDocumentsByParentId.values.flatMap { $0 } ?? [],
                documentStore.sidebarDocuments))
        RunRecipeOnFolderMenuItem(scope: runScope, library: activeLibraryReference)
        RunStepAgainOnSelectionMenu(pages: runScope.pages, library: activeLibraryReference)
    }

    // Image stack/group (#3535): combine 2+ selected images into ONE
    // reversible group node (e.g. two pages of one letter); ungroup fully
    // restores them. The inverse of the reversible split (#1595).
    @ViewBuilder
    private func stackMenuItems(for document: Document) -> some View {
        let stackTargets = imageStackTargets(for: document)
        // Edit › Group and Ungroup's own items (#5652), on what this click acts on.
        if stackTargets.count >= 2 {
            Divider()
            GroupItemsMenuItem(action: FocusedLibraryAction(isEnabled: true) { groupAsStack(stackTargets) })
        }
        if document.docType == .group {
            Divider()
            UngroupItemMenuItem(action: FocusedLibraryAction(isEnabled: true) { ungroupStack(document) })
        }
    }

    /// Exclude from / Include in Processing and Search, and both at once (#4580, #4604): the shared items, as Edit's.
    @ViewBuilder
    private func excludeFromProcessingMenuItem(excludeTargets: [Document]) -> some View {
        let target = itemVerbsTarget(for: excludeTargets)
        ExcludeItemsMenuItem(target: target, exclusion: .processing)
        ExcludeItemsMenuItem(target: target, exclusion: .search)
        ExcludeItemsMenuItem(target: target, exclusion: .everywhere)
        MoveCopyToMenu(target: target)
    }

    // Run Workflow submenu — workflows grouped by `folderPath` so
    // user-organized presets (e.g. /Catalogue, /Transcribe) appear
    // as nested submenus matching the context menu in the sidebar
    // (#722).
    @ViewBuilder
    private func runWorkflowMenuItem(for clickedDocument: Document) -> some View {
        let availableWorkflows = libraryWorkflows
        let resolution = resolvedWorkflowRun(for: clickedDocument)
        // #4419: not gated on the target list being non-empty — that gate is
        // how the affordance silently vanished for a whole subtree.
        if featureManager.isWorkflowRunOnSelectionEnabled,
           !availableWorkflows.isEmpty {
            // Project › Workflows ▸ Run Workflow ▸'s own shell (#5652): the scope said before the run, the same
            // honesty as the sidebar's (2026-08-15).
            RunWorkflowMenuItem(
                targetCount: resolution.isEmpty ? 0 : resolution.targetIds.count,
                ignoredSelection: resolution.ignoredSelection
            ) {
                    RunWorkflowSubmenuItems(
                        workflows: availableWorkflows
                    ) { workflowId, providerOverride, modelOverride in
                        Task { @MainActor in
                            contextMenuLogger.info(
                                """
                                contextMenu run: clicked=\(clickedDocument.id, privacy: .public) \
                                targets=\(resolution.targetIds.count) \
                                gridSel=\(selection.count) \
                                ignoredSelection=\(resolution.ignoredSelection)
                                """
                            )
                            selectedDocumentIdsForBatch = resolution.targetIds
                            await runBatchWorkflow(
                                workflowId: workflowId,
                                providerOverride: providerOverride,
                                modelOverride: modelOverride
                            )
                        }
                    }
            }
            .onAppear {
                Task { @MainActor in
                    await workflowRunProviderCache.ensureLoaded(providerService: appState.providerService)
                }
            }
        }
    }

    /// #4419: the clicked row's identity is the anchor; `documents` only helps
    /// EXPAND a folder. A selection is read from the grid's own `selection`
    /// set, which is what the user can see is selected.
    private func resolvedWorkflowRun(
        for clickedDocument: Document
    ) -> WorkflowRunTargetResolver.Resolution {
        let currentLibraryDocuments = documentStore.sidebarDocuments
        let selectedTargets = Set(
            currentLibraryDocuments
                .filter { selection.contains($0.id) }
                .map(workflowRunTarget(for:))
        )
        return WorkflowRunTargetResolver.resolve(
            clicked: workflowRunTarget(for: clickedDocument),
            selection: selectedTargets,
            documents: currentLibraryDocuments
        )
    }

    private func workflowRunTarget(for document: Document) -> WorkflowRunTarget {
        document.docType == .folder ? .folder(document.id) : .file(document.id)
    }

    // Run Workflow submenu body lives in the shared `RunWorkflowSubmenuItems`
    // (#722, deduped #4121) — one grouping/override implementation for the
    // sidebar row and the library grid context menus.

    private func excludeToggleTargets(for document: Document) -> [Document] {
        // The Finder rule, as the OTHER target resolvers in this file already
        // state it (#3535 below): the multi-selection applies only when it
        // INCLUDES the clicked row; a right-click outside the selection acts
        // on the clicked row alone. This one answered differently — any
        // non-empty selection won even when the user right-clicked an
        // unrelated row, so the toggle hit rows the user never pointed at
        // (Daniel, 2026-08-08: right-click 'might not do the right thing').
        let targetIds = selection.contains(document.id) ? Array(selection) : [document.id]
        let selectedDocuments = documents.filter { targetIds.contains($0.id) }
        return selectedDocuments.isEmpty ? [document] : selectedDocuments
    }

    /// The image documents this right-click would stack (#3535): the current
    /// multi-selection when it includes this row, else just this document —
    /// filtered to images (only images stack).
    private func imageStackTargets(for document: Document) -> [Document] {
        let targetIds = (selection.contains(document.id) && selection.count > 1)
            ? Array(selection)
            : [document.id]
        return documents.filter { targetIds.contains($0.id) && $0.fileType == .image }
    }

    /// Group the selected images into one reversible stack node, then refresh so
    /// the stack appears as a single expandable node (#3535).
    private func groupAsStack(_ targets: [Document]) {
        guard targets.count >= 2, let library = activeLibraryReference else { return }
        let childIds = targets.map(\.id)
        Task {
            do {
                try await ItemGrouping.group(childIds, using: library.documentService, refreshing: documentStore)
                selection.removeAll()
            } catch {
                documentStore.error = error
            }
        }
    }

    /// Ungroup a stack — the engine restores each child to its original parent
    /// and order (#3535). Refresh to reflect the reversal.
    private func ungroupStack(_ group: Document) {
        guard let library = activeLibraryReference else { return }
        Task {
            do {
                try await ItemGrouping.ungroup(group.id, using: library.documentService, refreshing: documentStore)
            } catch {
                documentStore.error = error
            }
        }
    }

    /// Exclude or include documents through the one shared operation (`ItemVerbs.setExcluded`), keeping the
    /// open detail in step.
    func setExcluded(_ documentIds: [String], excluded: Bool, _ exclusion: ItemVerbs.Exclusion) async {
        guard let library = activeLibraryReference else { return }
        do {
            let refreshed = try await ItemVerbs.setExcluded(
                documentIds, excluded: excluded, exclusion, using: library.documentService, refreshing: documentStore
            )
            if let detail = detailDocument, let updated = refreshed.first(where: { $0.id == detail.id }) {
                detailDocument = updated
            }
        } catch {
            documentStore.error = error
        }
    }

    // MARK: - The item verbs (#5652 slice 4)

    /// The item verbs on these documents in this pane: a context menu's clicked target, or the selection for the
    /// menu bar (`selectionItemVerbs`). Rename, Bookmark, Add to Workspace and Export a Copy act on exactly one.
    func itemVerbsTarget(for targets: [Document]) -> ItemVerbsTarget {
        let one = targets.count == 1 ? targets.first : nil
        var export: (@MainActor () -> Void)?
        #if os(macOS)
        if let one, one.docType != .folder {
            let libraryId = windowState.libraryId
            export = {
                DocumentExporter.exportViaSavePanel(SidebarDragID(document: one, libraryId: libraryId)) { message in
                    contextMenuLogger.error("\(message, privacy: .public)")
                }
            }
        }
        #endif
        var target = ItemVerbsTarget(ids: targets.map(\.id), documents: targets)
        target.export = export
        target.deletableCount = targets.count
        if !targets.isEmpty {
            target.delete = { confirmDelete(targets) }
            let ids = targets.map(\.id)
            target.setExcluded = { exclusion, excluded in
                Task { await setExcluded(ids, excluded: excluded, exclusion) }
            }
        }
        if let one {
            target.rename = { startRename(for: one) }
            target.bookmark = { bookmarkPickerDocument = one }
            target.addToWorkspace = { workspacePickerDocument = one }
            target.open = { openDocument(one) }
            target.openInNewTab = { openDocumentInNewWindow(one, asTab: true) }
            target.openInNewWindow = { openDocumentInNewWindow(one, asTab: false) }
            target.duplicate = { duplicateDocument(one) }
            target.makeAlias = { makeAlias(for: one) }
            if !one.isFolderLike { target.quickLook = { quickLook(one) } }
        }
        target.newFolder = newFolderAction(in: folderId)
        if !targets.isEmpty, let library = activeLibraryReference {
            target.moveCopy = MoveCopyVerbs.make(
                ids: targets.map(\.id), libraryId: windowState.libraryId, library: library, steps: windowState.steps
            ) { windowState.dropErrorMessage = $0 }
        }
        return target
    }

    /// The selection as Edit's and File's item verbs act on it while this pane has focus: its documents, the
    /// proposed documents it names, and one source's direction.
    var selectionItemVerbs: ItemVerbsTarget {
        var target = itemVerbsTarget(for: filteredDocuments.filter { selection.contains($0.id) })
        if let proposals = proposalTarget(for: selection) {
            target.proposals = ProposalVerbs(target: proposals) { answerProposals($0, target: proposals) }
        }
        let selectedDocuments = target.documents
        if featureManager.isWorkflowRunOnSelectionEnabled, !libraryWorkflows.isEmpty {
            let ids = selectedDocuments.map(\.id)
            target.runWorkflow = WorkflowRunVerbs(workflows: libraryWorkflows, targetCount: ids.count) { workflowId, provider, model in
                Task { @MainActor in
                    selectedDocumentIdsForBatch = ids
                    await runBatchWorkflow(workflowId: workflowId, providerOverride: provider, modelOverride: model)
                }
            }
        }
        if featureManager.isWorkflowRunOnSelectionEnabled, !runAloneTools.isEmpty,
           let service = activeLibraryReference?.workflowStore.executionService {
            let ids = selectedDocuments.map(\.id)
            target.runAlone = RunToolAloneVerbs(tools: runAloneTools, documents: selectedDocuments) { toolName in
                Task { @MainActor in
                    do {
                        _ = try await service.runToolAlone(toolName: toolName, documentIds: ids)
                    } catch {
                        ErrorService.shared.reportError(error)
                    }
                }
            }
        }
        if let onAddToChat, selectedDocuments.contains(where: { $0.docType != .folder }) {
            target.addToChat = { onAddToChat() }
        }
        if target.documents.count == 1, let one = target.documents.first {
            target.direction = DirectionVerbs(
                nodeId: one.id, actionsService: activeLibraryReference?.actionsService, steps: windowState.steps
            )
        }
        return target
    }
}
