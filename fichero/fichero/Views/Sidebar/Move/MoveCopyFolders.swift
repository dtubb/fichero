import Foundation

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
        // A folder whose parent is not cached is shown at the top rather than dropped from the picker.
        var childrenOf: [String?: [Document]] = [:]
        for folder in unique {
            let parent = folder.parentId.flatMap { byId[$0] == nil ? nil : $0 }
            childrenOf[parent, default: []].append(folder)
        }
        func nodes(under parent: String?) -> [MoveCopyFolderNode] {
            (childrenOf[parent] ?? []).sorted { $0.name.finderOrder($1.name) }
                .map { MoveCopyFolderNode(id: $0.id, name: $0.name, children: nodes(under: $0.id)) }
        }
        let tree = nodes(under: nil)
        let recent = recentIds.compactMap { byId[$0] }.map { MoveCopyFolderNode(id: $0.id, name: $0.name) }
        return MoveCopyFolders(recent: recent, tree: tree)
    }
}
