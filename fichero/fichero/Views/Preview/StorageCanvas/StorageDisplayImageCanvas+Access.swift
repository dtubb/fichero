import SwiftUI

/// Folder access for an original the storage canvas could not open (#7038, #5535).
extension StorageDisplayImageCanvas {
    /// Grant Access alone when the original is refused for its folder; else Retry.
    @ViewBuilder
    var failureButtons: some View {
        if let folderAccess {
            Button(folderAccess.buttonTitle) { grantFolderAccess(folderAccess) }
        } else {
            Button("Retry") { retryOriginal() }
        }
    }

    /// The File > Grant Folder Access panel, opened at the folder, then the open is tried again.
    private func grantFolderAccess(_ access: SourceFolderAccess) {
        #if os(macOS)
        let request = LibraryAccessGrant.Request(sourceFolder: access.folder)
        FolderAccessManager.shared.requestFolderAccess(request: request) { granted in
            guard granted else { return }
            Task { await loadImage() }
        }
        #endif
    }

    /// The path of the shown document's original, from the lists the window holds.
    var sourcePath: String? {
        guard let store = documentStore else { return nil }
        let candidates = store.currentDocuments + store.collections + [store.selectedDocument].compactMap { $0 }
        return candidates.first(where: { $0.id == documentId })?.path
    }

    /// A display 404 for a linked source usually means the sandboxed engine
    /// has no grant for the source's folder ("No source found",
    /// has_bookmark=False) — so ask for it RIGHT HERE instead of leaving the
    /// user to discover File ▸ Grant Folder Access… (user, 2026-08-21:
    /// "can't we ask for folder access directly if it's needed?"). At most
    /// one panel per folder per run; a fresh grant reaches the running
    /// engine, so the retry succeeds without a relaunch.
    func promptForSourceAccessIfMissing() {
        promptForSourceAccess(force: false)
    }

    /// The banner's Retry: an explicit click always offers the folder picker
    /// when access is missing (bypassing the once-per-folder prompt guard),
    /// then reloads — with access already in hand it just reloads.
    func retryOriginal() {
        promptForSourceAccess(force: true)
        Task { await loadImage() }
    }

    private func promptForSourceAccess(force: Bool) {
        #if os(macOS)
        guard let sourcePath, !sourcePath.isEmpty, Self.offersFolderPicker(after: loadError) else { return }
        // A moved original asks once for the PROJECT's originals (#5535); a folder panel only for an unreadable file.
        if let originals = windowState?.library?.originalsStore, originals.isMissing(documentId) {
            originals.askOnce(force: force)
            return
        }
        FolderAccessManager.shared.promptForSource(path: sourcePath, force: force) { granted in
            guard granted else { return }
            Task { await loadImage() }
        }
        #endif
    }

    /// A drive that is not connected is not a folder to pick (#6306): the words say which drive, and Retry reloads
    /// once it is plugged in.
    static func offersFolderPicker(after error: Error?) -> Bool {
        guard let error, case StorageServiceError.originalUnreachable(let unreachable) = error else { return true }
        return !unreachable.driveIsNotConnected
    }
}
