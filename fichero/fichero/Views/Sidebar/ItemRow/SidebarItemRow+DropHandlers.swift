import OSLog
import SwiftUI
import UniformTypeIdentifiers

extension SidebarItemRow {
    // MARK: - NSItemProvider-based file drop (preserves folder URLs, #587)

    /// Handles `.onDrop(of: [.fileURL])` — the NSItemProvider-based API.
    ///
    /// The Transferable-based `.dropDestination(for: URL.self)` unwraps a
    /// Finder folder drag into individual child-file URLs (the Transferable
    /// protocol expects URL to be a file resource). With NSItemProvider we
    /// get whatever the drag source contributed — for a folder drag, that's
    /// one provider holding the folder URL intact. `importService.importFiles`
    /// then correctly detects `isDirectory` and recurses.
    ///
    /// Closure returns `true` immediately while URLs load asynchronously; the
    /// actual import fires from within the Task so the drop destination
    /// contract (sync-return `Bool`) stays honored.
    func handleProvidersDrop(
        _ providers: [NSItemProvider],
        targetFolder: SidebarItem?
    ) -> Bool {
        sidebarRowLogger.debug(
            "handleProvidersDrop: \(providers.count) provider(s), target=\(targetFolder?.name ?? "root")"
        )
        guard !providers.isEmpty else {
            sidebarRowLogger.warning("  no providers")
            return false
        }
        Task {
            var stableURLs: [URL] = []
            var tempURLs: [URL] = []
            for (idx, provider) in providers.enumerated() {
                if let url = try? await Self.loadAnyFileURL(from: provider) {
                    sidebarRowLogger.debug("  [\(idx)] loaded URL: \(url.lastPathComponent)")
                    // URLs from loadFileRepresentation land in a fichero-drop-UUID temp dir
                    // that macOS cleans up after the drop; they must be COPY-ingested so the
                    // backend moves them to permanent library storage before the dir disappears.
                    if isExternalDropStagedURL(url) {
                        tempURLs.append(url)
                    } else {
                        stableURLs.append(url)
                    }
                } else {
                    let utis = provider.registeredTypeIdentifiers.joined(separator: ", ")
                    sidebarRowLogger.warning("  [\(idx)] URL load failed for provider with UTIs: [\(utis)]")
                }
            }
            guard !stableURLs.isEmpty || !tempURLs.isEmpty else {
                // #4459: the OS was already told the drop was accepted (sync
                // return) — a silent `return` would vanish the file with no
                // explanation. Say so where the user looks.
                sidebarRowLogger.warning("  all URL loads failed — import won't fire")
                await MainActor.run {
                    sidebarState.dropErrorMessage = "Couldn't read the dropped item(s). Nothing was imported."
                }
                return
            }
            if !stableURLs.isEmpty {
                _ = handleExternalFileDrop(urls: stableURLs, targetFolder: targetFolder, mode: .link)
            }
            if !tempURLs.isEmpty {
                sidebarRowLogger.debug("  \(tempURLs.count) temp-copy URL(s) → importing as COPY")
                _ = handleExternalFileDrop(urls: tempURLs, targetFolder: targetFolder, mode: .copy)
            }
        }
        return true
    }

    /// Load a file URL from an NSItemProvider using whichever API works
    /// for the provider's advertised UTIs (#4184: extracted to
    /// `ExternalFileDropLoader` so the root content-pane drop target
    /// shares the SAME fallback chain instead of a weaker one).
    static func loadAnyFileURL(from provider: NSItemProvider) async throws -> URL {
        try await ExternalFileDropLoader.loadAnyFileURL(from: provider)
    }

    /// Which parent each dropped URL imports under. An explicit folder target
    /// takes everything; a root-level drop goes to the ROOT, except that loose
    /// files still honour a root "Inbox" folder the USER made. Nothing creates
    /// one (ruling 2026-08-31), so `inboxId` is usually nil.
    private func externalDropBatches(
        fileURLs: [URL], targetFolder: SidebarItem?
    ) -> [LibraryRootImportBatch] {
        if let targetFolder,
           case .document(let doc) = targetFolder.itemType,
           doc.docType == .folder {
            return [LibraryRootImportBatch(parentId: doc.id, urls: fileURLs)]
        }
        let inboxId = documentStore?.collections.first(where: {
            $0.name == "Inbox" && $0.parentId == nil && $0.docType == .folder
        })?.id
        return libraryRootImportBatches(
            urls: fileURLs, inboxId: inboxId, isDirectory: libraryDropURLIsDirectory
        )
    }

    func handleExternalFileDrop(urls: [URL], targetFolder: SidebarItem?, mode: IngestMode = .link) -> Bool {
        guard let importService else {
            sidebarRowLogger.warning("External drop rejected: no import service for library")
            return false
        }

        let fileURLs = urls.filter { $0.isFileURL }
        guard !fileURLs.isEmpty else {
            sidebarRowLogger.warning("External drop rejected: no file URLs")
            return false
        }
        let temporaryDirectories = externalDropTemporaryDirectories(for: fileURLs)

        let batches = externalDropBatches(fileURLs: fileURLs, targetFolder: targetFolder)

        Task {
            defer {
                for tempDir in temporaryDirectories {
                    try? FileManager.default.removeItem(at: tempDir)
                }
            }
            // Clear any stale drop-error banner before this import so a prior
            // failure doesn't linger over a now-successful drop (#2384; matches
            // the move paths that clear at start).
            await MainActor.run { sidebarState.dropErrorMessage = nil }
            do {
                // Outcomes merge ACROSS batches and report once below (#3276).
                // Not throwing only ever meant "not EVERYTHING failed", so a
                // ten-file drop that lost three looked clean.
                var outcomes: [ImportOutcome] = []
                for batch in batches {
                    outcomes.append(try await importService.importFiles(
                        batch.urls,
                        mode: mode,
                        parentId: batch.parentId
                    ))
                    let target = batch.parentId.map { "folder \($0)" } ?? "library root"
                    sidebarRowLogger.debug(
                        "Imported \(batch.urls.count) external file(s) to \(target)"
                    )
                }
                // The engine emits a per-file ``document.created`` change event
                // as each file is ingested, so the DocumentStore patches the
                // sidebar incrementally while the import runs (#4065). This
                // trailing refresh is the prompt completion signal the store
                // observes even if a per-file event was lost in flight, and
                // replaces the old double-refresh + 500ms sleep that made the
                // sidebar lag the spinner stop (#4067). ONLY when live
                // delivery is down (#24): a connected stream already spliced
                // every created row in place, and the full refresh was the
                // wholesale sidebar rebuild Daniel reported.
                await documentStore?.refreshUnlessLiveDelivery(
                    streamConnected: library?.changeStream.isConnected ?? false
                )
                if let message = ImportOutcome.merged(outcomes).partialFailureMessage {
                    sidebarRowLogger.error("External drop imported partially: \(message)")
                    await MainActor.run { sidebarState.dropErrorMessage = message }
                }
            } catch {
                sidebarRowLogger.error("External drop import failed: \(error.localizedDescription)")
                // Surface the failure to the user, not just the log — a file drop
                // that silently fails to import must not look like it was added
                // (#2384 acceptance: "the UI reports the failure and does not
                // pretend the file was added"). Uses the same `dropErrorMessage`
                // sidebar surface as the move-failure paths (#2344), for one
                // consistent drop-error banner.
                await MainActor.run { sidebarState.dropErrorMessage = error.localizedDescription }
            }
        }

        return true
    }

    // `handleDropBesideItem` / `performTransactionalSiblingReparent` are
    // DELETED (modifier-grammar audit 2026-08-04): zero callers — the
    // insertion-line path (`handleNonMoveInsertion` +
    // `sidebarApplyInsertionDropOperation`) superseded them, WITH the
    // Finder modifier grammar this always-move path silently lacked. A
    // scope-shaped path with no trigger is a loaded gun (the
    // `runWorkflowOnCollection` lesson, #4396).

    func handleDropIntoFolder(itemIDs: [String], targetFolder: SidebarItem) -> Bool {
        sidebarRowLogger.debug(" ========== DROP STARTED ==========")
        sidebarRowLogger.debug(" handleDropIntoFolder called with \(itemIDs.count) items onto \(targetFolder.name)")
        sidebarRowLogger.debug("Item IDs: \(itemIDs)")
        sidebarRowLogger.debug("Target folder ID: \(targetFolder.id)")
        // Identity only — describing itemType embeds the whole Document,
        // pageContent included (the privacy/stall class fixed 2026-08-10).
        sidebarRowLogger.debug("Target folder: \(targetFolder.id) \(targetFolder.name)")

        // #585 / sidebar plan Step 9: accept any folder row as a drop target
        // (document folders, search folders, workflow folders, chat folders).
        // `SidebarItem.folderKind` returns the enum kind the target accepts
        // and nil for anything that isn't a folder.
        guard let targetKind = targetFolder.folderKind else {
            sidebarRowLogger.warning("Drop rejected: target \(targetFolder.name) is not a folder")
            return false
        }

        sidebarRowLogger.debug("Target \(targetFolder.name) is a \(String(describing: targetKind)) folder")

        var movedCount = 0
        var asyncOps: [(SidebarDropOperation, String)] = []
        var moveIds: [String] = []
        var skips = SidebarDropSkipSummary()
        // Sampled ONCE at the drop moment: ⌥-drop copies document payloads,
        // ⌘⌥-drop makes aliases at the target (Finder modifier grammar).
        let modifiersAtDrop = SidebarDropModifiers.current()
        // Another project's items onto this folder: a transfer (move, ⌥ copy, ⌘⌥ refused), not a move here
        // (#2397, `transfer.app.drop-checks-project`).
        if targetKind == .document, windowState.projectTransfer.beginIfAcrossProjects(
            prefixedIds: itemIDs, operation: sidebarDropOperation(modifiers: modifiersAtDrop, kind: .document),
            into: library, parentId: extractActualId(from: targetFolder.id),
            openLibraries: LibraryManager.shared.openLibraries
        ) {
            return true
        }
        // The Inbox drag sentinel is an empty id — never a real row, so it
        // must not count as a "skipped item" in the user-facing summary.
        for itemID in itemIDs where !itemID.isEmpty {
            switch processFolderDropItem(
                itemID,
                targetKind: targetKind,
                targetFolder: targetFolder,
                modifiers: modifiersAtDrop,
                skips: &skips
            ) {
            case .moved:
                movedCount += 1
            case .asyncOp(let operation, let bareId):
                asyncOps.append((operation, bareId))
            case .moveDocument(let bareId):
                moveIds.append(bareId)
            case .skipped:
                break
            }
        }
        finishFolderDrop(
            targetFolder: targetFolder,
            movedCount: movedCount,
            moveIds: moveIds,
            asyncOps: asyncOps,
            skips: skips
        )
        sidebarRowLogger.debug(" ========== DROP COMPLETED ==========")
        return true
    }

    /// The banner reports REAL outcomes: moves are optimistic (as they always
    /// were), but copies/aliases are awaited before anything claims success —
    /// a review finding: the old banner counted dispatched Tasks as applied,
    /// then contradicted itself when they failed.
    private func finishFolderDrop(
        targetFolder: SidebarItem,
        movedCount: Int,
        moveIds: [String],
        asyncOps: [(SidebarDropOperation, String)],
        skips: SidebarDropSkipSummary
    ) {
        let folderId = extractActualId(from: targetFolder.id)
        Task {
            var applied = movedCount
            var failed = 0
            // Every dragged document in ONE audited move batch: one undo step for the whole selection (#6543).
            let moved = await moveDroppedItems(moveIds, folderId: folderId)
            applied += moved
            failed += moveIds.count - moved
            // Every ⌥-dragged document in ONE audited copy batch: one undo step (#6543).
            let copyIds = asyncOps.filter { $0.0 == .copy }.map(\.1)
            let copied = await copyDroppedItems(copyIds, folderId: folderId)
            applied += copied
            failed += copyIds.count - copied
            for (operation, bareId) in asyncOps where operation == .alias {
                if await aliasDocumentIntoFolder(documentId: bareId, folderId: folderId) {
                    applied += 1
                } else {
                    failed += 1
                }
            }
            if let message = sidebarDropOutcomeMessage(
                applied: applied, failed: failed, skips: skips
            ) {
                // Keep the last specific executor error visible alongside the
                // aggregate ("... 2 failed. <reason>").
                let specific = failed > 0 ? sidebarState.dropErrorMessage : nil
                await MainActor.run {
                    sidebarState.dropErrorMessage = [message, specific]
                        .compactMap { $0 }
                        .joined(separator: " ")
                }
            }
        }
    }

    /// Move the dragged ids into the folder as one batch; how many moved. A failure is shown in words.
    private func moveDroppedItems(_ ids: [String], folderId: String) async -> Int {
        guard !ids.isEmpty else { return 0 }
        guard let library else {
            DragDropLog.refused("sidebar-row-move", reason: "no library bound to this window (folder \(folderId))")
            return 0
        }
        switch await moveLibraryItemsIntoFolder(ids, folderId: folderId, library: library, steps: windowState.steps) {
        case .applied:
            return ids.count
        case .failed(let reason):
            sidebarRowLogger.error("Move failed: \(reason)")
            sidebarState.dropErrorMessage = reason
            return 0
        }
    }

    /// Copy the ⌥-dragged ids into the folder as one batch; how many copies were made. A failure is shown in words.
    private func copyDroppedItems(_ ids: [String], folderId: String) async -> Int {
        guard !ids.isEmpty else { return 0 }
        guard let library else {
            DragDropLog.refused("sidebar-row-copy", reason: "no library bound to this window (folder \(folderId))")
            return 0
        }
        let outcome = await copyLibraryItemsIntoFolder(ids, folderId: folderId, library: library, steps: windowState.steps)
        await library.documentStore.refresh()
        if let reason = outcome.failure {
            sidebarRowLogger.error("⌥-copy failed: \(reason)")
            sidebarState.dropErrorMessage = reason
        }
        return outcome.copied
    }

    enum FolderDropItemOutcome {
        case moved
        case asyncOp(SidebarDropOperation, bareId: String)
        case moveDocument(bareId: String)
        case skipped
    }

    /// Validate one dropped item against the target: moves dispatch
    /// optimistically (.moved); copies/aliases are RETURNED for the caller's
    /// aggregate Task so the summary can report real outcomes; skip reasons
    /// accumulate in `skips`.
    private func processFolderDropItem(
        _ itemID: String,
        targetKind: SidebarItemKind,
        targetFolder: SidebarItem,
        modifiers: SidebarDropModifiers,
        skips: inout SidebarDropSkipSummary
    ) -> FolderDropItemOutcome {
        let sourceKind = SidebarItemKind(prefixedId: itemID)
        sidebarRowLogger.debug(" Processing drop of item ID: \(itemID) (kind=\(String(describing: sourceKind)))")

        // Cross-section drops aren't meaningful — e.g. dropping a
        // document onto a search folder has no backend contract.
        guard sourceKind == targetKind else {
            skips.crossSection += 1
            return .skipped
        }
        // #4980: refused at validation, before any move is attempted — the
        // shared self-check every drop site uses (see SidebarDropFeedback).
        // The summary names it ("can’t be moved into itself", #6543).
        guard !sidebarDropIsSelfTarget(draggedId: itemID, targetId: targetFolder.id) else {
            skips.selfDrop += 1
            DragDropLog.refused("sidebar-row", reason: "'\(itemID)' dropped onto itself — refused")
            return .skipped
        }
        if isDescendant(targetFolder.id, of: itemID) {
            skips.circular += 1
            DragDropLog.refused(
                "sidebar-row",
                reason: "'\(itemID)' would nest folder '\(targetFolder.id)' inside itself — refused"
            )
            return .skipped
        }

        let operation = sidebarDropOperation(modifiers: modifiers, kind: sourceKind)
        switch operation {
        case .copy, .alias:
            sidebarRowLogger.debug(" modifier-drop (\(String(describing: operation))): \(itemID) → \(targetFolder.id)")
            return .asyncOp(operation, bareId: extractActualId(from: itemID))
        case .move:
            sidebarRowLogger.debug(" Validation passed, routeMove \(itemID) → \(targetFolder.id)")
            if sourceKind == .document { return .moveDocument(bareId: extractActualId(from: itemID)) }
            Task {
                await routeMove(itemId: itemID, targetFolder: targetFolder)
            }
            return .moved
        }
    }

}
