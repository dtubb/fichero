@testable import Fichero
import Foundation
import Testing

struct SidebarDropCleanupTests {

    private let tmp = URL(fileURLWithPath: "/tmp")

    @Test("sidebar temp drop directories include only fichero-drop parents")
    func collectsOnlyTemporaryDropDirectories() {
        let tempA = URL(fileURLWithPath: "/tmp/fichero-drop-a/file-1.pdf")
        let tempB = URL(fileURLWithPath: "/tmp/fichero-drop-b/file-2.pdf")
        let stable = URL(fileURLWithPath: "/Users/test/Documents/file-3.pdf")

        let result = externalDropTemporaryDirectories(for: [tempA, tempB, stable], stagingRoot: tmp)

        #expect(Set(result) == Set([tempA.deletingLastPathComponent(), tempB.deletingLastPathComponent()]))
    }

    @Test("sidebar temp drop directories dedupe siblings in one temp folder")
    func dedupesDirectories() {
        let urlOne = URL(fileURLWithPath: "/tmp/fichero-drop-a/file-1.pdf")
        let urlTwo = URL(fileURLWithPath: "/tmp/fichero-drop-a/file-2.pdf")

        let result = externalDropTemporaryDirectories(for: [urlOne, urlTwo], stagingRoot: tmp)

        #expect(result == [urlOne.deletingLastPathComponent()])
    }

    @Test("a person's own folder named like a staging directory is never selected")
    func leavesAUsersOwnFolderAlone() {
        // The selected directories are deleted after the import. A file
        // dropped from a folder a person named `fichero-drop-…` is theirs.
        let own = URL(fileURLWithPath: "/srv/docs/Documents/fichero-drop-tests/scan.pdf")

        #expect(externalDropTemporaryDirectories(for: [own], stagingRoot: tmp).isEmpty)
        #expect(externalDropTemporaryDirectories(for: [own]).isEmpty)
    }

    @Test("a dropped folder named like a staging directory does not select its parent")
    func leavesTheParentOfALookalikeFolderAlone() {
        let folder = URL(fileURLWithPath: "/srv/docs/Documents/fichero-drop-old", isDirectory: true)
        let nested = URL(fileURLWithPath: "/tmp/fichero-drop-a/inner/file.pdf")

        #expect(externalDropTemporaryDirectories(for: [folder, nested], stagingRoot: tmp).isEmpty)
    }

    @Test("a copy staged in the real temporary directory is selected")
    func selectsACopyInTheTemporaryDirectory() {
        let staging = FileManager.default.temporaryDirectory
            .appendingPathComponent("fichero-drop-\(UUID().uuidString)")
        let staged = staging.appendingPathComponent("scan.pdf")

        #expect(isExternalDropStagedURL(staged))
        #expect(externalDropTemporaryDirectories(for: [staged]) == [staged.deletingLastPathComponent()])
    }
}
