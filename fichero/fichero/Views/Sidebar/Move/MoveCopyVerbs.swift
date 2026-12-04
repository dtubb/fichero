import Foundation
import SwiftUI

/// What the menus act on: the selection's ids, the folders to offer, and the one function that does it.
struct MoveCopyVerbs: Equatable {
    var ids: [String]
    /// Built when a menu opens, not when the pane redraws: walking the cached tree is not free.
    var folders: @MainActor () -> MoveCopyFolders
    var run: @MainActor (MoveCopyOperation, MoveCopyDestination) -> Void

    static func == (lhs: Self, rhs: Self) -> Bool { lhs.ids == rhs.ids }

    /// The verbs for `ids` in `library`; `report` receives the words of a refusal or failure.
    @MainActor
    static func make(
        ids: [String], libraryId libraryUUID: UUID, library: LibraryManager.LibraryReference, steps: WindowSteps?,
        report: @escaping @MainActor (String) -> Void
    ) -> MoveCopyVerbs {
        let libraryId = libraryUUID.uuidString
        let folders: @MainActor () -> MoveCopyFolders = {
            MoveCopyFolders.make(
                documents: sidebarAllCachedDocuments(in: library.documentStore),
                recentIds: RecentMoveFolders.ids(libraryId: libraryId)
            )
        }
        return MoveCopyVerbs(ids: ids, folders: folders) { operation, destination in
            Task { @MainActor in
                let folderId: String
                switch destination {
                case .folder(let id):
                    folderId = id
                case .newFolder:
                    do {
                        folderId = try await library.documentStore.createFolder(name: "New Folder", parentId: nil).id
                    } catch {
                        report(error.localizedDescription)
                        return
                    }
                }
                if let message = await moveCopyItems(
                    operation, ids: ids, intoFolderId: folderId, library: library, steps: steps
                ) {
                    report(message)
                } else {
                    RecentMoveFolders.record(folderId, libraryId: libraryId)
                }
            }
        }
    }
}

/// The words for what `applyLibraryDrop` did in a menu: nil when every item went, else what was refused or failed.
func moveCopyOutcomeMessage(_ operation: MoveCopyOperation, result: LibraryDropResult) -> String? {
    libraryDropOutcomeMessage(operation.dropOperation, result: result)
}

/// The same words for any drop or menu action on a folder: the pane drop and the menus report one way.
func libraryDropOutcomeMessage(_ operation: SidebarDropOperation, result: LibraryDropResult) -> String? {
    var failed = result.failures.count
    var notTried = 0
    var applied = result.ids.count - failed
    if let copied = result.copied {
        // A copy batch stops at its first failure: the copies made stand, the rest were never tried.
        applied = copied
        failed = result.failures.isEmpty ? 0 : 1
        notTried = result.ids.count - copied - failed
    } else if operation == .move, !result.failures.isEmpty {
        failed = result.ids.count  // a move batch that fails is reported whole
        applied = 0
    }
    let verb: SidebarDropVerb = operation == .move ? .move : operation == .copy ? .copy : .drop
    guard let summary = sidebarDropOutcomeMessage(
        applied: applied, failed: failed, notTried: notTried, skips: result.skips, verb: verb
    ) else { return nil }
    return [summary, result.failures.first].compactMap { $0 }.joined(separator: " ")
}

/// Move or copy `ids` into one folder as ONE undo step; the store is read again after, as a drop does.
@MainActor
func moveCopyItems(
    _ operation: MoveCopyOperation, ids: [String], intoFolderId: String,
    library: LibraryManager.LibraryReference, steps: WindowSteps?
) async -> String? {
    let result = await applyLibraryDrop(
        operation.dropOperation, draggedIds: ids, intoFolderId: intoFolderId, library: library, steps: steps
    )
    await library.documentStore.refresh()
    return moveCopyOutcomeMessage(operation, result: result)
}
