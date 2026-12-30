@testable import Fichero
import Foundation
import Testing

/// #6657: one click on a sidebar image is one selection; Show Image is remembered on the source.
@MainActor
struct SidebarSourceClickTests {
    private let folder = Document(id: "fold", docType: .folder, name: "Letters")
    private let other = Document(id: "other", docType: .folder, name: "Diaries")
    private let image = Document(id: "img-1", parentId: "fold", docType: .file, fileType: .image, name: "0970.jpg")
    private let image2 = Document(id: "img-2", parentId: "fold", docType: .file, fileType: .image, name: "0971.jpg")

    // WHY: the click paid a whole folder reload. If this fails, a click on an image in the folder the list already shows
    // writes the container again, or selects the folder before the image.
    @Test("a click on an image in the shown folder is one selection change and no reload")
    func sameFolderOneSelect() throws {
        let open = try #require(SidebarSourceOpen.plan(for: image, previewShowing: true))
        #expect(SidebarSourceOpen.changes(for: open, viewMode: .library(folder)) == [.select(["img-1"])])
    }

    @Test("a click on an image in another folder loads that folder once, already selected on the image")
    func otherFolderOneLoad() throws {
        let open = try #require(SidebarSourceOpen.plan(for: image2, previewShowing: true))
        let changes = SidebarSourceOpen.changes(for: open, viewMode: .library(other))
        #expect(changes == [.openFolder("fold", selecting: ["img-2"])])
    }

    // WHY: a click on an image in another folder showed the folder, then the image. If this fails, the load that
    // follows the click takes the image (the click's own selection, already the focus) for a stale one and promotes
    // the folder over it.
    @Test("an image clicked in another folder stays the focus when its folder has loaded")
    func otherFolderKeepsTheImage() {
        #expect(SidebarContainerSelection.keepsFocus(
            focusedId: "img-2", parentId: "fold", pdfParentId: nil, container: "fold",
            focusAtClick: "img-2", selectedAtClick: ["img-2"]
        ))
        // An item opened earlier is still stale: the folder's own click promotes the folder (#5300).
        #expect(!SidebarContainerSelection.keepsFocus(
            focusedId: "img-2", parentId: "fold", pdfParentId: nil, container: "fold",
            focusAtClick: "img-2", selectedAtClick: []
        ))
    }

    @Test("with no focus yet, the loaded folder shows the image the click selected, not the folder")
    func otherFolderPromotesTheImage() {
        let shown = SidebarContainerSelection.promoted(
            container: folder, selectedAtClick: ["img-2"], children: [image, image2]
        )
        #expect(shown.id == "img-2")
        let noClick = SidebarContainerSelection.promoted(container: folder, selectedAtClick: [], children: [image])
        #expect(noClick.id == "fold")
        let notLoaded = SidebarContainerSelection.promoted(
            container: folder, selectedAtClick: ["gone"], children: [image]
        )
        #expect(notLoaded.id == "fold")
    }

    @Test("the click's selection is the image itself; a folder click selects nothing")
    func selectionOnClick() {
        #expect(SidebarSourceOpen.selectionOnClick(image) == ["img-1"])
        #expect(SidebarSourceOpen.selectionOnClick(folder).isEmpty)
        #expect(SidebarSourceOpen.selectionOnClick(nil).isEmpty)
    }
}
