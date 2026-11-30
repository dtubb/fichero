@testable import Fichero
import Foundation
import Testing

/// Type-to-select matches the title a row shows, not its raw storage name.
@MainActor
struct LibraryTypeSelectTests {
    @Test func matchesTheTitleMetadataNotTheRawName() {
        let titled = Document(
            id: "a", name: "fichero_upload_c84fgjke.pdf",
            metadata: ["title": AnyCodable("Zebra letter")]
        )
        let other = Document(id: "b", name: "Apple.txt")
        #expect(LibraryTypeSelect.firstMatch(buffer: "zeb", in: [other, titled])?.id == "a")
        #expect(LibraryTypeSelect.firstMatch(buffer: "fichero_up", in: [other, titled]) == nil)
    }

    @Test func aStorageNamedPageMatchesItsParentName() {
        let parent = Document(id: "p", docType: .folder, name: "Ledger 1859")
        let page = Document(id: "pg", parentId: "p", docType: .page, name: "fichero_upload_c84fgjke.pdf")
        // Page first: it matches through its parent's name, not as "Untitled".
        #expect(LibraryTypeSelect.firstMatch(buffer: "ledger", in: [page, parent])?.id == "pg")
        #expect(LibraryTypeSelect.firstMatch(buffer: "ledger", in: [parent, page])?.id == "p")
        #expect(LibraryTypeSelect.firstMatch(buffer: "ledger", in: [page]) == nil)
    }

    @Test func plainNamesStillMatchByCaseInsensitivePrefix() {
        let doc = Document(id: "c", name: "Cadastre.pdf")
        #expect(LibraryTypeSelect.firstMatch(buffer: "cad", in: [doc])?.id == "c")
        #expect(LibraryTypeSelect.firstMatch(buffer: "x", in: [doc]) == nil)
    }
}
