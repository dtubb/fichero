#if os(macOS)
import FicheroCore
@testable import Ficheros
import Foundation
import Testing

@Suite("InstallToolsWindow folder and path note (#8205)")
struct InstallToolsWindowTests {
    private func scratch() throws -> String {
        let dir = NSTemporaryDirectory() + "install-tools-" + UUID().uuidString
        try FileManager.default.createDirectory(atPath: dir, withIntermediateDirectories: true)
        return dir
    }

    @Test func aMissingProposedFolderIsCreatedBeforeThePanelOpens() throws {
        let root = try scratch()
        defer { try? FileManager.default.removeItem(atPath: root) }
        let missing = root + "/.local/bin"
        let proposed = ToolInstallLocation(directory: missing, needsCreating: true, onPath: false)
        let folder = InstallToolsWindow.panelFolder(for: proposed, home: root)
        #expect(folder == missing)
        var isDir: ObjCBool = false
        #expect(FileManager.default.fileExists(atPath: missing, isDirectory: &isDir) && isDir.boolValue)
    }

    @Test func anExistingFolderIsLeftAsItIs() throws {
        let root = try scratch()
        defer { try? FileManager.default.removeItem(atPath: root) }
        let proposed = ToolInstallLocation(directory: root, needsCreating: false, onPath: true)
        #expect(InstallToolsWindow.panelFolder(for: proposed, home: "/nowhere") == root)
    }

    @Test func theNoteSaysTheFolderIsOnThePath() {
        let url = URL(fileURLWithPath: "/h/me/.local/bin/fichero")
        let note = InstallToolsWindow.pathNote(installedAt: url, path: "/usr/bin:/h/me/.local/bin", home: "/h/me")
        #expect(note.contains("is on your PATH"))
    }

    @Test func theNoteGivesTheLineToAddWhenTheFolderIsNotOnThePath() {
        let url = URL(fileURLWithPath: "/h/me/.local/bin/fichero")
        let note = InstallToolsWindow.pathNote(installedAt: url, path: "/usr/bin", home: "/h/me")
        #expect(note.contains("not on your PATH"))
        #expect(note.contains("export PATH=\"$HOME/.local/bin:$PATH\""))
    }
}
#endif
