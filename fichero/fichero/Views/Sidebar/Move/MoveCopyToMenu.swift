import SwiftUI

/// Move To ▸ and Copy To ▸ as ONE pair of items: the sidebar row's and the Items list's context menus and Edit.
struct MoveCopyToMenu: View {
    let target: ItemVerbsTarget?

    var body: some View {
        if let verbs = target?.moveCopy, !verbs.ids.isEmpty {
            picker(.move, verbs)
            picker(.copy, verbs)
        }
    }

    private func picker(_ operation: MoveCopyOperation, _ verbs: MoveCopyVerbs) -> some View {
        Menu {
            let folders = verbs.folders()
            ForEach(folders.recent) { folder in
                Button(folder.name) { verbs.run(operation, .folder(folder.id)) }
            }
            if !folders.recent.isEmpty { Divider() }
            ForEach(folders.tree) { node in
                MoveCopyFolderMenu(node: node) { verbs.run(operation, .folder($0)) }
            }
            if !folders.tree.isEmpty { Divider() }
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

#Preview("Move To and Copy To") {
    let folders = MoveCopyFolders(
        recent: [MoveCopyFolderNode(id: "b", name: "Reading")],
        tree: [
            MoveCopyFolderNode(id: "a", name: "Archive", children: [MoveCopyFolderNode(id: "a1", name: "2025")]),
            MoveCopyFolderNode(id: "b", name: "Reading")
        ]
    )
    Menu("Edit") {
        MoveCopyToMenu(
            target: ItemVerbsTarget(
                ids: ["x"], documents: [], moveCopy: MoveCopyVerbs(ids: ["x"], folders: { folders }, run: { _, _ in })
            )
        )
    }
    .padding()
}
