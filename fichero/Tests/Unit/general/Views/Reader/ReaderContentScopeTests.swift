@testable import Fichero
import Testing

/// With one page selected the Reader shows that page and nothing else; the document shows every page (#6579, #4559).
struct ReaderContentScopeTests {
    @Test("a selected page asks the engine for that page only")
    func pageSelectionIsOnePage() {
        let page = Document(id: "p2", parentId: "doc", docType: .page, name: "Page 2")
        #expect(ReaderContentScope.pageIds(for: page) == ["p2"])
        let url = DocumentKGPaneRoute.documentURL(documentId: "doc", pageIds: ReaderContentScope.pageIds(for: page))
        #expect(url?.absoluteString.contains("pages=p2") == true)
    }

    @Test("a selected document or folder asks for every page")
    func documentSelectionIsEveryPage() {
        let pdf = Document(id: "doc", docType: .file, name: "Book")
        let folder = Document(id: "dir", docType: .folder, name: "Folder")
        #expect(ReaderContentScope.pageIds(for: pdf).isEmpty)
        #expect(ReaderContentScope.pageIds(for: folder).isEmpty)
        let url = DocumentKGPaneRoute.documentURL(documentId: "doc", pageIds: ReaderContentScope.pageIds(for: pdf))
        #expect(url?.absoluteString.contains("pages=") == false)
    }

    @Test("a page with no parent has no sibling pages to narrow away")
    func orphanPageIsUnfiltered() {
        #expect(ReaderContentScope.pageIds(for: Document(id: "p", docType: .page, name: "P")).isEmpty)
    }
}
