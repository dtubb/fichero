import Foundation

/// Where "Install Command-Line & MCP Tools" proposes to put a launcher (#8205): a folder that is on the command path
/// and writable by this account, and a plain sentence about whether it is on the path. Pure: the file system and the
/// PATH are passed in, so the order of the choice is testable.
public struct ToolInstallLocation: Equatable, Sendable {
    public let directory: String
    /// The folder does not exist yet; the installer creates it.
    public let needsCreating: Bool
    public let onPath: Bool

    public init(directory: String, needsCreating: Bool, onPath: Bool) {
        self.directory = directory
        self.needsCreating = needsCreating
        self.onPath = onPath
    }

    /// The system folders tried first, in order, when they exist and this account may write them.
    public static let systemFolders = ["/usr/local/bin", "/opt/homebrew/bin"]

    /// `/usr/local/bin`, else `/opt/homebrew/bin`, when it exists and is writable; else `~/.local/bin`, else `~/bin`,
    /// the first that exists and is writable; else `~/.local/bin`, to be created.
    public static func choose(
        home: String,
        path: String,
        isWritableDirectory: (String) -> Bool,
        directoryExists: (String) -> Bool
    ) -> ToolInstallLocation {
        let homeFolders = [home + "/.local/bin", home + "/bin"]
        let usable = (systemFolders + homeFolders).first { directoryExists($0) && isWritableDirectory($0) }
        let directory = usable ?? homeFolders[0]
        return ToolInstallLocation(
            directory: directory,
            needsCreating: usable == nil,
            onPath: isOnPath(directory, path: path)
        )
    }

    /// Whether `directory` is one of the `:`-separated folders of `path` (a trailing slash does not matter).
    public static func isOnPath(_ directory: String, path: String) -> Bool {
        func trimmed(_ value: String) -> String {
            value.count > 1 && value.hasSuffix("/") ? String(value.dropLast()) : value
        }
        return path.split(separator: ":").contains { trimmed(String($0)) == trimmed(directory) }
    }

    /// The one line that puts the folder on the path, written with `$HOME` when it is in the home folder.
    public func exportLine(home: String) -> String {
        let shown = directory.hasPrefix(home + "/") ? "$HOME" + directory.dropFirst(home.count) : directory
        return "export PATH=\"\(shown):$PATH\""
    }

    /// In words, whether commands installed here are found, and the line to add when they are not.
    public func pathSentence(home: String) -> String {
        if onPath { return "\(directory) is on your PATH, so the command works in a new Terminal window." }
        return "\(directory) is not on your PATH yet, so Terminal will not find the command. "
            + "Add this line to ~/.zshrc, then open a new Terminal window: \(exportLine(home: home))"
    }
}
