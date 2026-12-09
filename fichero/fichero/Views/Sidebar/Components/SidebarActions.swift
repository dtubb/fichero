import OSLog
import SwiftUI

/// Structured logger for sidebar action operations
private let logger = Logger(subsystem: "app.fichero.fichero", category: "SidebarActions")

/// A duration in milliseconds, for the delete timing lines (#6537).
private func elapsedMs(_ duration: Duration) -> Double {
    let parts = duration.components
    return Double(parts.seconds) * 1000 + Double(parts.attoseconds) / 1e15
}

/// Raised when a delete reaches the action layer for a type that cannot be
/// deleted (#4454). Surfaced in the sidebar's Delete Failed alert.
enum SidebarDeleteError: LocalizedError {
    case notDeletable

    var errorDescription: String? {
        "This item can't be deleted."
    }
}

// MARK: - Import/Delete/Rename Extension

extension SidebarView {
    /// Import files to the library that owns the selected item (or Global if none)
    func importFiles(mode: IngestMode = .link) {
        let targetLibrary = creationLibrary
        guard targetLibrary != nil else {
            logger.error("No library available for import")
            return
        }
        sidebarState.selectedImportMode = mode
        sidebarState.showingFileImporter = true
    }

    /// Handle imported files from file picker
    func handleImportedFiles(_ urls: [URL]) async {
        let targetLibrary = creationLibrary
        guard let library = targetLibrary else {
            logger.error("No library available for import")
            return
        }
        let mode = sidebarState.selectedImportMode

        // Resolve a destination folder, mirroring the drag-drop path
        // (handleExternalFileDrop): import into the selected folder if one is
        // selected, otherwise route to the library Inbox. A nil parentId lands
        // documents at the bare library root, where they don't render in the
        // sidebar — so a successful menu/file-picker import looked like a
        // no-op. That missing routing was the broken-import root cause.
        let parentId = importDestinationFolderId(in: library)

        // A spreadsheet is read first and the person chooses a document per row or one for the file (#4210).
        var urls = urls
        if let sheet = urls.first(where: ImportService.isSpreadsheet) {
            urls.removeAll(where: { $0 == sheet })
            do {
                let records = try await library.importService.spreadsheetRecords(sheet, parentId: parentId, dryRun: true)
                sidebarState.spreadsheetOffer = SpreadsheetImportOffer(
                    url: sheet, parentId: parentId, mode: mode, records: records
                )
            } catch {
                logger.error("Spreadsheet read failed: \(error)")
                sidebarState.dropErrorMessage = "Import failed: \(error.localizedDescription)"
            }
            if urls.isEmpty { return }
        }

        logger.info("Importing \(urls.count) files to library: \(library.displayName)")
        do {
            let outcome = try await library.importService.importFiles(urls, mode: mode, parentId: parentId)
            logger.info("Imported \(urls.count) files using mode: \(mode.rawValue)")
            // A menu/file-picker import that lost some files must say so
            // (#3276) — this path threw only when EVERY file failed, so a
            // partial loss read as a clean import. Same banner the drop paths
            // use, so there is one place a failed import is reported.
            if let message = outcome.partialFailureMessage {
                logger.error("Import completed partially: \(message)")
                sidebarState.dropErrorMessage = message
            }
            sidebarState.importReportMessage = outcome.pagesWithoutImageMessage
        } catch {
            logger.error("Failed to import files: \(error)")
            sidebarState.dropErrorMessage = "Import failed: \(error.localizedDescription)"
        }
        // ONE trailing refresh, matching the row-drop path (#4067). The engine
        // emits a per-file `document.created` as each file lands, so the store
        // patches the sidebar incrementally while the import runs; this is the
        // completion signal and the backstop for a lost event.
        //
        // The second refresh behind a 500ms sleep — and the explicit
        // `rebuildCaches()` after it — are deleted, not moved. #4067 removed
        // exactly this pattern from the drop path because every refresh ends in
        // `loadCollections()`, which drops the whole `childrenCache` and
        // rebuilds every row; the sleep made the sidebar visibly redraw a
        // second time half a second after the import already looked finished
        // (#4522). `SidebarObservers` rebuilds the caches from the store
        // change, so the explicit call was a third rebuild of the same data.
        // Only when live delivery is down (#4522): a connected stream already added each imported row in place.
        await library.documentStore.refreshUnlessLiveDelivery(streamConnected: library.changeStream.isConnected)
    }

    /// The person's answer to the spreadsheet offer: a document per row, one document for the file, or neither.
    func answerSpreadsheetOffer(_ offer: SpreadsheetImportOffer, perRecord: Bool) async {
        sidebarState.spreadsheetOffer = nil
        guard let library = creationLibrary else { return }
        do {
            if perRecord {
                _ = try await library.importService.spreadsheetRecords(
                    offer.url, parentId: offer.parentId, dryRun: false
                )
            } else {
                _ = try await library.importService.importFiles(
                    [offer.url], mode: offer.mode, parentId: offer.parentId
                )
            }
        } catch {
            logger.error("Spreadsheet import failed: \(error)")
            sidebarState.dropErrorMessage = "Import failed: \(error.localizedDescription)"
        }
        await library.documentStore.refreshUnlessLiveDelivery(streamConnected: library.changeStream.isConnected)
    }

    /// Folder a menu/file-picker import should land in: the selected folder if
    /// one is selected, otherwise the library Inbox. Never returns nil-to-root
    /// silently — root-level documents are invisible in the sidebar tree.
    private func importDestinationFolderId(in library: LibraryManager.LibraryReference) -> String? {
        if let selectedItem,
           case .document(let doc) = selectedItem.itemType,
           doc.docType == .folder {
            return doc.id
        }
        return library.documentStore.collections.first {
            $0.name == "Inbox" && $0.parentId == nil && $0.docType == .folder
        }?.id
    }

    /// Rename the selected item
    func handleRenameSelectedItem() {
        guard let item = selectedItem else { return }
        renameState.startRename(itemId: item.id, currentName: item.name)
    }

    /// Delete the whole (deletable) multi-selection, confirming once. The ONE
    /// delete path for every entry point — Delete key, Edit ▸ Delete (⌘⌫), and
    /// the bottom-toolbar remove button — so a multi-selection is never
    /// silently narrowed to just the primary row by the menu/toolbar variants.
    /// A single selection resolves to exactly the primary, unchanged. No-op if
    /// nothing in the selection is deletable (headers etc. are filtered).
    func handleDeleteSelection() {
        let items = sidebarDeleteTargets(selectedItems, inheritedSelectionId: deleteState.inheritedSelectionId)
        guard !items.isEmpty else { return }
        // Names, not a count (2026-08-10 Inbox incident): the one log line
        // that says exactly what a delete is ABOUT to act on, so a wrong
        // target set is diagnosable from the log alone.
        logger.info("Delete confirmation for: \(items.map(\.name).joined(separator: ", "))")
        deleteState.showDeleteConfirmation(for: items)
    }

    #if os(macOS)
    /// Double-click expands or collapses the row, like a source list (#5278, ruling 2026-09-29:
    /// it used to open a new tab or window). A new tab or window stays on the row context menu
    /// and File > Open in New Tab / New Window. Expanding loads the children the same way the
    /// chevron does.
    func handleSidebarDoubleClick() {
        guard let item = selectedItem else { return }
        let expanded = sidebarDoubleClickExpansion(sidebarState.expandedItems, item: item)
        let opened = expanded.contains(item.id) && !sidebarState.expandedItems.contains(item.id)
        sidebarState.expandedItems = expanded
        guard opened, case .document(let document) = item.itemType,
              let store = libraryManager.openLibraries.first(where: { $0.id == item.libraryId })?.documentStore
        else { return }
        Task { await store.loadSidebarChildren(of: document) }
    }

    private func openPrimarySelection(asTab: Bool) {
        guard let target = sidebarAuxiliaryOpenTarget(
            item: selectedItem,
            fallbackLibraryId: libraryManager.currentLibraryId
        ) else { return }
        WindowOpener.open(
            libraryId: target.libraryId,
            documentId: target.documentId,
            asTab: asTab,
            using: openWindow
        )
    }
    #endif

    /// File-menu / keyboard paths (#2496): an EXPLICIT tab or window choice,
    /// unlike double-click which follows the system tabbing preference.
    /// No-ops on iOS, where `WindowOpener` (macOS window/tab management)
    /// doesn't exist — the menu commands are macOS-only anyway.
    func handleOpenSelectionInNewTab() {
        #if os(macOS)
        openPrimarySelection(asTab: true)
        #endif
    }

    func handleOpenSelectionInNewWindow() {
        #if os(macOS)
        openPrimarySelection(asTab: false)
        #endif
    }

    /// The confirmed delete of every item. One item keeps the Finder selection rule (`performDeleteOne`); several are
    /// grouped by `sidebarDeleteBatches`: each library's documents are ONE undoable step and one refresh, so one Cmd-Z
    /// restores them all (`delete.multi-is-one-undo-step`, #6175, `undo.batches`), and nothing is selected after.
    func performDelete(_ items: [SidebarItem]) async {
        guard items.count > 1 else {
            for item in items { await performDeleteOne(item: item) }
            return
        }
        let stores = Set(items.compactMap(\.libraryId)).compactMap { libraryManager.getLibrary(id: $0)?.documentStore }
        let parents = Dictionary(
            stores.flatMap { $0.collections + $0.childrenCache.values.joined() }.map { ($0.id, $0.parentId) },
            uniquingKeysWith: { first, _ in first })
        let batches = sidebarDeleteBatches(items, parentOf: { parents[$0] ?? nil })
        for batch in batches.documents { await performDeleteBatch(batch.documents, libraryId: batch.libraryId) }
        for item in batches.others { await performDeleteOne(item: item) }
        selectedItemId = nil  // nothing is selected after a batch: no row is left for the next Delete to act on
        deleteState.inheritedSelectionId = nil
    }

    /// Items dropped on a project's Trash row go there as one undoable step, like a multi-select Delete. Only this project's
    /// own documents are taken: a row from another project, or one that is not a document, is left where it is.
    func moveDroppedToTrash(_ droppedIds: [String], libraryId: UUID) {
        guard let store = libraryManager.getLibrary(id: libraryId)?.documentStore else { return }
        let known = Dictionary(
            (store.collections + store.childrenCache.values.joined()).map { ($0.id, $0) },
            uniquingKeysWith: { first, _ in first })
        let roots = sidebarTrashDropRoots(droppedIds, parentOf: { known[$0]?.parentId })
        let documents = roots.compactMap { known[$0] }
        guard !documents.isEmpty else {
            DragDropLog.refused("sidebar-trash", reason: "none of \(droppedIds.count) dropped id(s) is a document of this project")
            return
        }
        Task { await performDeleteBatch(documents, libraryId: libraryId) }
    }

    /// One library's documents as one step named by how many went ("Move 3 Items to Trash").
    private func performDeleteBatch(_ documents: [Document], libraryId: UUID) async {
        guard let library = libraryManager.getLibrary(id: libraryId) else {
            logger.error("Could not find library for deletion")
            return
        }
        let clock = ContinuousClock()
        let started = clock.now
        sidebarRemoveRowsBeforeDelete(documents, from: library.documentStore)  // all go together (#6535)
        var deleted = 0
        do {
            try await UndoableChange.batch(
                documents,
                named: { UndoableChange.named("Move", count: $0, one: "Item to Trash", many: "Items to Trash") },
                service: library.actionsService, steps: windowState.steps,
                afterEach: { await library.documentStore.refresh() },  // after an undo or redo of the step
                change: { doc in
                    let auditId = try await library.actionsService.invokeAction(
                        name: "document.delete", params: DocumentDeleteActionParams(docId: doc.id)).auditId
                    deleted += 1
                    return [auditId]
                }
            )
            logger.info("Delete successful: \(documents.count) items in one step")
        } catch {
            logger.error("Failed to delete: \(error.localizedDescription)")
            deleteState.showError(message: error.localizedDescription)
        }
        // #6537: a begin line before each step that can stall; a begin with no "took" names the step that did.
        let batchMs = elapsedMs(clock.now - started)
        logger.info("⏱ delete batch: \(documents.count) item(s) took \(batchMs, format: .fixed(precision: 1))ms")
        rebuildCaches(for: libraryId)
        // A batch that failed part-way: the rows the engine kept come back.
        guard sidebarDeleteNeedsRefresh(deleted: deleted, asked: documents.count) else { return }
        logger.info("⏱ delete batch: \(deleted) of \(documents.count) deleted; refresh begins")
        let refreshStarted = clock.now
        await library.documentStore.refresh()
        let refreshMs = elapsedMs(clock.now - refreshStarted)
        logger.info("⏱ delete batch: refresh took \(refreshMs, format: .fixed(precision: 1))ms")
    }

    // Perform the actual deletion
    func performDeleteOne(item: SidebarItem) async {
        logger.info("performDelete for: \(item.name)")
        guard let libraryId = item.libraryId,
              let library = libraryManager.getLibrary(id: libraryId) else {
            logger.error("Could not find library for deletion")
            return
        }
        // #4805: read the neighbours BEFORE the row leaves the tree.
        let next = selectionAfterDelete(
            deleted: item.id, siblings: siblingIds(of: item, in: library), parent: parentId(of: item))
        let clock = ContinuousClock()
        let started = clock.now
        do {
            try await performDeleteAction(item.itemType, library: library)
            let acted = clock.now
            logger.info("Delete successful")
            rebuildCaches(for: libraryId)
            // #6537: where a delete spends its time, so a reload that never finishes shows which step stopped.
            let actionMs = elapsedMs(acted - started)
            let rebuildMs = elapsedMs(clock.now - acted)
            logger.info("""
                ⏱ delete action+refresh \(actionMs, format: .fixed(precision: 1))ms \
                rebuildCaches \(rebuildMs, format: .fixed(precision: 1))ms
                """)
            selectedItemId = selectedItemId == item.id ? next : nil
            deleteState.inheritedSelectionId = selectedItemId  // only a place to look until the next click (#6175)
        } catch {
            // Surface it. `DeleteStateManager` has carried a complete error
            // surface — `deleteErrorMessage`, `showingDeleteError`,
            // `showError(message:)` and a "Delete Failed" alert — with ZERO
            // callers, so every delete failure so far has been a log line
            // nobody reads while the row stayed put unexplained (#4454).
            logger.error("Failed to delete: \(error.localizedDescription)")
            deleteState.showError(message: error.localizedDescription)
        }
    }

    /// Ordered ids of the rows beside `item` (itself included); empty for non-documents.
    private func siblingIds(of item: SidebarItem, in library: LibraryManager.LibraryReference) -> [String] {
        guard case .document(let doc) = item.itemType else { return [] }
        let store = library.documentStore
        let siblings = doc.parentId.map { store.childrenCache[$0] ?? [] } ?? store.collections
        return siblings.map { SidebarDestination.document($0.id).serializedID }  // the rows' ids ("doc:<id>"), as `item.id`
    }

    private func parentId(of item: SidebarItem) -> String? {
        guard case .document(let doc) = item.itemType else { return nil }
        return doc.parentId.map { SidebarDestination.document($0).serializedID }
    }

    // Dispatches by item-type group — grouping keeps this switch's branch
    // count (and thus complexity) low; each group's real per-case logic
    // lives in its own helper below.
    private func performDeleteAction(
        _ itemType: SidebarItem.ItemType,
        library: LibraryManager.LibraryReference
    ) async throws {
        switch itemType {
        case .document(let doc):
            try await deleteDocumentItem(doc, library: library)
        case .savedSearch, .conversation, .workflow, .chain:
            try await deleteSimpleItem(itemType, library: library)
        case .schedule, .trigger, .batch:
            try await deleteAutomationItem(itemType, library: library)
        case .comparison, .activityRun, .folder, .libraryHeader:
            try rejectNondeletableItem(itemType)
        }
    }

    /// The delete's own audit row is the step (`undo.one-path.no-local-closures`, #5658): ⌘Z reverses it
    /// through the engine, which writes the inverse row, so Redo moves it to the Trash again. The old
    /// closure called `restoreDocument` behind the engine's back and had no redo.
    private func deleteDocumentItem(_ doc: Document, library: LibraryManager.LibraryReference) async throws {
        let clock = ContinuousClock()
        let started = clock.now
        sidebarRemoveRowsBeforeDelete([doc], from: library.documentStore)  // the row goes at once (#6535)
        logger.info("⏱ delete: engine call begins")
        do {
            try await UndoableChange.invoke(
                "document.delete", params: DocumentDeleteActionParams(docId: doc.id), named: "Move to Trash",
                service: library.actionsService, steps: windowState.steps,
                afterEach: { await library.documentStore.refresh() }  // after an undo or redo of the step
            )
        } catch {
            await library.documentStore.refresh()  // the engine kept it: the row comes back
            throw error
        }
        let invokeMs = elapsedMs(clock.now - started)
        logger.info("⏱ delete: engine call took \(invokeMs, format: .fixed(precision: 1))ms")
    }

    private func deleteSimpleItem(
        _ itemType: SidebarItem.ItemType,
        library: LibraryManager.LibraryReference
    ) async throws {
        switch itemType {
        case .savedSearch(let search):
            try await library.savedSearchService.deleteSavedSearch(search.id)
        case .conversation(let conversation):
            try await library.conversationService.deleteConversation(conversation.id)
        case .workflow(let workflow):
            try await library.workflowStore.deleteWorkflow(workflow.id)
        case .chain(let chain):
            try await library.chainService.deleteChain(chain.id)
        default:
            break
        }
    }

    private func deleteAutomationItem(
        _ itemType: SidebarItem.ItemType,
        library: LibraryManager.LibraryReference
    ) async throws {
        switch itemType {
        case .schedule(let schedule):
            try await library.automationService.deleteSchedule(scheduleId: schedule.scheduleId)
            await loadAutomationData()  // Refresh automation sidebar
        case .trigger(let trigger):
            try await library.automationService.deleteTrigger(triggerId: trigger.triggerId)
            await loadAutomationData()  // Refresh automation sidebar
        case .batch(let batch):
            try await library.batchService.deleteBatch(batchId: batch.batchId)
            await loadActivityData()  // Refresh unified activity sidebar
        default:
            break
        }
    }

    /// Reached only if a type whose `canBeDeleted` is false somehow arrives
    /// here. It THROWS rather than logs (rule zero): swallowing an action the
    /// user explicitly confirmed is how #4454 stayed invisible — the delete was
    /// never issued, `performDelete` reported "Delete successful" anyway, and
    /// the only evidence was a log line. Now it lands in the Delete Failed
    /// alert instead.
    private func rejectNondeletableItem(_ itemType: SidebarItem.ItemType) throws -> Never {
        logger.warning("Refusing delete for non-deletable item type: \(String(describing: itemType))")
        throw SidebarDeleteError.notDeletable
    }
}

/// Finder rule (#4805, `sidebar-crud`): after deleting the selected row, select the next
/// sibling, else the previous, else the parent, else nothing. `siblings` is the ordered
/// list INCLUDING `deleted`, read before the delete.
func selectionAfterDelete(deleted: String, siblings: [String], parent: String?) -> String? {
    guard let index = siblings.firstIndex(of: deleted) else { return parent }
    if index + 1 < siblings.count { return siblings[index + 1] }
    if index > 0 { return siblings[index - 1] }
    return parent
}
