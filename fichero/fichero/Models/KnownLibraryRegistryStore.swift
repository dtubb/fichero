import FicheroAPIClient
import Foundation
import Observation

/// Observable domain store for the known-library registry — the recents/open
/// picker's source of truth. Relocated from `Views/Menu/FileMenuCommands.swift`
/// into the store layer (#3677) so it sits with the other `@Observable` stores
/// and is the single accessor for its endpoints (observable-data-layer mandate).
///
/// Endpoints owned (reached through the generated OpenAPI client, never a raw
/// URLSession):
///   - `GET  /api/registry`                    — on-disk known-library registry (local host)
///   - `POST /api/registry/add`                — record an opened/saved library
///   - `DELETE /api/registry/{library_path}`   — forget a library
///   - `GET  /api/authz/libraries`             — libraries this credential may open (remote host)
@MainActor
@Observable
final class KnownLibraryRegistryStore {
    static let shared = KnownLibraryRegistryStore()

    private(set) var libraries: [KnownLibraryMenuEntry] = []
    /// Which known paths exist on disk, stat-ed off the main actor on each refresh so the sidebar never stats in `body` (#9097).
    private(set) var pathsOnDisk: Set<String> = []
    /// `LibraryManager.canonicalLibraryKey` of each known path (it resolves symlinks, so it stats), computed with `pathsOnDisk`.
    private(set) var canonicalKeys: [String: String] = [:]
    private(set) var fetchError: String?

    private let apiClient: APIClient
    @ObservationIgnored private nonisolated(unsafe) var hostChangeObservation: NSObjectProtocol?

    /// `apiClient` is a test seam (a mock-transported client); the app uses `shared`. An injected
    /// client keeps its own host: following the app's host change rebound a test's mock client to
    /// another suite's host mid-test (a reconnect's registration went to second.tailnet.example).
    init(apiClient: APIClient? = nil) {
        self.apiClient = apiClient ?? APIClient()
        guard apiClient == nil else { return }
        // Rebind on a pairing / Settings host change (#2349) — otherwise the
        // known-library registry menu keeps querying the launch host (localhost)
        // after the app has moved to a remote engine.
        hostChangeObservation = NotificationCenter.default.addObserver(
            forName: EngineConfig.engineHostDidChangeNotification,
            object: nil,
            queue: nil
        ) { [weak self] _ in
            Task { @MainActor in
                self?.apiClient.reconfigure(baseURL: EngineConfig.host, transportMode: EngineConfig.transportMode)
            }
        }
    }

    deinit {
        if let hostChangeObservation {
            NotificationCenter.default.removeObserver(hostChangeObservation)
        }
    }

    /// Whether the app's engine is a remote Mac rather than the loopback/embedded
    /// engine. Remote hosts source the picker from the per-user authz endpoint
    /// (`/api/authz/libraries`) — role-aware, and NOT gated on the local
    /// filesystem — while local hosts keep using the on-disk registry (#3151).
    private var hostIsRemote: Bool { !BackendHost.appDefault.isLocal }

    func refresh() async {
        if hostIsRemote {
            await refreshAccessible()
        } else {
            await refreshRegistry()
        }
    }

    /// Local host: the on-disk known-library registry (`GET /api/registry`).
    private func refreshRegistry() async {
        do {
            let response = try await apiClient.api.listKnownLibrariesApiRegistryGet(.init())
            switch response {
            case .ok(let okResponse):
                let body = try okResponse.body.json
                // The always-there project is always open and has no name (ruled 2026-10-10): it is
                // never a recent project to open.
                let fresh = body.libraries.filter { !AlwaysThereProject.isPackage(path: $0.path) }.map(Self.menuEntry)
                let (onDisk, keys) = await Task.detached {
                    let paths = fresh.map(\.path)
                    return (Set(paths.filter { FileManager.default.fileExists(atPath: $0) }),
                            Dictionary(
                                paths.map { ($0, LibraryManager.canonicalLibraryKey(URL(fileURLWithPath: $0))) },
                                uniquingKeysWith: { first, _ in first }))
                }.value
                // Assign only on change: every assignment re-renders the sidebar, and this runs every 5 s.
                if fresh != libraries { libraries = fresh }
                if onDisk != pathsOnDisk { pathsOnDisk = onDisk }
                if !keys.allSatisfy({ canonicalKeys[$0.key] == $0.value }) { canonicalKeys.merge(keys) { _, new in new } }
                fetchError = nil
            default:
                fetchError = "Unexpected response from registry"
            }
        } catch {
            fetchError = error.localizedDescription
        }
        await refreshOpenPaths()
    }

    /// Keys paths the sidebar shows open (they may be spelled differently from the known list) off the main actor, so
    /// `ClosedProjectRows` never matches an open project by spelling alone (#9097).
    func cacheKeys(for paths: [String]) async {
        let missing = paths.filter { canonicalKeys[$0] == nil }
        guard !missing.isEmpty else { return }
        let keys = await Task.detached {
            Dictionary(
                missing.map { ($0, LibraryManager.canonicalLibraryKey(URL(fileURLWithPath: $0))) },
                uniquingKeysWith: { first, _ in first })
        }.value
        canonicalKeys.merge(keys) { _, new in new }
    }

    private static func menuEntry(_ lib: Components.Schemas.KnownLibrary) -> KnownLibraryMenuEntry {
        KnownLibraryMenuEntry(
            id: lib.id ?? lib.path,
            path: lib.path,
            name: lib.name,
            addedAt: lib.addedAt,
            lastAccessed: lib.lastAccessed
        )
    }

    /// The libraries the engine HAS OPEN (`GET /api/registry/open`), which is what launch mirrors
    /// (#5228). The known list above is every library ever added -- fifteen on the maintainer's
    /// engine -- and reconciling against it opened every one of them at launch. nil when the fetch
    /// failed, so nothing is reconciled against a stale answer.
    private(set) var openPaths: [String]?

    /// The host each open project's synced copy names, by project path, as the engine validated it (#5898).
    private(set) var syncedHosts: [String: SyncedHostRecord] = [:]

    /// The engine's words for a project on a network volume or in a synced folder, by project path (#8082).
    private(set) var volumeWarnings: [String: String] = [:]

    private func refreshOpenPaths() async {
        do {
            let response = try await apiClient.api.listOpenLibrariesApiRegistryOpenGet(.init())
            if case .ok(let okResponse) = response {
                let handles = try okResponse.body.json.libraries
                openPaths = handles.map(\.path)
                volumeWarnings = Dictionary(uniqueKeysWithValues: handles.compactMap { handle in
                    handle.volumeWarning.map { (handle.path, $0) }
                })
                syncedHosts = Dictionary(uniqueKeysWithValues: handles.compactMap { handle in
                    handle.syncedHost.map {
                        (handle.path, SyncedHostRecord(hostURL: $0.hostURL, hostName: $0.hostName, person: $0.person))
                    }
                })
            } else {
                openPaths = nil
            }
        } catch {
            openPaths = nil
        }
    }

    /// Remote host: the libraries this credential may open (#3151), from
    /// `GET /api/authz/libraries`. Ordered recents-first using the per-host MRU
    /// so the picker leads with what the user actually opens on this engine.
    private func refreshAccessible() async {
        do {
            let response = try await apiClient.api.listAccessibleLibrariesApiAuthzLibrariesGet()
            switch response {
            case .ok(let okResponse):
                let body = try okResponse.body.json
                let entries = body.items.map { lib in
                    KnownLibraryMenuEntry(
                        id: lib.libraryPath,
                        path: lib.libraryPath,
                        name: lib.libraryName,
                        addedAt: nil,
                        lastAccessed: nil
                    )
                }
                let recents = RemoteLibraryRecents.paths(forHost: EngineConfig.host.absoluteString)
                libraries = Self.recentsFirst(entries, recents: recents)
                fetchError = nil
            default:
                fetchError = "Unexpected response from libraries"
            }
        } catch {
            fetchError = error.localizedDescription
        }
    }

    /// Partition `entries` so any whose path is in `recents` come first, in
    /// recents order; the rest keep the server order. A partition (not a
    /// comparator sort) because Swift's `sort` isn't guaranteed stable — the
    /// non-recent tail must preserve the server's ordering exactly. (#3151)
    static func recentsFirst(
        _ entries: [KnownLibraryMenuEntry],
        recents: [String]
    ) -> [KnownLibraryMenuEntry] {
        guard !recents.isEmpty else { return entries }
        let byPath = Dictionary(entries.map { ($0.path, $0) }, uniquingKeysWith: { first, _ in first })
        let head = recents.compactMap { byPath[$0] }
        let recentPaths = Set(recents)
        let tail = entries.filter { !recentPaths.contains($0.path) }
        return head + tail
    }

    /// Paths already noted this session (#5228): launch opened each library twice (restore, then
    /// again at ready), and each note was a POST plus a full re-fetch of the registry and open list --
    /// 12 adds and 24 reads for six libraries on the maintainer's launch.
    private var notedThisSession: Set<String> = []

    func noteOpenedLibrary(url: URL, displayName: String?) async {
        guard !LibraryManager.shared.isTemporaryLibrary(url) else { return }
        guard url.pathExtension.lowercased() == "fichero" else { return }
        let path = url.path.nfcNormalized
        guard notedThisSession.insert(path).inserted else { return }
        let alreadyKnown = libraries.contains { $0.path.nfcNormalized == path }

        do {
            // NFC-normalize path + name (#3076) so the global registry keys this
            // library canonically and never records a second NFD variant.
            // `POST /api/registry/add` via the shared typed client (#3030).
            let response = try await apiClient.api.addKnownLibraryApiRegistryAddPost(
                query: .init(
                    path: url.path.nfcNormalized,
                    name: (displayName ?? url.lastPathComponent).nfcNormalized
                )
            )
            // A library already in the list keeps its row; a NEW one is appended from the
            // row the registry returned. On a remote host the list is the credential's
            // accessible libraries, not the registry, so nothing is appended there.
            if case .ok(let okResponse) = response, !alreadyKnown, !hostIsRemote {
                let added = try okResponse.body.json
                if !AlwaysThereProject.isPackage(path: added.path) {
                    libraries.append(Self.menuEntry(added))
                }
            }
        } catch {
            // Best-effort only: menu recents should never block opening/saving a library.
        }
    }

    /// Register an open library AGAIN after the app reconnects to an engine (#5468). The engine
    /// serves a library the owner registered only until it stops, so a restarted engine refuses
    /// every open library (403, `library_outside_allowed_locations`) until it is registered again.
    /// The change stream's reconnect calls this; it is the SAME `POST /api/registry/add` as an
    /// open, with this session's de-dup (#5228) lifted for the one path.
    func noteReconnected(url: URL, displayName: String?) async {
        notedThisSession.remove(url.path.nfcNormalized)
        await noteOpenedLibrary(url: url, displayName: displayName)
    }

    func remove(path: String) async {
        // Compare/address by NFC (#3076): registry entries from `refresh()` are
        // NFC (backend #3071), so normalize the incoming path or an NFD caller
        // would fail to match and silently leave the entry behind.
        let path = path.nfcNormalized
        do {
            // `DELETE /api/registry/{library_path}` (#3030); the runtime
            // percent-encodes the path param, and the backend decodes it back.
            let response = try await apiClient.api.removeKnownLibraryApiRegistryLibraryPathDelete(
                path: .init(libraryPath: path)
            )
            if case .ok = response {
                libraries.removeAll { $0.path.nfcNormalized == path }
            }
        } catch {
            // A failed removal leaves the row where it is.
        }
    }

    func clearAll() async {
        let paths = libraries.map(\.path)
        for path in paths {
            await remove(path: path)
        }
    }
}

struct KnownLibraryMenuEntry: Identifiable, Equatable {
    let id: String
    let path: String
    let name: String?
    let addedAt: Date?
    let lastAccessed: Date?

    var displayName: String {
        if let trimmedName = name?.trimmingCharacters(in: .whitespacesAndNewlines),
           !trimmedName.isEmpty {
            return trimmedName
        }

        return URL(fileURLWithPath: path).deletingPathExtension().lastPathComponent
    }
}

/// #9097 (owner 2026-12-30): a project the engine knows (created or opened from the CLI, MCP or AppleScript included) that the
/// sidebar does not show open appears there dimmed; clicking it opens it.
enum ClosedProjectRows {
    /// The known projects to show closed: not open here, not the always-there project, and still on disk (a missing
    /// package has its own row).
    /// `keys` are the store's precomputed canonical keys for the known and the open paths; a path it does not hold yet (a
    /// project opened a moment ago) is keyed by its standardised spelling, which touches no disk, until `cacheKeys` has it.
    static func rows(
        known: [KnownLibraryMenuEntry], openPaths: [String], exists: (String) -> Bool, keys: [String: String] = [:]
    ) -> [KnownLibraryMenuEntry] {
        let key: (String) -> String = { keys[$0] ?? ($0 as NSString).standardizingPath.precomposedStringWithCanonicalMapping.lowercased() }
        let open = Set(openPaths.map(key))
        var seen = Set<String>()
        return known.filter { entry in
            !AlwaysThereProject.isPackage(path: entry.path) && !open.contains(key(entry.path))
                && exists(entry.path) && seen.insert(key(entry.path)).inserted
        }
    }
}
