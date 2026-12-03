import Foundation
import SwiftUI

/// Move To ▸ and Copy To ▸ (#6543): the context menus' and Edit's way to do what a drop does, to the whole
/// selection, through the drop's own executors (`applyLibraryDrop`: ONE audited batch, one undo step).
/// Refusals come back in the drop's own words.
enum MoveCopyOperation: Equatable {
    case move, copy

    var title: String { self == .move ? "Move To" : "Copy To" }
    var dropOperation: SidebarDropOperation { self == .move ? .move : .copy }
    fileprivate var pastTense: String { self == .move ? "moved" : "copied" }
}

/// Where the picker sends the selection: a folder, or a new one made at the project's top first.
enum MoveCopyDestination: Equatable {
    case folder(String)
    case newFolder
}

/// One folder of the picker's tree.
struct MoveCopyFolderNode: Equatable, Identifiable {
    let id: String
    let name: String
    var children: [MoveCopyFolderNode] = []
}

/// The folders a picker offers: the ones most recently chosen first, then the whole tree. Every folder is offered;
/// a choice that cannot be made (into itself, into its own child) is refused in words when it is made, as the
/// drop does.
struct MoveCopyFolders: Equatable {
    var recent: [MoveCopyFolderNode] = []
    var tree: [MoveCopyFolderNode] = []

    static func make(documents: [Document], recentIds: [String]) -> MoveCopyFolders {
        let folders = documents.filter { $0.docType == .folder && !$0.isAlias }
        var seen = Set<String>()
        let unique = folders.filter { seen.insert($0.id).inserted }
        let byId = Dictionary(uniqueKeysWithValues: unique.map { ($0.id, $0) })
        func nodes(under parent: String?) -> [MoveCopyFolderNode] {
            unique.filter { $0.parentId == parent }
                .sorted { $0.name.localizedStandardCompare($1.name) == .orderedAscending }
                .map { MoveCopyFolderNode(id: $0.id, name: $0.name, children: nodes(under: $0.id)) }
        }
        // A folder whose parent is not cached is shown at the top rather than dropped from the picker.
        let rootIds = Set(unique.filter { $0.parentId == nil || byId[$0.parentId ?? ""] == nil }.map(\.id))
        let tree = unique.filter { rootIds.contains($0.id) }
            .sorted { $0.name.localizedStandardCompare($1.name) == .orderedAscending }
            .map { MoveCopyFolderNode(id: $0.id, name: $0.name, children: nodes(under: $0.id)) }
        let recent = recentIds.compactMap { byId[$0] }.map { MoveCopyFolderNode(id: $0.id, name: $0.name) }
        return MoveCopyFolders(recent: recent, tree: tree)
    }
}

/// The last folders Move To and Copy To sent items to, newest first, per project.
enum RecentMoveFolders {
    static let limit = 5

    private static func key(_ libraryId: String) -> String { "recentMoveFolderIds.\(libraryId)" }

    static func ids(libraryId: String, defaults: UserDefaults = .standard) -> [String] {
        defaults.stringArray(forKey: key(libraryId)) ?? []
    }

    static func record(_ folderId: String, libraryId: String, defaults: UserDefaults = .standard) {
        let kept = ids(libraryId: libraryId, defaults: defaults).filter { $0 != folderId }
        defaults.set(Array(([folderId] + kept).prefix(limit)), forKey: key(libraryId))
    }
}

/// What the menus act on: the selection's ids, the folders to offer, and the one function that does it.
struct MoveCopyVerbs: Equatable {
    var ids: [String]
    var folders: MoveCopyFolders
    var run: @MainActor (MoveCopyOperation, MoveCopyDestination) -> Void

    static func == (lhs: Self, rhs: Self) -> Bool { lhs.ids == rhs.ids && lhs.folders == rhs.folders }

    /// The verbs for `ids` in `library`; `report` receives the words of a refusal or failure.
    @MainActor
    static func make(
        ids: [String], libraryId: String, library: LibraryManager.LibraryReference, steps: WindowSteps?,
        report: @escaping @MainActor (String) -> Void
    ) -> MoveCopyVerbs {
        let documents = sidebarAllCachedDocuments(in: library.documentStore)
        let folders = MoveCopyFolders.make(
            documents: documents, recentIds: RecentMoveFolders.ids(libraryId: libraryId)
        )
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
                }
                RecentMoveFolders.record(folderId, libraryId: libraryId)
            }
        }
    }
}

/// The words for what `applyLibraryDrop` did in a menu: nil when every item went, else what was refused or failed.
func moveCopyOutcomeMessage(_ operation: MoveCopyOperation, result: LibraryDropResult) -> String? {
    let failed = operation == .move && !result.failures.isEmpty ? result.ids.count : result.failures.count
    guard let summary = sidebarDropOutcomeMessage(
        applied: result.ids.count - failed, failed: failed, skips: result.skips, verb: operation.pastTense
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

// MARK: - The menus

/// Move To ▸ and Copy To ▸ as ONE pair of items: the sidebar row's and the Items list's context menus and Edit.
struct MoveCopyToMenuItems: View {
    let target: ItemVerbsTarget?

    var body: some View {
        if let verbs = target?.moveCopy, !verbs.ids.isEmpty {
            picker(.move, verbs)
            picker(.copy, verbs)
        }
    }

    private func picker(_ operation: MoveCopyOperation, _ verbs: MoveCopyVerbs) -> some View {
        Menu {
            ForEach(verbs.folders.recent) { folder in
                Button(folder.name) { verbs.run(operation, .folder(folder.id)) }
            }
            if !verbs.folders.recent.isEmpty { Divider() }
            ForEach(verbs.folders.tree) { node in
                MoveCopyFolderMenu(node: node) { verbs.run(operation, .folder($0)) }
            }
            if !verbs.folders.tree.isEmpty { Divider() }
            Button("New Folder…") { verbs.run(operation, .newFolder) }
        } label: {
            Label(operation.title, systemImage: operation == .move ? "folder" : "folder.badge.plus")
        }
    }
}

private struct MoveCopyFolderMenu: View {
    let node: MoveCopyFolderNode
    let choose: (String) -> Void

    var body: some View {
        if node.children.isEmpty {
            Button(node.name) { choose(node.id) }
        } else {
            Menu(node.name) {
                Button(node.name) { choose(node.id) }
                Divider()
                ForEach(node.children) { child in
                    MoveCopyFolderMenu(node: child, choose: choose)
                }
            }
        }
    }
}
