import Foundation

/// Which pages the Reader's transcript assembles for the selection (#6579, #4559): one selected page reads as that
/// page alone; the document, a folder or a region keeps the surface's own scope.
enum ReaderContentScope {
    /// The `?pages=` filter for `document`: its own id when it is a page of a parent, else none.
    static func pageIds(for document: Document) -> [String] {
        guard document.docType == .page, document.parentId != nil, document.regionInParent == nil else { return [] }
        return [document.id]
    }
}
