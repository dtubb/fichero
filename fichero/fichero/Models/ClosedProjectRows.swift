import Foundation

/// #9097 (owner 2026-12-30): a project the engine knows (created or opened from the CLI, MCP or AppleScript included) that the
/// sidebar does not show open appears there dimmed; clicking it opens it.
enum ClosedProjectRows {
    /// The known projects to show closed: not open here, not the always-there project, and still on disk (a missing
    /// package has its own row).
    static func rows(known: [KnownLibraryMenuEntry], openPaths: [String], exists: (String) -> Bool) -> [KnownLibraryMenuEntry] {
        let key: (String) -> String = { LibraryManager.canonicalLibraryKey(URL(fileURLWithPath: $0)) }
        let open = Set(openPaths.map(key))
        var seen = Set<String>()
        return known.filter { entry in
            !AlwaysThereProject.isPackage(path: entry.path) && !open.contains(key(entry.path))
                && exists(entry.path) && seen.insert(key(entry.path)).inserted
        }
    }
}
