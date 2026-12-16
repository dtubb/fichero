import Foundation
import Testing

@testable import Fichero

/// A saved library that is not on disk at launch is one alert with Locate and Remove (`app.library.missing-says-so`, #6384).
@MainActor
struct MissingLibraryNoticeTests {
    @Test("the alert names the missing library and shows until it is answered")
    func namesTheLibrary() {
        let notice = MissingLibraryNotice()
        #expect(!notice.isShowing)
        notice.report("/Volumes/Files/Fichero Libraries/GHG Box 12.fichero")
        #expect(notice.isShowing && notice.currentName == "GHG Box 12")
        notice.remove()
        #expect(!notice.isShowing)
    }

    @Test("several missing libraries are asked one at a time, and one path is asked once")
    func oneAtATime() {
        let notice = MissingLibraryNotice()
        notice.report("/a/One.fichero")
        notice.report("/a/One.fichero")
        notice.report("/a/Two.fichero")
        #expect(notice.currentName == "One")
        notice.remove()
        #expect(notice.currentName == "Two")
        notice.remove()
        #expect(notice.current == nil)
    }

    @Test("a library on a drive that is not mounted names the drive and offers Look Again, not Locate")
    func unmountedDrive() {
        let path = "/Volumes/NoSuchDriveXyz/Libraries/Box.fichero"
        let cause = MissingLibraryNotice.cause(of: path, volumesRoot: "/Volumes", isDirectory: { _ in false })
        #expect(cause == .driveNotConnected(volume: "NoSuchDriveXyz"))
        let notice = MissingLibraryNotice()
        notice.report(path)
        #expect(
            notice.message(for: path)
                == "The drive \u{201C}NoSuchDriveXyz\u{201D} is not connected. Connect it and Fichero will open this library."
        )
        notice.postpone()
        #expect(!notice.isShowing && notice.paths == [path])
    }

    @Test("a deleted folder on a mounted drive says it was moved or deleted")
    func deletedFolder() {
        let path = "/Volumes/Files/Libraries/Gone.fichero"
        #expect(MissingLibraryNotice.cause(of: path, volumesRoot: "/Volumes", isDirectory: { _ in true }) == .movedOrDeleted)
        #expect(MissingLibraryNotice.cause(of: "/Libraries/Gone.fichero") == .movedOrDeleted)
        let notice = MissingLibraryNotice()
        #expect(notice.message(for: "/Libraries/Gone.fichero").contains("was moved or deleted"))
    }

    @Test("Look Again on the first of two missing libraries postpones only that one: the second's alert shows")
    func lookAgainKeepsTheNextAlert() {
        let first = "/Volumes/NoSuchDriveOne/Libraries/A.fichero"
        let second = "/Volumes/NoSuchDriveTwo/Libraries/B.fichero"
        let notice = MissingLibraryNotice()
        notice.report(first)
        notice.report(second)
        notice.lookAgainFromAlert()
        #expect(notice.postponed == [first])
        #expect(notice.current == second && notice.isShowing)
    }

    @Test("a library whose drive comes back is opened and leaves the list, not turned into moved-or-deleted")
    func driveComesBack() {
        let path = "/Volumes/DriveXyz/Libraries/Box.fichero"
        var mounted = false
        var opened: [URL] = []
        let notice = MissingLibraryNotice(
            pathExists: { _ in mounted },
            isDirectory: { _ in mounted },
            open: { opened.append($0) }
        )
        notice.report(path)
        #expect(notice.cause(of: path) == .driveNotConnected(volume: "DriveXyz"))
        notice.lookAgain()
        #expect(opened.isEmpty && notice.paths == [path])
        mounted = true
        notice.lookAgain()
        #expect(opened == [URL(fileURLWithPath: path)])
        #expect(notice.paths.isEmpty && !notice.isShowing)
    }

    @Test("a drive that returns without the folder now says moved or deleted")
    func driveBackFolderGone() {
        let path = "/Volumes/DriveXyz/Libraries/Box.fichero"
        var driveMounted = false
        let notice = MissingLibraryNotice(pathExists: { _ in false }, isDirectory: { _ in driveMounted }, open: { _ in })
        notice.report(path)
        notice.postpone()
        #expect(!notice.isShowing)
        driveMounted = true
        notice.lookAgain()
        #expect(notice.cause(of: path) == .movedOrDeleted && notice.paths == [path])
        #expect(notice.current == path && notice.isShowing)
    }
}
