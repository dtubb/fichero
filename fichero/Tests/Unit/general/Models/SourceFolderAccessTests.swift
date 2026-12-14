@testable import Fichero
import Foundation
import Testing

/// #7038: an original the app cannot read because of its folder names the folder and offers Grant Access.
struct SourceFolderAccessTests {
    private struct Refusal: Error, CustomStringConvertible {
        let description: String
    }

    @Test("a refused folder is named, with one Grant Access button, and the message never says engine")
    func theFolderIsNamed() throws {
        let error = Refusal(description: "404: No source found (has_bookmark=False)")
        let access = try #require(SourceFolderAccess(error: error, sourcePath: "/Users/Shared/Box/Letters/p1.jpg"))
        #expect(access.folder.path == "/Users/Shared/Box/Letters")
        #expect(access.message.contains("/Users/Shared/Box/Letters"))
        #expect(!access.message.lowercased().contains("engine"))
        #expect(access.buttonTitle == "Grant Access")
    }

    @Test("another failure, or a document with no path, keeps its own message and Retry")
    func otherFailuresAreNotFolderAccess() {
        #expect(SourceFolderAccess(error: Refusal(description: "timed out"), sourcePath: "/a/b.jpg") == nil)
        #expect(SourceFolderAccess(error: Refusal(description: "No source found"), sourcePath: nil) == nil)
        #expect(SourceFolderAccess(error: Refusal(description: "No source found"), sourcePath: "") == nil)
    }

    @Test("a generic permission error is not a folder refusal")
    func permissionWordsAloneKeepRetry() {
        #expect(SourceFolderAccess(error: Refusal(description: "permission denied by the proxy"), sourcePath: "/a/b.jpg") == nil)
    }
}
