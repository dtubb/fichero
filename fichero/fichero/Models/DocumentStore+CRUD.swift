import FicheroAPIClient
import Foundation
import OSLog

// MARK: - CRUD Operations

extension DocumentStore {

    /// Create a new collection (deprecated - use createFolder instead).
    func createCollection(name: String) async throws -> Document {
        try await createFolder(name: name, parentId: nil)
    }

    /// Create a new folder.
    func createFolder(name: String, parentId: String? = nil) async throws -> Document {
        // Generated create_document op via the typed service (#3030); createCollection
        // posts docType .folder, matching the old hand-rolled DocumentCreateRequest.
        let folder = try await documentService.createCollection(name: name, parentId: parentId)

        insertCreatedFolder(folder)
        return folder
    }

    /// The one row a new folder adds, spliced under its parent in place (#4824): the root list, or the parent's
    /// loaded children. No reload of any level.
    func insertCreatedFolder(_ folder: Document) {
        spliceDocument(folder)
        publish(.collectionsUpdated(collections))
    }

    /// Load all workspace documents (is_workspace == true) for the Workspaces
    /// section (#1617).
    func loadWorkspaces() async {
        do {
            workspaces = try await documentService.getWorkspaces()
        } catch {
            if error.isCancellationError { return }   // superseded — not a failure
            logger.error("Failed to load workspaces: \(error.localizedDescription)")
        }
    }

    /// Create a new workspace: make a folder, then flag it `is_workspace` via
    /// the workspace PATCH. An empty body only sets the flag — curated_items
    /// stay empty until the user adds aliases (#1617). #4705 "5a"/#4812:
    /// `parentId` REUSES `createFolder`'s own placement contract (nest into
    /// the given parent, library root when nil) rather than always landing
    /// at root — a workspace is an ordinary folder, so it follows the same
    /// placement rule `handleCreateNewFolder` already gives every other
    /// folder (sidebar-crud's → `create.folder.lands-under-context`). The
    /// marker PATCH is keyed on the created folder's own id, so honoring a
    /// non-root `parentId` here needs no separate server-side wiring — it is
    /// the SAME `createFolder` call every other folder already uses.
    @discardableResult
    func createWorkspace(name: String, parentId: String? = nil) async throws -> Document {
        let folder = try await createFolder(name: name, parentId: parentId)
        try await documentService.markAsWorkspace(folderId: folder.id)
        return folder
    }

    /// Rename a document.
    func renameDocument(_ document: Document, to newName: String) async throws -> Document {
        let updated = try await documentService.updateDocument(document.id, name: newName)

        // Update local state
        updateLocal(updated)

        // Publish change
        publish(.documentsUpdated(collections))

        return updated
    }

    /// Rename document by ID (for non-document items like searches, chats, workflows)
    func renameDocumentById(_ id: String, to newName: String) async throws -> Document {
        let updated = try await documentService.updateDocument(id, name: newName)
        // Reload collections to refresh UI
        await loadCollections()
        return updated
    }

    /// Move a document to a new parent.
    func moveDocument(_ documentId: String, toParent parentId: String?) async throws -> Document {
        // A move that moves nothing must not write: every move is an audited action (change
        // event, audit row), and a phantom "moved" entry in a research library's record is worse
        // than none. Every caller (drag, the Move to Folder menu, Library cell drop) lands here.
        // ponytail: trusts the cached parent; a stale cache would skip a real move, and the
        // change stream keeps the cache live, so a re-drop after refresh moves it.
        if let current = resolveDocument(documentId), current.parentId == parentId {
            logger.info("Skipped move of \(documentId): already in parent \(parentId ?? "nil (root)")")
            return current
        }
        logger.info("Moving \(documentId) to parent: \(parentId ?? "nil (root)")")

        // Generated move_document op via the typed service (#3030).
        let updated = try await documentService.moveDocument(documentId, to: parentId)

        logger.info("Response: \(updated.name), parent_id: \(updated.parentId ?? "nil")")

        // Update in-place (updates the document in collections, cache, etc.)
        updateLocal(updated)

        logger.info("Moved document: \(updated.name) to parent: \(parentId ?? "root")")

        // Publish change - this triggers PassthroughSubject for any subscribers
        publish(.documentsUpdated(collections))

        return updated
    }

    /// Show a move the engine already made (the audited `document.move` action) without a reload:
    /// the cached row takes its new parent in every cache. False = the row is in no cache, so the
    /// caller refreshes once.
    @discardableResult
    func applyMoveLocally(_ documentId: String, toParent parentId: String?) -> Bool {
        guard var moved = resolveDocument(documentId) else { return false }
        moved.parentId = parentId
        updateLocal(moved)
        publish(.documentsUpdated(collections))
        return true
    }

    /// Persist a new sort order for a set of sibling documents.
    ///
    /// The backend's `POST /documents/reorder` route accepts an ordered
    /// list of document IDs and assigns `sort_order = index` to each.
    /// The Swift-side `sortOrder` field (#572) then drives
    /// `SidebarItemBuilder.childOrder` on the next rebuild so the
    /// sidebar displays the new order.
    ///
    /// Used by the between-row drop handler (#580 spacer-row approach)
    /// so drops onto the blue insertion line reorder siblings within
    /// their parent folder.
    func reorderDocuments(_ idsInOrder: [String]) async throws {
        logger.info("Reordering \(idsInOrder.count) documents")
        try await documentService.reorderDocuments(idsInOrder)
        await refresh()
    }

    /// Optimistic, observer-driven reorder for a set of sibling documents.
    ///
    /// Mutates `sortOrder` in every local cache in-place so the sidebar's
    /// `SidebarItemBuilder.childOrder` comparator produces the new order
    /// on the very next render pass. This satisfies SwiftUI's `.onMove`
    /// contract — which expects the data source to reflect the move
    /// synchronously — without requiring a `@State` shadow in the view.
    ///
    /// The backend persist fires asynchronously afterwards. On success,
    /// the trailing `refresh()` in `reorderDocuments` pulls server state,
    /// which will match what we just wrote locally — no visual change.
    /// On failure, `refresh()` in the catch block overwrites our
    /// optimistic write with the server's canonical order and the
    /// sidebar snaps back.
    ///
    /// Used by #607 sidebar folder reorder via native `.onMove` insertion
    /// lines — see SidebarItemRow.childrenList.
    func reorderChildrenOptimistically(orderedIds: [String]) {
        for (index, id) in orderedIds.enumerated() {
            if let idx = collections.firstIndex(where: { $0.id == id }) {
                collections[idx].sortOrder = index
            }
            if let idx = currentDocuments.firstIndex(where: { $0.id == id }) {
                currentDocuments[idx].sortOrder = index
            }
            for parentId in childrenCache.keys {
                if let idx = childrenCache[parentId]?.firstIndex(where: { $0.id == id }) {
                    childrenCache[parentId]?[idx].sortOrder = index
                }
            }
        }
        Task {
            do {
                try await reorderDocuments(orderedIds)
            } catch {
                if error.isCancellationError { return }   // superseded — not a failure, don't revert
                logger.error("reorderDocuments failed — reverting: \(error.localizedDescription)")
                await refresh()
            }
        }
    }
}
