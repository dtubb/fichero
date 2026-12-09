import Foundation

/// The one folder "Run the Recipe on This Folder…" acts on (`source.recipe.folder-scoped-start`, #5540).
/// Pure, so every surface agrees.
enum RecipeFolderScope {
    /// Why the item cannot act: nothing is selected and the window shows no folder.
    static let noFolderReason = LocalizedStringResource(
        "Select an item or a folder to run the recipe on",
        comment: "Why Run the Recipe is off: nothing is selected and the window shows no folder")

    /// What Run the Recipe and Run Step act on (#7223): any selection, whatever its kind. `folderId` is set when the
    /// selection is exactly one folder (the engine's folder-scoped start); `pages` is every page under the selection,
    /// folders recursive (`redoPages`); `count` is the chosen items.
    struct Scope: Equatable {
        var folderId: String?
        var pages: [String]
        var count: Int
        /// The chosen documents; the menu bar's scope carries these and no `pages`, which `resolved(in:)` reads late.
        var selection: Set<String> = []
        var isEmpty: Bool { count < 1 }

        /// The one Run the Recipe label, by what it acts on. The count is a plural entry in the String Catalog.
        var recipeTitle: LocalizedStringResource {
            if folderId != nil {
                return LocalizedStringResource("Run the Recipe on This Folder…", comment: "Menu item: run the recipe on one folder")
            }
            if count == 1 {
                return LocalizedStringResource("Run the Recipe on This Item…", comment: "Menu item: run the recipe on one selected item")
            }
            return LocalizedStringResource(
                "Run the Recipe on These \(count) Items…",
                comment: "Menu item: run the recipe on several selected items; the number is how many")
        }

        /// This scope with its pages read from `documents`, for the action or the menu that needs them.
        func resolved(in documents: [Document]) -> Scope {
            var scope = self
            scope.pages = RecipeFolderScope.redoPages(selection: selection, in: documents)
            return scope
        }
    }

    /// The menu bar's scope: the selection, else the folder the window shows, with the folder id and the count and
    /// no page walk (the main window redraws on every change; the pages are read by the item, `Scope.resolved`).
    static func lightScope(selection: Set<String>, shownFolderId: String?, isFolder: (String) -> Bool) -> Scope {
        let picked = selection.isEmpty ? Set([shownFolderId].compactMap { $0 }) : selection
        let chosen = Set(picked.map { LibraryOutlineNode.parse(nodeId: $0).documentId })
        let folder = chosen.count == 1 ? chosen.first.flatMap { isFolder($0) ? $0 : nil } : nil
        return Scope(folderId: folder, pages: [], count: chosen.count, selection: chosen)
    }

    /// The scope of a selection of document or outline-node ids, over the documents known.
    static func scope(selection: Set<String>, in documents: [Document]) -> Scope {
        let chosen = Set(selection.map { LibraryOutlineNode.parse(nodeId: $0).documentId })
        let folder = chosen.count == 1
            ? documents.first { $0.id == chosen.first && $0.docType == .folder }?.id : nil
        return Scope(folderId: folder, pages: redoPages(selection: chosen, in: documents), count: chosen.count, selection: chosen)
    }

    /// A context menu: the whole selection when the clicked row is in it (Finder semantics), else the clicked row.
    static func forClick(on id: String, selection: Set<String>, in documents: [Document]) -> Scope {
        scope(selection: runStepTargets(clicked: id, selection: selection), in: documents)
    }

    /// The menu bar: the selection; or, with nothing selected, the folder the window shows.
    static func forSelection(_ selection: Set<String>, shownFolderId: String?, in documents: [Document]) -> Scope {
        if selection.isEmpty, let shownFolderId { return scope(selection: [shownFolderId], in: documents) }
        return scope(selection: selection, in: documents)
    }

    /// What a context menu's Run Step acts on (#7087): the whole selection when the clicked row is in it (Finder
    /// semantics), else the clicked row alone.
    static func runStepTargets(clicked: String, selection: Set<String>) -> Set<String> {
        let documents = Set(selection.map { LibraryOutlineNode.parse(nodeId: $0).documentId })
        return documents.contains(clicked) ? documents : [clicked]
    }

    /// The documents a surface knows of, each once: the sidebar's loaded listings and the pane's own rows. A page
    /// the sidebar has not loaded (its folder is closed there) is still a page the Items list shows.
    static func knownDocuments(_ lists: [Document]...) -> [Document] {
        var seen: Set<String> = []
        return lists.flatMap { $0 }.filter { seen.insert($0.id).inserted }
    }

    /// The pages "Run a Step Again" runs on for a selection of folders and items (#6744): a page is itself, a
    /// folder is every page under it at any depth, each once. The engine's `documents` takes pages, never folders.
    static func redoPages(selection: Set<String>, in documents: [Document]) -> [String] {
        let children = WorkflowRunTargetResolver.childrenIndex(of: documents)
        var pages: [String] = []
        var seen: Set<String> = []
        // The Items list's rows are outline node ids ("<document id>" plus a child-group suffix); a row's document is
        // what runs (#7087).
        let chosen = Set(selection.map { LibraryOutlineNode.parse(nodeId: $0).documentId })
        for document in documents where chosen.contains(document.id) {
            let ids = document.docType == .folder
                ? WorkflowRunTargetResolver.descendantFileIDs(of: document.id, childrenByParent: children)
                : [document.id]
            for id in ids where seen.insert(id).inserted { pages.append(id) }
        }
        return pages
    }
}
