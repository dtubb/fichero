import FicheroAPIClient
import Foundation
import OSLog

// MARK: - Helpers

extension DocumentStore {

    /// Update a document in all local caches.
    ///
    /// Handles the cross-folder move case: if the document's `parentId`
    /// no longer matches the currently-viewed `selectedCollection`, it
    /// must be REMOVED from `currentDocuments` — not just replaced in
    /// place — or the grid keeps showing a document that now lives
    /// somewhere else. Same logic for `childrenCache` buckets: the
    /// document only belongs in the bucket whose key equals its new
    /// `parentId`.
    func updateLocal(_ document: Document) {
        // Update in collections.
        if let index = collections.firstIndex(where: { $0.id == document.id }) {
            collections[index] = document
        }

        // Sync currentDocuments with the new parentId:
        //   - if it now belongs to the viewed folder, replace in place;
        //   - if not, remove it so the grid no longer shows it.
        let viewedFolderId = selectedCollection?.id
        if document.parentId == viewedFolderId {
            if let index = currentDocuments.firstIndex(where: { $0.id == document.id }) {
                currentDocuments[index] = document
            }
        } else {
            currentDocuments.removeAll { $0.id == document.id }
        }

        // Update / re-bucket the childrenCache. Remove from every bucket
        // that isn't the document's current parent; insert-or-replace in
        // the bucket that is.
        for parentId in childrenCache.keys {
            if parentId == document.parentId {
                if let index = childrenCache[parentId]?.firstIndex(where: { $0.id == document.id }) {
                    childrenCache[parentId]?[index] = document
                } else {
                    childrenCache[parentId]?.append(document)
                }
            } else {
                childrenCache[parentId]?.removeAll { $0.id == document.id }
            }
        }

        // Update selection if needed.
        if selectedCollection?.id == document.id {
            selectedCollection = document
        }
        if selectedDocument?.id == document.id {
            selectedDocument = document
        }

        // `childrenCache` is @ObservationIgnored: a row held only there (inside an expanded sidebar folder)
        // changes nothing the sidebar observes, so a rename or move showed no change (#7204). `revision` is
        // the observable proxy for it, as in the change-stream splice.
        revision += 1
    }

    /// Replace a document in all caches without folder-membership checks.
    ///
    /// Use this for content-only updates (page_content, metadata) where the
    /// document's location hasn't changed. Unlike updateLocal(), this never
    /// removes the document from currentDocuments based on parentId — that
    /// removal logic exists only for cross-folder move operations.
    func refreshLocalContent(_ document: Document) {
        if let index = collections.firstIndex(where: { $0.id == document.id }) {
            collections[index] = document
        }
        if let index = currentDocuments.firstIndex(where: { $0.id == document.id }) {
            currentDocuments[index] = document
        }
        for parentId in childrenCache.keys {
            if let index = childrenCache[parentId]?.firstIndex(where: { $0.id == document.id }) {
                childrenCache[parentId]?[index] = document
            }
        }
        // The outline cache too: `resolveDocument` reads it last, and a copy left there gave back the old metadata,
        // so a source's Show Image read back as it was before the toggle (#6657).
        // (`Document`'s `==` compares ids, so a copy is replaced wherever the id appears, never compared.)
        let holds: (Document) -> Bool = { $0.id == document.id }
        for (key, entry) in outlineCache
        where holds(entry.document) || entry.ancestors.contains(where: holds) || entry.children.contains(where: holds) {
            let replace: (Document) -> Document = { holds($0) ? document : $0 }
            outlineCache[key] = DocumentOutline(
                ancestors: entry.ancestors.map(replace), document: replace(entry.document),
                children: entry.children.map(replace)
            )
        }
        if selectedDocument?.id == document.id {
            selectedDocument = document
        }
        if selectedCollection?.id == document.id {
            selectedCollection = document
        }
    }

    /// The version the next text save sends (#5348): the newer of the last save's and the editor's copy; none after a
    /// refusal, because then the save is the person's choice to replace the other Mac's text.
    func versionForNextTextSave(_ id: String, seen: Date) -> Date? {
        if pageContentReplacing.remove(id) != nil { return nil }
        // The newer of the two: a save of this text moves the version on, and a rename or metadata edit on this Mac
        // moves the editor's own copy on, so neither is read as another Mac's change.
        guard let saved = pageContentVersions[id] else { return seen }
        return max(saved, seen)
    }

    func textSaveWasRefused(_ id: String) {
        pageContentReplacing.insert(id)
    }

    /// One text save (#5348). The version is read here, inside the store's save task, after any earlier save of this
    /// document has finished. A refusal copies the person's text to the clipboard so it is never lost.
    func updateText(_ id: String, content: String, seen: Date, service: DocumentService) async throws -> Document {
        let expected = versionForNextTextSave(id, seen: seen)
        do {
            return try await service.updateDocument(id, pageContent: content, expectedUpdatedAt: expected)
        } catch DocumentServiceError.stale {
            PlatformPasteboard.writeString(content)
            textSaveWasRefused(id)
            throw DocumentServiceError.stale
        }
    }

    /// Persist a document's `page_content` via a STORE-OWNED task that runs to
    /// completion regardless of view lifecycle.
    ///
    /// The Content-tab editor lives in a SwiftUI view (`ArtifactPanel`) whose
    /// debounced and on-blur saves run inside view-owned `Task`s. When that view
    /// re-renders, loses focus, or the document selection changes, SwiftUI
    /// cancels those tasks — and because the `updateDocument` PUT used to run
    /// *inside* them, the in-flight request was cancelled mid-flight
    /// (NSURLError -999, #2466; same family as the old page-content bug #175).
    ///
    /// By owning the `Task` here and awaiting its `.value` — which does NOT
    /// forward the caller's cancellation to an unstructured child task — a view
    /// re-render/blur can no longer abort the save. Saves for the same document
    /// are serialized so the most-recent edit lands last and concurrent PUTs
    /// never interleave. A genuine save failure is still surfaced (returned as a
    /// user-facing string); only the spurious cancellation is eliminated.
    ///
    /// - Parameters:
    ///   - documentId: The document whose `page_content` is being saved.
    ///   - save: The actual persistence work (the OpenAPI `updateDocument` PUT),
    ///           returning the updated `Document`. Injectable for testing.
    /// - Returns: `nil` on success, or a user-facing error string on failure.
    @discardableResult
    func savePageContent(
        documentId: String,
        perform save: @escaping @Sendable () async throws -> Document
    ) async -> String? {
        // Capture any earlier save of this document so we can wait for it first.
        let previous = pageContentSaveTasks[documentId]
        let task = Task { @MainActor [weak self] () -> String? in
            // Let the prior save of this document finish before issuing ours so
            // the last edit wins. We deliberately ignore its outcome and any
            // cancellation of it.
            _ = await previous?.value
            // Mark this as our own write BEFORE the PUT so the change-stream
            // echo — which the backend emits the moment it processes the PUT,
            // and which can race ahead of this task returning — is recognised
            // and dropped (#2478). Recorded even on failure; a stale marker just
            // expires via `ownWriteEchoWindow`.
            self?.markOwnWrite(documentId)
            do {
                let updated = try await save()
                self?.pageContentVersions[documentId] = updated.updatedAt
                self?.refreshLocalContent(updated)
                return nil
            } catch {
                return error.localizedDescription
            }
        }
        pageContentSaveTasks[documentId] = task
        let result = await task.value
        // Only clear if a newer save hasn't already replaced us.
        if pageContentSaveTasks[documentId] == task {
            pageContentSaveTasks[documentId] = nil
        }
        return result
    }

    // MARK: - Self-echo suppression (#2478 / #2479)

    /// Record that this device just wrote `documentId`, so the change-stream
    /// echo of that write can be dropped instead of triggering a redundant
    /// re-fetch + re-splice (which resets the page editor — #2478).
    func markOwnWrite(_ documentId: String) {
        recentOwnWrites[documentId] = Date()
    }

    /// Returns true (and consumes the marker) if `documentId` is the echo of a
    /// write this device just made. A genuine update from another device has no
    /// fresh marker and returns false, so it still applies in place (#2479).
    /// Expired markers are treated as not-ours and pruned.
    func consumeOwnWriteEcho(_ documentId: String) -> Bool {
        guard let writtenAt = recentOwnWrites[documentId] else { return false }
        recentOwnWrites[documentId] = nil
        return Date().timeIntervalSince(writtenAt) <= ownWriteEchoWindow
    }

    // MARK: - Active page-edit flush (#2476)

    /// Register the focused page-content editor's flush so an external
    /// navigation can persist its in-flight edit before the document changes.
    func registerActivePageEdit(_ flush: @escaping @MainActor () async -> Void) {
        activePageEditFlush = flush
    }

    /// Clear the registered flush (editor blurred away / disappeared).
    func unregisterActivePageEdit() {
        activePageEditFlush = nil
    }

    /// Persist the focused page-content editor's in-flight edit, if any. Call
    /// this BEFORE switching the focused document (image prev/next) or the
    /// inspector tab so the edit isn't lost when the editor reseeds (#2476).
    func flushActivePageEdit() async {
        await activePageEditFlush?()
    }

    /// Clear all cached data.
    func clearCache() {
        childrenCache.removeAll()
    }
}
