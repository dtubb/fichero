import Foundation
@testable import Fichero
import Testing

/// #8404: right-clicking the item name in the window toolbar, or a crumb of a pane's breadcrumb, opens that item's
/// own menu. The crumb's target is built by the same builder the verb items read (`ItemVerbsTarget.forCrumb`), so a
/// crumb cannot offer a verb the item does not have, nor leave out one the registry can act on.
@MainActor
@Suite("A crumb opens its item's menu, on the shared verbs (#8404)")
struct CrumbItemMenuTests {
    private let page = Document(id: "p1", docType: .file, fileType: .image, name: "002.jpg")
    private let folder = Document(id: "f1", docType: .folder, name: "Letters")

    @Test("a document's crumb targets that document and opens it")
    func documentCrumbOpensItsItem() {
        let target = ItemVerbsTarget.forCrumb(page, libraryId: UUID(), library: nil)
        #expect(target.ids == ["p1"])
        #expect(target.documents.map(\.id) == ["p1"])
        #expect(ItemVerbs.openReason(target, action: target.open) == nil)
    }

    @Test("a folder's crumb has no Export a Copy: a folder is not a file to copy")
    func folderCrumbHasNoExport() {
        let target = ItemVerbsTarget.forCrumb(folder, libraryId: UUID(), library: nil)
        #expect(target.export == nil)
        #expect(ItemVerbs.exportReason(target) != nil)
    }
}
