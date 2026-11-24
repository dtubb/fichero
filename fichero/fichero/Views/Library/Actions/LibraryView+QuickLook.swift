import OSLog
import SwiftUI

private let libraryKeysLogger = Logger(
    subsystem: "app.fichero.fichero",
    category: "LibraryKeys"
)

extension LibraryView {
    /// Space → Quick Look (#4160): fetch the cursor document's source file
    /// through the storage service to a temp file (the engine may be remote —
    /// never a local path) and hand it to `.quickLookPreview`.
    func quickLookSelectedDocument() -> KeyPress.Result {
        if quickLookURL != nil {
            quickLookURL = nil
            return .handled
        }
        guard !isShowingEntitiesCollection,
              let primaryId = orderedPrimarySelectionId,
              let doc = navigableDocument(for: primaryId),
              !doc.isFolderLike else { return .ignored }  // a group has no file to Quick Look (#5570)
        quickLook(doc)
        return .handled
    }

    /// Shared Quick Look entry — Space and the context menu item (#4160)
    /// both land here.
    func quickLook(_ doc: Document) {
        Task { @MainActor in
            do {
                quickLookURL = try await SidebarDragID.exportSourceFile(
                    for: SidebarDragID(document: doc, libraryId: windowState.libraryId)
                )
            } catch {
                libraryKeysLogger.error(
                    "Quick Look fetch for \(doc.id, privacy: .public) failed: \(error.localizedDescription)"
                )
            }
        }
    }
}
