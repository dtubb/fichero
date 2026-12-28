import OSLog
import SwiftUI

private let crumbMenuLogger = Logger(subsystem: "app.fichero.fichero", category: "CrumbItemMenu")

extension ItemVerbsTarget {
    /// The item a crumb names, as its menu acts on it (#8404): one document, with the registry's verbs that need
    /// only the document and its library. Open navigates to it as a crumb click does; Exclude and Export a Copy are
    /// the same operations the Items list runs. Rename, Delete, Bookmark and Add to Workspace need the Items list's
    /// own state (its rename field, confirmation and picker sheets), so they are not set here and are not offered.
    @MainActor
    static func forCrumb(_ document: Document, libraryId: UUID, library: LibraryManager.LibraryReference?) -> ItemVerbsTarget {
        var target = ItemVerbsTarget(ids: [document.id], documents: [document])
        target.open = { PaneCrumb.reveal(PaneCrumb(document)) }
        if let library {
            target.setExcluded = { exclusion, excluded in
                Task { @MainActor in
                    do {
                        _ = try await ItemVerbs.setExcluded(
                            [document.id], excluded: excluded, exclusion,
                            using: library.documentService, refreshing: library.documentStore
                        )
                    } catch {
                        let reason = error.localizedDescription
                        crumbMenuLogger.error("exclude \(document.id, privacy: .public) failed: \(reason, privacy: .public)")
                    }
                }
            }
        }
        #if os(macOS)
        if document.docType != .folder {
            target.export = {
                DocumentExporter.exportViaSavePanel(SidebarDragID(document: document, libraryId: libraryId)) { message in
                    crumbMenuLogger.error("\(message, privacy: .public)")
                }
            }
        }
        #endif
        return target
    }
}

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
