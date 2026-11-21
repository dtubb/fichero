import Foundation

/// The always-there project: the engine's global library, on disk `global.fichero` in the app's
/// data folder (`fichero_server.db.paths.GLOBAL_LIBRARY_PACKAGE_NAME`). It has NO NAME in the UI
/// (ruled 2026-10-10, final, replacing "My Project"): the sidebar's top section has no heading row
/// and shows its own items (Sources, Workflows, Models) directly, and the projects a person sets up
/// are listed below under Projects, the Mail/Finder pattern. It cannot be closed, deleted or
/// renamed; it has no row to do any of that from. `sidebar.top-section-is-the-always-there-project`
/// and `library.always-there-project.*` in `docs/contributor_manual/specs/ui/sidebar-crud.md`.
nonisolated enum AlwaysThereProject {
    /// The package name on disk. Never changes.
    static let packageName = "global.fichero"

    /// Whether `path` is the always-there project's package. Matched by package NAME, as the
    /// engine's `is_global_library_package` does, because a sandboxed container and an
    /// unsandboxed build put it under different homes.
    static func isPackage(path: String) -> Bool {
        (path as NSString).lastPathComponent == packageName
    }

    /// The name shown for the project at `path`, given the name saved or recorded for it. Any other
    /// project keeps `given`. The always-there project has no name, whatever was saved for it before
    /// (Local, Global, My Library, Desk, My Project, or a rename made under the earlier ruling).
    static func displayName(forPath path: String, given: String?) -> String {
        isPackage(path: path) ? "" : (given ?? "")
    }

    /// The package the always-there slot is built from at launch (`ios.project.never-its-own-path`, #6754). A device whose
    /// engine is another Mac addresses only that Mac's project: the paired path, or nil (no reference at all) when none is
    /// paired. Its own package would put a path inside this device's container on every request, which the Mac refuses
    /// (403 `library_outside_allowed_locations`).
    static func launchURL(ownURL: URL, requiresExternalEngine: Bool, pairedLibraryPath: String) -> URL? {
        guard requiresExternalEngine else { return ownURL }
        return pairedLibraryPath.isEmpty ? nil : URL(fileURLWithPath: pairedLibraryPath)
    }

    /// The window's title for a project named `projectName` (nil: no project open, no title). The
    /// window titles by project; the always-there project has no name, so its window reads as the
    /// app, "Fichero" (`library.always-there-project.window-title`), never a blank title bar.
    static func windowTitle(projectName: String?) -> String {
        guard let projectName else { return "" }
        return projectName.isEmpty ? "Fichero" : projectName
    }
}

/// What the always-there project's header row menu offered, now on a right-click in the sidebar's
/// empty space (`sidebar.top-section.empty-area-menu`): New Folder, Import Files…, Edit Document
/// Types… and Show in Finder. Never Rename, Close, Delete or Share (`ProjectRowMenuOffers`).
nonisolated enum AlwaysThereProjectMenu {
    static let newFolder = "New Folder"
    static let importFiles = "Import Files…"
    static let editDocumentTypes = "Edit Document Types…"
    static let showInFinder = "Show in Finder"
    /// In menu order (Show in Finder on macOS only).
    static let items = [newFolder, importFiles, editDocumentTypes, showInFinder]

    /// Shown only for a click on no row: a row keeps its own menu.
    static func isShown<Clicked>(clicked: Set<Clicked>) -> Bool { clicked.isEmpty }
}

/// The sidebar's two parts (ruled 2026-10-10, `sidebar.top-section-is-the-always-there-project`,
/// `sidebar.projects-heading`): the always-there project's items at the top with no heading row,
/// then a Projects section listing every other open project. Pure over the library headers so the
/// split is testable without a rendered List.
enum SidebarProjectSections {
    /// The heading over the projects a person set up, drawn in the platform's sidebar section style.
    static let projectsHeading = "Projects"

    /// Splits `items` (one per open project, in sidebar order) into the always-there project's
    /// (drawn headless at the top) and the rest (under `projectsHeading`, order kept).
    static func split<Item>(
        _ items: [Item],
        libraryId: (Item) -> UUID?,
        alwaysThereId: UUID
    ) -> (top: Item?, projects: [Item]) {
        let top = items.first { libraryId($0) == alwaysThereId }
        let projects = items.filter { libraryId($0) != alwaysThereId }
        return (top, projects)
    }

    /// Splits the projects by the Mac they live on (#6742): those of this Mac under Projects, and each remote Mac's in its own
    /// section, in the order the Macs first appear. `remoteHost` names the Mac a project is pinned to, nil for a local one.
    static func splitByMac<Item>(
        _ items: [Item], remoteHost: (Item) -> String?
    ) -> (local: [Item], remote: [(host: String, items: [Item])]) {
        var local: [Item] = []
        var remote: [(host: String, items: [Item])] = []
        for item in items {
            guard let host = remoteHost(item) else { local.append(item); continue }
            if let index = remote.firstIndex(where: { $0.host == host }) {
                remote[index].items.append(item)
            } else {
                remote.append((host, [item]))
            }
        }
        return (local, remote)
    }

    /// The header of a remote Mac's section: its name and the connection state beside it.
    enum RemoteState: String { case connected, reconnecting, offline }

    static func remoteHeader(name: String, state: RemoteState) -> String { "\(name) · \(state.rawValue)" }

    /// Whether the always-there project's section is drawn. A device whose engine is always another Mac's (an iPad or
    /// iPhone paired to a host) has no library of its own: its always-there slot shows a library only once the slot
    /// holds the host's paired library (`LibraryManager.adoptPairedRemoteLibrary`). Until then the slot is the
    /// device's own global package, which no engine serves, and drawing it put a library the iPad does not have in its
    /// sidebar. A Mac always draws its own.
    static func showsAlwaysThere(requiresExternalEngine: Bool, alwaysTherePath: String?, pairedLibraryPath: String) -> Bool {
        guard requiresExternalEngine else { return true }
        guard let alwaysTherePath, !pairedLibraryPath.isEmpty else { return false }
        let key: (String) -> String = { URL(fileURLWithPath: $0).standardizedFileURL.path }
        return key(alwaysTherePath) == key(pairedLibraryPath)
    }
}
