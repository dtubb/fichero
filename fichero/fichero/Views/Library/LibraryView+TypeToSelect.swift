import SwiftUI

// MARK: - Type-to-Select

/// Which row a typed prefix selects. It matches the title the row shows
/// (`DocumentTitle.displayName`), not the raw `name`: a page's raw name is a
/// storage artifact the user never sees.
enum LibraryTypeSelect {
    /// `buffer` is already lowercased.
    static func firstMatch(buffer: String, in documents: [Document]) -> Document? {
        let byId = Dictionary(documents.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        return documents.first { document in
            let parent = document.parentId.flatMap { byId[$0] }
            return DocumentTitle.displayName(for: document, parent: parent)
                .lowercased().hasPrefix(buffer)
        }
    }
}

extension LibraryView {
    /// Handle a typed character for type-to-select navigation
    func handleTypeToSelect(_ characters: String) {
        // Cancel any pending reset timer
        typeSelectTask?.cancel()

        // Append to the buffer
        typeSelectBuffer += characters.lowercased()

        if isShowingEntitiesCollection,
           let match = filteredEntities.first(where: {
               $0.canonicalName.lowercased().hasPrefix(typeSelectBuffer)
           }) {
            selection = [entitySelectionId(for: match)]
            focusEntityIfPossible(match)
        } else if let match = LibraryTypeSelect.firstMatch(buffer: typeSelectBuffer, in: filteredDocuments) {
            selection = [match.id]
        }

        // Reset buffer after 0.5s of inactivity
        typeSelectTask = Task { @MainActor in
            try? await Task.sleep(for: .milliseconds(500))
            guard !Task.isCancelled else { return }
            typeSelectBuffer = ""
        }
    }
}
