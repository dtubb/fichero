import SwiftUI

/// An item's menu body, built from its target's registry items in the Items list's order: Open, Show Original, the
/// Exclude pair, Export a Copy. Each item is disabled, with no action, when its target does not offer it.
struct ItemVerbsMenuContent: View {
    let target: ItemVerbsTarget

    var body: some View {
        OpenItemMenuItem(target: target)
        if target.documents.count == 1, let document = target.documents.first, RevealOriginalMenuItem.isRevealable(document) {
            RevealOriginalMenuItem(document: document)
        }
        Divider()
        ExcludeItemsMenuItem(target: target, exclusion: .processing)
        ExcludeItemsMenuItem(target: target, exclusion: .search)
        ExcludeItemsMenuItem(target: target, exclusion: .everywhere)
        Divider()
        ExportCopyMenuItem(target: target)
    }
}

/// The menu a pane's crumb opens on right-click (#8404): a document crumb's item, through `forCrumb`. nil for a crumb
/// that names no single document: a library's root, a segment, a multi-selection.
@MainActor
func paneCrumbItemMenu(
    _ crumb: PaneCrumb, store: DocumentStore, libraryId: UUID, library: LibraryManager.LibraryReference?
) -> AnyView? {
    guard crumb.libraryId == nil, let document = store.resolveDocument(crumb.id) else { return nil }
    return AnyView(ItemVerbsMenuContent(target: .forCrumb(document, libraryId: libraryId, library: library)))
}

#Preview {
    Menu("Item menu") {
        ItemVerbsMenuContent(target: .forCrumb(
            Document(id: "p1", docType: .file, fileType: .image, name: "002.jpg"),
            libraryId: UUID(), library: nil
        ))
    }
    .padding()
}
