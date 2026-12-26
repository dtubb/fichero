#if os(macOS)
@testable import Fichero
import FicheroCore
import Foundation
import Testing

@Suite("InstallToolsWindow folder and path note (#8205)")
struct InstallToolsWindowTests {
    private func scratch() throws -> String {
        let dir = NSTemporaryDirectory() + "install-tools-" + UUID().uuidString
        try FileManager.default.createDirectory(atPath: dir, withIntermediateDirectories: true)
        return dir
    }

    @Test("the post-install self-check fails loudly on a missing target and passes on a wrapper that answers (#8356)")
    func theSelfCheckRunsTheWrapper() async throws {
        let root = try scratch()
        defer { try? FileManager.default.removeItem(atPath: root) }
        let missing = await InstallToolsWindow.selfCheck(path: root + "/nope", module: "fichero_cli")
        #expect(missing?.contains("--version") == true)
        let cli = root + "/fichero"
        try "#!/bin/sh\necho 2026.7.24\n".write(toFile: cli, atomically: true, encoding: .utf8)
        try FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: cli)
        #expect(await InstallToolsWindow.selfCheck(path: cli, module: "fichero_cli") == nil)
        let mcp = root + "/fichero-mcp"
        try "#!/bin/sh\nread line\necho '{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{}}'\n"
            .write(toFile: mcp, atomically: true, encoding: .utf8)
        try FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: mcp)
        #expect(await InstallToolsWindow.selfCheck(path: mcp, module: "fichero_mcp.server") == nil)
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
