#if os(macOS)
import AppKit
import FicheroCore
import SwiftUI

/// Fichero ▸ Install Command-Line & MCP Tools… (Daniel, 2026-08-27 — the
/// BBEdit pattern). Installs tiny launcher scripts that exec the SIGNED
/// bundled engine binary with `FICHERO_RUN_MODULE` set: one binary serves
/// the engine, the `fichero` CLI, and the MCP server. Sandbox-honest — the
/// save panel IS the write grant, so no privileged helper is needed.
struct InstallToolsWindow: View {
    @State private var cliStatus: String?
    @State private var mcpStatus: String?
    @State private var mcpInstalledPath = Self.proposedLocation.directory + "/fichero-mcp"
    @State private var cliPathNote: String?
    @State private var mcpPathNote: String?

    /// ~/.local/bin — the per-user tool convention (pipx, uv) — under the
    /// user's REAL home: NSHomeDirectory() is the sandbox container.
    nonisolated static var realHome: String {
        getpwuid(getuid()).flatMap { String(cString: $0.pointee.pw_dir) } ?? NSHomeDirectory()
    }

    /// The folder the save panel opens in (#8205): on the command path and writable, else ~/.local/bin, created.
    static var proposedLocation: ToolInstallLocation {
        let fileManager = FileManager.default
        func isDirectory(_ path: String) -> Bool {
            var isDir: ObjCBool = false
            return fileManager.fileExists(atPath: path, isDirectory: &isDir) && isDir.boolValue
        }
        return ToolInstallLocation.choose(
            home: realHome, path: commandPath,
            isWritableDirectory: { fileManager.isWritableFile(atPath: $0) },
            directoryExists: isDirectory
        )
    }

    /// The app's own PATH is the minimal one a Finder launch gets, so the system's list is read as well.
    private static var commandPath: String {
        let system = (try? String(contentsOfFile: "/etc/paths", encoding: .utf8))?
            .split(separator: "\n").joined(separator: ":") ?? ""
        return [ProcessInfo.processInfo.environment["PATH"] ?? "", system].joined(separator: ":")
    }
    @State private var copied: String?

    var body: some View {
        Form {
            Section {
                Text("The tools run against the Fichero app on this Mac — no separate server to start. Reinstall after moving Fichero.app.")
                    .font(.callout)
                    .foregroundStyle(.secondary)
            }

            Section("Command-Line Tool") {
                LabeledContent("fichero") {
                    Button("Install…") { install(name: "fichero", module: "fichero_cli") { status, note in
                        cliStatus = status
                        cliPathNote = note
                    } }
                }
                Text("Try `fichero health` or `fichero workflow list` in Terminal.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                if let cliPathNote { Text(cliPathNote).font(.caption).textSelection(.enabled) }
                if let cliStatus { statusText(cliStatus) }
            }

            Section("MCP Server") {
                LabeledContent("fichero-mcp") {
                    Button("Install…") {
                        install(name: "fichero-mcp", module: "fichero_mcp.server") { status, note in
                            mcpStatus = status
                            mcpPathNote = note
                            if let path = status?.split(separator: " ").last.map(String.init),
                               status?.hasPrefix("Installed") == true {
                                mcpInstalledPath = path
                            }
                        }
                    }
                }
                if let mcpStatus { statusText(mcpStatus) }
                if let mcpPathNote { Text(mcpPathNote).font(.caption).textSelection(.enabled) }
            }

            Section("Register the MCP server with…") {
                snippetRow(
                    "Claude Code",
                    "claude mcp add fichero -- \(mcpInstalledPath)"
                )
                snippetRow(
                    "Claude Desktop",
                    "\"fichero\": { \"command\": \"\(mcpInstalledPath)\" }",
                    note: "Add inside \"mcpServers\" in ~/Library/Application Support/Claude/claude_desktop_config.json"
                )
                snippetRow(
                    "Codex",
                    "[mcp_servers.fichero]\ncommand = \"\(mcpInstalledPath)\"",
                    note: "Add to ~/.codex/config.toml"
                )
                snippetRow("Anything else", mcpInstalledPath, note: "A stdio MCP server — point any MCP client at this command.")
            }
        }
        .formStyle(.grouped)
        .frame(minWidth: 520, minHeight: 480)
        .navigationTitle("Install Command-Line & MCP Tools")
    }

    private func statusText(_ status: String) -> some View {
        Text(status)
            .font(.caption)
            .foregroundStyle(status.hasPrefix("Installed") ? AnyShapeStyle(.green) : AnyShapeStyle(.red))
    }

    @ViewBuilder
    private func snippetRow(_ title: String, _ snippet: String, note: String? = nil) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(title).font(.headline)
                Spacer()
                Button(copied == title ? "Copied" : "Copy") {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(snippet, forType: .string)
                    copied = title
                }
            }
            Text(snippet)
                .font(.system(.caption, design: .monospaced))
                .textSelection(.enabled)
            if let note {
                Text(note).font(.caption2).foregroundStyle(.secondary)
            }
        }
        .padding(.vertical, 2)
    }

    // MARK: - Installation

    private static var launcherBinary: String {
        Bundle.main.bundlePath
            + "/Contents/Resources/Fichero Server.app/Contents/MacOS/Fichero Server"
    }

    private static func script(module: String) -> String {
        """
        #!/bin/sh
        # Installed by Fichero (\(Bundle.main.bundlePath)).
        # Re-run Fichero ▸ Install Command-Line & MCP Tools… after moving the app.
        export FICHERO_RUN_MODULE=\(module)
        exec "\(launcherBinary)" "$@"

        """
    }

    /// The folder the save panel opens in: the proposed one, created first when it is missing (a missing folder makes
    /// the panel open in Documents); the home folder when it cannot be created.
    nonisolated static func panelFolder(for proposed: ToolInstallLocation, home: String = realHome) -> String {
        if proposed.needsCreating {
            try? FileManager.default.createDirectory(atPath: proposed.directory, withIntermediateDirectories: true)
        }
        return FileManager.default.fileExists(atPath: proposed.directory) ? proposed.directory : home
    }

    /// The sentence shown after an install: whether the folder the file went into is on the command path.
    nonisolated static func pathNote(installedAt url: URL, path: String, home: String) -> String {
        let directory = url.deletingLastPathComponent().path
        return ToolInstallLocation(
            directory: directory, needsCreating: false, onPath: ToolInstallLocation.isOnPath(directory, path: path)
        ).pathSentence(home: home)
    }

    private func install(name: String, module: String, done: @escaping (String?, String?) -> Void) {
        let panel = NSSavePanel()
        panel.title = "Install \(name)"
        panel.nameFieldStringValue = name
        // The save panel grants the sandbox exception but not POSIX permission, so the proposed folder is one this
        // account can write (`ToolInstallLocation`); a folder that does not exist makes the panel open in Documents,
        // which is on no command path (#8205), so it is created first.
        let proposed = Self.proposedLocation
        let startsIn = Self.panelFolder(for: proposed)
        panel.directoryURL = URL(fileURLWithPath: startsIn, isDirectory: true)
        panel.canCreateDirectories = true
        panel.showsHiddenFiles = true
        panel.prompt = "Install"
        panel.begin { response in
            guard response == .OK, let url = panel.url else {
                done(nil, nil)
                return
            }
            do {
                try Self.script(module: module).write(to: url, atomically: true, encoding: .utf8)
                try FileManager.default.setAttributes(
                    [.posixPermissions: 0o755], ofItemAtPath: url.path
                )
                done("Installed \(url.path)", Self.pathNote(installedAt: url, path: Self.commandPath, home: Self.realHome))
            } catch {
                // The panel granted the write, so a failure here is a real
                // filesystem refusal (e.g. /usr/local/bin not writable).
                done("Failed: \(error.localizedDescription) — choose another folder on your PATH.", nil)
            }
        }
    }
}
#endif
