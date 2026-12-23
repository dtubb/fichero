import Foundation

#if os(macOS)

// Grants kept across launches and builds (#7116).
@MainActor extension FolderAccessManager {
    /// The granted folder that holds `path`, or nil. Compared whole component by whole component (a grant of
    /// `/a/Docs` does not cover `/a/Docs2`) and by resolved spelling (a symlink or `~` against `/Users`), so a
    /// path under a granted parent never asks again (#7116). `grants` are already `resolvedPath`s.
    nonisolated static func coveringGrant(for path: String, in grants: [String]) -> String? {
        let target = resolvedPath(path)
        return grants.first { root in
            return target == root || target.hasPrefix(root.hasSuffix("/") ? root : root + "/")
        }
    }

    nonisolated static func resolvedPath(_ path: String) -> String {
        // Foundation leaves a path unresolved when its last component does not exist, so resolve the
        // nearest existing ancestor and re-append the rest.
        var url = URL(fileURLWithPath: path).standardizedFileURL
        var tail: [String] = []
        while !FileManager.default.fileExists(atPath: url.path), url.pathComponents.count > 1 {
            tail.insert(url.lastPathComponent, at: 0)
            url = url.deletingLastPathComponent()
        }
        var resolved = url.resolvingSymlinksInPath()
        for part in tail { resolved.appendPathComponent(part) }
        return resolved.standardizedFileURL.path
    }

    /// One stored bookmark as resolved: where it points, whether it is stale, and whether its access opened.
    struct ResolvedBookmark {
        var url: URL
        var isStale: Bool
        var didStart: Bool
    }

    /// What `restoredBookmarks` decided: the stored set, the folders now accessible, a note per problem, and the
    /// stored folders whose bookmark no longer resolves (kept, to be named until reconnected or removed).
    struct RestoredBookmarks {
        var bookmarks: [String: Data]
        var folders: [URL]
        var dropped: [String]
        var lost: [String] = []
    }

    /// Resolve every stored bookmark, minting a stale one again from where it now resolves (a new build's
    /// signature makes the old bookmark stale, #7116) and keeping the result in the stored set. A bookmark that
    /// will not resolve or resolves into the Trash is kept, named in `dropped` and listed in `lost` (#6307: a lost
    /// grant is named until the person reconnects or removes it, never removed quietly); one that will not refresh
    /// keeps its stored entry and is named in `dropped` too. Nothing here prompts.
    nonisolated static func restoredBookmarks(
        _ stored: [String: Data],
        resolve: (Data) throws -> ResolvedBookmark,
        refresh: (URL) throws -> Data
    ) -> RestoredBookmarks {
        var bookmarks: [String: Data] = [:]
        var folders: [URL] = []
        var dropped: [String] = []
        var lost: [String] = []
        for (path, data) in stored {
            let resolved: ResolvedBookmark
            do {
                resolved = try resolve(data)
            } catch {
                bookmarks[path] = data
                lost.append(path)
                dropped.append("\(path): does not resolve, kept (\(error.localizedDescription))")
                continue
            }
            let (url, isStale, didStart) = (resolved.url, resolved.isStale, resolved.didStart)
            // A bookmark that resolves but will not open grants nothing: it stays stored, is named, and is not counted.
            guard didStart else {
                bookmarks[path] = data
                dropped.append("\(path): resolves but its security-scoped access did not open, not granted")
                continue
            }
            if !isStale {
                bookmarks[path] = data
                folders.append(url)
                continue
            }
            // NEVER follow a library into the Trash (log audit 2026-08-19): a trashed resolution means the
            // bookmark is broken, not moved.
            if url.pathComponents.contains(".Trash") {
                url.stopAccessingSecurityScopedResource()
                bookmarks[path] = data
                lost.append(path)
                dropped.append("\(path): resolved into the Trash (\(url.path)), kept")
                continue
            }
            do {
                bookmarks[url.path] = try refresh(url)
            } catch {
                bookmarks[path] = data
                dropped.append("\(path): stale and not refreshed, kept (\(error.localizedDescription))")
            }
            folders.append(url)
        }
        return RestoredBookmarks(bookmarks: bookmarks, folders: folders, dropped: dropped, lost: lost.sorted())
    }
}

#endif
