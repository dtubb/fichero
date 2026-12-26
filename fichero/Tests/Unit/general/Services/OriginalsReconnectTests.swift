@testable import Fichero
import Foundation
import Testing

/// `engine.silent.originals-one-press-reconnect` (#6306): the engine's reason decides what the stand-in thumbnail
/// offers. A missing grant is the one-press folder grant at the original's folder (the picker, the grant handed to the
/// running engine, the page loaded again); a drive that is not connected offers no picker.
@MainActor
struct OriginalsReconnectTests {
    private func unreachable(_ reason: String, _ words: String) -> Error {
        StorageServiceError.originalUnreachable(OriginalUnreachable(reason: reason, words: words))
    }

    @Test("access not granted is the folder's grant, at the original's folder")
    func aMissingGrantOffersTheFolder() throws {
        let error = unreachable("access_not_granted", "this engine may not read it: grant access to its folder")
        let access = try #require(SourceFolderAccess(error: error, sourcePath: "/Volumes/Archive/Originals/Box 12/f1.jpg"))
        #expect(access.folder.path == "/Volumes/Archive/Originals/Box 12")
        #expect(StorageDisplayImageCanvas.offersFolderPicker(after: error))
    }

    @Test("a drive that is not connected offers no folder picker and is not a folder grant")
    func aDriveNotConnectedOffersNoPicker() {
        let error = unreachable("volume_not_mounted", "the drive 'Archive' is not connected")
        #expect(!StorageDisplayImageCanvas.offersFolderPicker(after: error))
        #expect(SourceFolderAccess(error: error, sourcePath: "/Volumes/Archive/Originals/Box 12/f1.jpg") == nil)
        #expect(error.localizedDescription == "Original not reachable: the drive 'Archive' is not connected")
    }

    @Test("a moved original, or a failure without the engine's reason, keeps the picker it had")
    func otherFailuresKeepThePicker() {
        let moved = unreachable("moved_or_deleted", "not found at its recorded place (moved or deleted)")
        #expect(StorageDisplayImageCanvas.offersFolderPicker(after: moved))
        #expect(SourceFolderAccess(error: moved, sourcePath: "/a/b.jpg") == nil)
        #expect(StorageDisplayImageCanvas.offersFolderPicker(after: nil))
        #expect(StorageDisplayImageCanvas.offersFolderPicker(after: StorageServiceError.unexpectedResponse))
    }
}
