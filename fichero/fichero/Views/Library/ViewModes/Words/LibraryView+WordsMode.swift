import SwiftUI

extension LibraryView {
    /// The Words view mode (#7017): the open folder's terms; a concordance row opens its document.
    @ViewBuilder
    var wordsModeView: some View {
        if let reference = scopedLibraryReference {
            WordsModeView(
                folderId: folderId,
                researchService: reference.researchService,
                onOpenDocument: { documentId in
                    Task { @MainActor in
                        if let document = try? await reference.documentService.getDocument(documentId) {
                            openDocument(document)
                        }
                    }
                }
            )
        } else {
            ContentUnavailableView(
                "No Project",
                systemImage: "tray",
                description: Text("The Words view needs an open project.")
            )
        }
    }
}
