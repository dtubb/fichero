import FicheroAPIClient
import OSLog
import SwiftUI

extension LibraryManager {

    // MARK: - Public Helpers

    /// Check if a library URL is a temporary unsaved library
    /// Uses standardized paths to prevent path traversal attacks
    func isTemporaryLibrary(_ url: URL) -> Bool {
        let tempDir = FileManager.default.temporaryDirectory.standardizedFileURL
        let standardizedURL = url.standardizedFileURL

        // Ensure the path doesn't contain directory traversal
        guard !standardizedURL.path.contains("..") else {
            return false
        }

        return standardizedURL.path.hasPrefix(tempDir.path) &&
            standardizedURL.lastPathComponent.hasPrefix("Untitled-")
    }

    /// Canonical identity key for a library URL (#4517).
    ///
    /// `URL ==` is the wrong comparison for "is this the same library": two URLs
    /// for the SAME package compare unequal whenever their directory-hood
    /// differs. `appendingPathComponent` (Global, built during App init before
    /// the package exists) yields a non-directory URL; `URL(fileURLWithPath:)`
    /// (restore, run again by `refreshAfterBackendBecameReady` AFTER the engine
    /// has created the package) probes the filesystem and yields a DIRECTORY URL
    /// with a trailing slash. `openLibrary`'s raw `URL ==` dedup therefore missed
    /// the match and opened a second Global.
    ///
    /// Uses platform normalization — `standardizedFileURL` (resolves `.`, `..`
    /// and the trailing slash), `resolvingSymlinksInPath` — plus the repo's
    /// existing NFC path normalization (#3076), so an NFD variant of the same
    /// path is the same library.
    ///
    /// One explicit rung the platform does NOT give (#4529):
    /// `resolvingSymlinksInPath` resolves only components that EXIST and strips
    /// `/private` only when the result names an existing file — so for a path
    /// that is not on disk yet (or a registry row for a package on another
    /// machine's clock), `/var/…` and `/private/var/…` stay two spellings of
    /// one location. Those aliases are a fixed macOS triple (`/var`, `/tmp`,
    /// `/etc` are symlinks into `/private`), and temporary libraries live under
    /// `/var/folders/…`, so the `/private` prefix is folded away
    /// deterministically here. `key(x) == key(y)` must answer "same package",
    /// existence notwithstanding.
    nonisolated static func canonicalLibraryKey(_ url: URL) -> String {
        // Lower-cased (#4530): the default macOS volumes are case-insensitive, so `/Volumes/a/Lib.fichero` and
        // `/volumes/a/lib.fichero` are one package and one library.
        let path = url.standardizedFileURL.resolvingSymlinksInPath().path.nfcNormalized.lowercased()
        for alias in ["/private/var/", "/private/tmp/", "/private/etc/"]
        where path.hasPrefix(alias) {
            return String(path.dropFirst("/private".count))
        }
        return path
    }

    // MARK: - Internal Helpers

    /// Called after EmbeddedBackendService has connected to either the external
    /// development engine or the bundled engine. Until this point, restored
    /// libraries exist as UI state only and do not fire API requests (#1163).
    func backendDidBecomeReady() async {
        backendIsReady = true
        runOpensWaitingForTheEngine()
        for library in openLibraries { library.reconfigureBackendHost() }
        // THE FRONT LIBRARY FIRST (#5228): every open library was loaded one after another, each with
        // its open-time migrations, before launch finished -- 24 s measured with seven open. The
        // library the window shows is loaded and awaited; the others follow in the background, so the
        // sidebar and the front library are usable while the rest arrive.
        let order = Self.frontFirst(openLibraries.map(\.id), front: currentLibraryId)
        launchOpenOrder = order
        let byId = Dictionary(openLibraries.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        guard let frontId = order.first, let front = byId[frontId] else { return }
        await loadLibraryDataIfNeeded(for: front)
        // The two moments a launch is measured by (maintainer, 2026-09-28: "then you know when it's
        // ready"): the front library usable, then every open library loaded. A load parked on a
        // grant returns at once; that is not "ready", so it says so.
        if isLoaded(front.id) {
            LaunchProfile.milestone("front library ready")
        } else {
            LaunchProfile.milestone("front library load deferred", detail: front.displayName)
        }
        let rest = order.dropFirst().compactMap { byId[$0] }
        guard !rest.isEmpty else {
            LaunchProfile.milestone("all libraries ready", detail: "1 library")
            launchOpenOrder = []
            return
        }
        // All at once, not one after another (#5228): each load is engine round trips, and the engine
        // opens libraries under per-library locks, so six sequential ~0.4 s loads were 2.4 s of waiting.
        Task(priority: .utility) { @MainActor in
            let loads = rest.map { library in
                Task { @MainActor in await self.loadLibraryDataIfNeeded(for: library) }
            }
            for load in loads { await load.value }
            LaunchProfile.milestone("all libraries ready", detail: "\(rest.count + 1) libraries")
            self.launchOpenOrder = []  // the opening is over: a later refetch is not an opening (#6430)
        }
    }

    /// The load order at ready (#5228): the front library, then the others in their open order.
    nonisolated static func frontFirst(_ ids: [UUID], front: UUID?) -> [UUID] {
        guard let front, ids.contains(front) else { return ids }
        return [front] + ids.filter { $0 != front }
    }

    /// The library-side effects that fire when the engine reaches `.ready`,
    /// shared by BOTH platforms (#3113): refresh the known-library registry,
    /// adopt a paired remote library (self-guarded — a no-op unless the host is
    /// external), then reload every open library's data. This is the ONE place
    /// the ready transition hangs its side effects, replacing the copy in
    /// `FicheroApp.connectBackend` and `FicheroApp_iOS.reconnectToConfiguredHost`.
    /// The heartbeat (AppState) and iOS capture-queue resume layer on in the
    /// callers, since those aren't library concerns.
    /// The ready transition's restore: none when the launch already restored (#8258).
    func restoreSavedLibrariesAtLaunch() {
        restoreSavedLibraries()
        savedLibrariesRestoredAtLaunch = true
    }

    func restoreSavedLibrariesUnlessDoneAtLaunch() {
        if !savedLibrariesRestoredAtLaunch { restoreSavedLibraries() }
    }

    func refreshAfterBackendBecameReady() async {
        // Flip readiness before any library work so restore's registry writes
        // cannot race the engine's socket bind.
        backendIsReady = true
        runOpensWaitingForTheEngine()
        // The paired host's library BEFORE anything loads (#6555): adopting it after `backendDidBecomeReady` let the guest's own
        // local `global.fichero` load first, a path the remote host rejects (403) and the load retried.
        adoptPairedRemoteLibrary()
        restoreSavedLibrariesUnlessDoneAtLaunch()
        LaunchProfile.milestone("saved libraries restored")
        // The libraries the app restored load NOW, beside the registry fetch, not after it (#5228):
        // a restored library is never dropped by the reconcile (3cf1e94cf), so its load needs
        // nothing the registry says. The reconcile then adds the engine's other open libraries,
        // each of which loads itself as it opens (`openLibrary` -> `loadAndRegister`).
        async let registryRefreshed: Void = KnownLibraryRegistryStore.shared.refresh()
        await backendDidBecomeReady()
        await registryRefreshed
        LaunchProfile.milestone("library registry refreshed")
        adoptPairedRemoteLibrary()
        await adoptHostLibraryWhenPairingCarriedNone()
        reconcileOpenLibrariesFromRegistry()
    }

    /// The open set the app shows must MIRROR the backend registry — the set of
    /// libraries the engine actually has open (#3393). Local UserDefaults restore
    /// alone drifts: the backend can hold a dozen open while the sidebar shows two
    /// (or shows one the backend already closed). Reconcile against the registry
    /// the store just fetched: open any registry library not yet open, and drop
    /// any open (non-Global) library the backend no longer lists.
    ///
    /// Local embedded backend only. For a remote host the registry is
    /// recents/known, NOT the set open for remote use (see
    /// `adoptPairedRemoteLibrary`), so remote reconciliation would over-open.
    func reconcileOpenLibrariesFromRegistry() {
        guard !EngineConfig.requiresExternalBackendConnection else { return }

        let registryPaths = KnownLibraryRegistryStore.shared.libraries.map(\.path)
        // Only reconcile against a snapshot that actually refreshed (#3988): a
        // failed fetch leaves `libraries` at its STALE value, so reconciling then
        // could drop a genuinely-open library against data we know is out of date.
        guard Self.shouldReconcile(
            fetchError: KnownLibraryRegistryStore.shared.fetchError,
            registryPaths: registryPaths
        ) else { return }

        let appOpen = openLibraries.map { (id: $0.id, path: $0.url.path) }
        let plan = Self.registryReconciliation(
            openLibraries: appOpen, registryPaths: registryPaths, globalLibraryId: Self.globalLibraryId
        )
        // OPEN only what the engine has open (#5228): the known registry is every library ever added,
        // and opening each of them made launch wait for ten libraries when four were open. DROP still
        // follows the known registry: a library removed from it entirely leaves the app too.
        let engineOpen = KnownLibraryRegistryStore.shared.openPaths ?? []
        let pathsToOpen = Self.registryReconciliation(
            openLibraries: appOpen, registryPaths: engineOpen, globalLibraryId: Self.globalLibraryId
        ).pathsToOpen

        for path in pathsToOpen {
            let url = URL(fileURLWithPath: path)
            // Skip registry entries whose package is gone from disk — opening a
            // missing package would just fail; the backend row is stale.
            guard FileManager.default.fileExists(atPath: url.path) else { continue }
            _ = openLibrary(at: url, makeCurrent: false)
        }
        // NEVER drop a library the app itself restored (ruled 2026-09-28: the app says what is open).
        // A saved library missing from the known registry was closed here at launch -- the maintainer's
        // SCOOP Demo and Istmina Full, whose registry entries had been lost.
        let saved = Set(getSavedLibraryPaths().map { Self.canonicalLibraryKey(URL(fileURLWithPath: $0)) })
        for id in plan.idsToDrop {
            if let library = getLibrary(id: id), saved.contains(Self.canonicalLibraryKey(library.url)) {
                continue
            }
            // NEVER drop a temporary (unsaved) library (2026-08-25): the
            // engine no longer registers TMPDIR staging packages (the
            // ghost-library fix), so a create-in-flight library is always
            // absent from the registry — dropping it here would yank the
            // library out from under the save panel.
            if let library = getLibrary(id: id), isTemporaryLibrary(library.url) {
                continue
            }
            // Local drop only — the backend already closed it (it's absent from
            // the registry), so no backend DELETE, unlike closeAndUnregisterLibrary.
            closeLibrary(id)
        }
    }

    /// Pure decision for whether `reconcileOpenLibrariesFromRegistry` may act on
    /// the current registry snapshot (#3988). Extracted so the guard is testable
    /// without the store / network.
    ///
    /// Reconcile ONLY when the last fetch had no error AND returned a non-empty
    /// set. A `fetchError` means `libraries` is stale (the failed fetch left the
    /// previous value in place) — reconciling could false-drop an open library.
    /// An empty list is still treated as "don't touch": it is ambiguous between a
    /// genuinely-empty backend registry and a fetch that failed on a cold store,
    /// and clearing the sidebar on that ambiguity is the worse failure. Turning a
    /// SUCCESSFUL-empty response into a reconcile-to-empty is deferred to #3988
    /// follow-up — it must first resolve the restore→registry-write ordering
    /// (a restored library's `noteOpenedLibrary` can still be in flight here).
    static func shouldReconcile(fetchError: String?, registryPaths: [String]) -> Bool {
        fetchError == nil && !registryPaths.isEmpty
    }

    /// Pure set-diff between the app's open libraries and the backend registry
    /// (#3393). Extracted so the reconciliation logic is unit-testable without
    /// LibraryReference / FileManager / network side effects.
    ///
    /// Identity is `canonicalLibraryKey` — the ONE answer to "is this the same
    /// library" (#4517/#4529), not a second NFC-only rule. Comparing raw
    /// NFC paths made `/var/folders/…` vs `/private/var/…` (where temporary
    /// libraries live — `/var` is a symlink) read as two different libraries,
    /// so one plan simultaneously DROPPED the open library and REOPENED the
    /// same package, losing its UUID and every window bound to it; a trailing
    /// slash did the same. A registry row listed twice is also planned once.
    static func registryReconciliation(
        openLibraries: [(id: UUID, path: String)],
        registryPaths: [String],
        globalLibraryId: UUID
    ) -> (pathsToOpen: [String], idsToDrop: [UUID]) {
        let key: (String) -> String = { canonicalLibraryKey(URL(fileURLWithPath: $0)) }
        let registrySet = Set(registryPaths.map(key))
        let openSet = Set(openLibraries.map { key($0.path) })

        var plannedOpens: Set<String> = []
        var pathsToOpen: [String] = []
        for path in registryPaths {
            let candidate = key(path)
            if !openSet.contains(candidate), plannedOpens.insert(candidate).inserted {
                pathsToOpen.append(path)
            }
        }
        let idsToDrop = openLibraries
            .filter { $0.id != globalLibraryId && !registrySet.contains(key($0.path)) }
            .map(\.id)
        return (pathsToOpen, idsToDrop)
    }

    func reconfigureGeneratedClientsForCurrentHost() {
        for library in openLibraries {
            library.reconfigureBackendHost()
        }
    }

    /// Remote clients use only the library path explicitly advertised by the
    /// host's pairing payload. Do not infer from the host registry: registry
    /// entries are recents/known libraries, not the set currently open for
    /// remote use.
    func adoptPairedRemoteLibrary() {
        pairedMachines = PairedMachineStore.load()
        guard EngineConfig.requiresExternalBackendConnection else { return }
        let path = RemoteAccessConfig.pairedLibraryPath
        guard !path.isEmpty else { return }
        adoptRemoteLibrary(at: path)
    }

    /// A guest paired without a library path (a code-only pairing with a nearby Mac, an older invite) asks the host which
    /// libraries its credential may open and adopts the host's, never keeping its own local path as the library it sends
    /// to a remote host (`sharing.guest-addresses-the-hosts-library`, #5965). One code path for the Mac guest and the iPhone:
    /// both reach it from the engine-ready transition and the host switch. Remembered like a path from the invite.
    func adoptHostLibraryWhenPairingCarriedNone(
        accessible: () async throws -> [String] = { try await PairingService(apiRoot: EngineConfig.host).accessibleLibraryPaths() }
    ) async {
        guard EngineConfig.requiresExternalBackendConnection, RemoteAccessConfig.pairedLibraryPath.isEmpty else { return }
        do {
            switch GuestLibraryChoice.choose(paired: "", accessible: try await accessible()) {
            case .path(let path):
                EngineConfig.defaults.set(path, forKey: RemoteAccessConfig.pairedLibraryPathKey)
                guestLibraryProblem = nil
                adoptRemoteLibrary(at: path)
            case .none:
                guestLibraryProblem = .noneServed
                dropLocalLibraryForRemoteHost()
            }
        } catch {
            libraryManagerLogger.error("Could not ask the host which libraries it serves: \(error.localizedDescription, privacy: .public)")
            guestLibraryProblem = .asking(failedWith: error)
            dropLocalLibraryForRemoteHost()
        }
    }

    /// With no library the host serves for this guest, no library of the guest's OWN is the current one: its local path is never
    /// what a remote host is asked about.
    private func dropLocalLibraryForRemoteHost() {
        let local = openLibraries.filter { $0.id == Self.globalLibraryId || $0.id == currentLibraryId }
        let ids = Set(local.map(\.id))
        removeOpenLibraries(ids)
        // Never fall to another LOCAL library (a guest Mac has several): only a library of the host, else none.
        let hosts = openLibraries.filter { $0.url.path == RemoteAccessConfig.pairedLibraryPath }.map(\.id)
        currentLibraryId = GuestLibraryChoice.current(after: currentLibraryId, dropped: ids, hostLibraries: hosts)
    }

    private func adoptRemoteLibrary(at path: String) {

        let remoteURL = URL(fileURLWithPath: path)
        if let current = globalLibrary, current.url.path == remoteURL.path {
            current.reconfigureBackendHost()
            return
        }

        let library = LibraryReference(
            url: remoteURL,
            document: FicheroDocument(),
            displayName: remoteURL.deletingPathExtension().lastPathComponent,
            id: Self.globalLibraryId,
            startAccessing: false
        )

        // The library this replaces may already be live (its window started the Activity poll and the change stream with the
        // guest's own local path, #6555): stop them, or they keep sending that path to the remote host every two seconds.
        for replaced in openLibraries where replaced.id == Self.globalLibraryId {
            replaced.activityStore.stop()
            replaced.changeStream.stop()
        }
        removeOpenLibraries([Self.globalLibraryId])
        openLibraries.insert(library, at: 0)
        currentLibraryId = library.id
        libraryLoadStates = libraryLoadStates.filter { $0.value == .awaitingGrant }
        libraryManagerLogger.info("Adopted paired remote library: \(remoteURL.path, privacy: .public)")
    }

    /// The one way a project leaves the open list: its security scope stops, its load state and retry count go, and it
    /// is taken out (`engine.library-scope-stopped-on-every-removal`). Callers keep their own follow-up (saved list,
    /// current library, undo steps).
    func removeOpenLibraries(_ ids: Set<UUID>) {
        for library in openLibraries where ids.contains(library.id) {
            library.stopAccessingSecurityScope()
            library.activityStore.stop()
            library.changeStream.stop()
            SegmentStore.forget(service: library.segmentService)
            FlaggedLineStore.forget(service: library.segmentService)
            ArtifactEntityStore.forget(artifactService: library.artifactService)
        }
        for id in ids {
            libraryLoadStates.removeValue(forKey: id)
            libraryLoadRetryAttempts.removeValue(forKey: id)
        }
        openLibraries.removeAll { ids.contains($0.id) }
    }

    /// Starts a library load immediately when the backend is ready, otherwise
    /// leaves it queued for backendDidBecomeReady().
    func scheduleLoadWhenBackendReady(for library: LibraryReference) {
        guard backendIsReady else {
            libraryManagerLogger.info("Deferring library load until backend ready: \(library.displayName)")
            return
        }

        Task { @MainActor in
            await loadLibraryDataIfNeeded(for: library)
        }
    }

    /// The post-ready grant sweep finished — every persisted bookmark the
    /// engine will ever accept has now been re-sent. Any library still gated
    /// in `.awaitingGrant` is stuck on a pre-auth grant failure
    /// (the 401 race, 2026-08-21): clear the gates and rerun the loads.
    /// The engine already holds every library's grant, because it was spawned with them (#5228). A
    /// library's pre-ready grant attempt fails against the not-yet-authenticated engine and parks its
    /// load until the post-ready grant sweep, which put the whole sweep in front of the first load.
    /// Nothing is waiting on a grant here, so nothing is parked; `backendDidBecomeReady` loads them.
    func engineHoldsLibraryGrants() {
        libraryLoadStates = libraryLoadStates.filter { $0.value != .awaitingGrant }
    }

    func grantSweepDidComplete() {
        let stuck = Set(libraryLoadStates.filter { $0.value == .awaitingGrant }.keys)
        guard !stuck.isEmpty else { return }
        libraryLoadStates = libraryLoadStates.filter { $0.value != .awaitingGrant }
        for library in openLibraries where stuck.contains(library.id) {
            libraryManagerLogger.info(
                "Grant sweep unstuck deferred library load: \(library.displayName)"
            )
            scheduleLoadWhenBackendReady(for: library)
        }
    }

    /// Whether a window that sees the engine ready should ask for its library's load itself (#7078): the library is
    /// neither loaded nor loading. A load the window's launch began before the engine was ready parks silently, and
    /// the pane's spinner (engine ready, library not loaded) never clears unless something asks again.
    nonisolated static func windowShouldAskForLoad(engineReady: Bool, loaded: Bool, loading: Bool) -> Bool {
        engineReady && !loaded && !loading
    }

    /// The window's re-ask once the engine is ready (#7078). A grant gate still set is left alone: it may be a grant
    /// in flight, and releasing it would let the load read the package before the sandbox grant lands (#3986-A, #3773).
    /// A grant that failed clears its own gate (`grantDidFail`), so a gate that is set is never stale here.
    func askForLoadOnEngineReady(_ library: LibraryReference, engineReady: Bool) async {
        guard Self.windowShouldAskForLoad(
            engineReady: engineReady,
            loaded: isLoaded(library.id),
            loading: loadState(for: library.id) == .loading
        ) else { return }
        await loadLibraryDataIfNeeded(for: library)
    }

    /// The same re-ask, started and not awaited: the caller goes on to start its streams while the load runs (#7078).
    @discardableResult
    func askForLoadOnEngineReadyInBackground(_ library: LibraryReference, engineReady: Bool) -> Task<Void, Never> {
        Task { @MainActor in
            await askForLoadOnEngineReady(library, engineReady: engineReady)
        }
    }

    /// The open-time sandbox grant threw, so its engineWork leg will never clear the gate: clear it here, so the
    /// window's re-ask loads the library and the load reports its own failure (#7078).
    func grantDidFail(for library: LibraryReference) {
        clearLoadState(.awaitingGrant, for: library.id)
    }

    /// Initialize the backend database and load app data once per library.
    /// Re-entrant guards avoid duplicate startup tasks when the
    /// window, restore, and backend-ready paths all observe the same library.
    func loadLibraryDataIfNeeded(for library: LibraryReference) async {
        // A security-scoped library must wait for its sandbox grant (#3986-A). The
        // grant's own engineWork re-enters here once it lands; until then this
        // path (restore / backendDidBecomeReady iterating open libraries) must not
        // read the package first and lose the #3773 race.
        guard loadState(for: library.id) != .awaitingGrant else {
            libraryManagerLogger.info(
                "Deferring library load until sandbox grant completes: \(library.displayName)"
            )
            return
        }

        switch loadState(for: library.id) {
        case .loaded, .loading, .awaitingGrant: return
        case .notLoaded, .failed: break
        }
        // A remote host serves only its own library (#6555): never load the guest's local one against it.
        guard GuestLibraryChoice.mayLoad(
            libraryPath: library.url.path, remoteHost: EngineConfig.requiresExternalBackendConnection,
            pairedPath: RemoteAccessConfig.pairedLibraryPath
        ) else { return }

        setLoadState(.loading, for: library.id)
        defer { clearLoadState(.loading, for: library.id) }

        // Ensure the .fichero package exists on disk (mkdir + Info.plist). Moved
        // off LibraryManager.shared's synchronous init so it no longer runs before
        // the first frame; idempotent, so running it per library is safe (#3974).
        LaunchProfile.milestone("library load starts", detail: library.displayName)
        createPackageStructure(at: library.url)
        await initializeBackendDatabase(for: library)
        LaunchProfile.milestone("library initialized", detail: library.displayName)
        await loadLibraryData(for: library)
        LaunchProfile.milestone("library data loaded", detail: library.displayName)

        // A load that FAILED must not be marked loaded (#3986-B). DocumentStore
        // swallows a load error into `error`/`isConnected=false` (it never throws),
        // so a load that exhausts the #3972 retry would otherwise be recorded as
        // done forever — sidebar stuck empty until relaunch. Leave it unloaded so
        // the next trigger (heartbeat / reconnect / window .task) retries.
        let store = library.documentStore
        // The WORKFLOW leg counts too (user, 2026-08-20: Run Workflow menus
        // and the Data-menu picker sat on "No workflows available" all
        // session): a boot-window 401 could fail the workflow load while the
        // document load succeeded, and "loaded" then froze the empty store
        // forever. A failed workflow leg leaves the library unloaded so the
        // same retry machinery re-runs the whole load.
        let workflowLegFailed = FeatureManager.shared.isVisible(.workflows)
            && !Self.libraryLoadSucceeded(
                error: library.workflowStore.error,
                isConnected: library.workflowStore.isConnected
            )
        guard Self.libraryLoadSucceeded(error: store.error, isConnected: store.isConnected),
              !workflowLegFailed else {
            // C3: say WHY, and say WHERE. "Library load failed" with no cause is
            // what a library refused by the engine's path allowlist
            // (`_is_allowed_library_path`, api/main.py) looked like from here —
            // six identical lines and an unloaded library. The store already
            // holds the engine's own sentence; log it, and the package path,
            // because "not in an allowed location" means nothing without it.
            libraryManagerLogger.error(
                """
                Library load failed — leaving unloaded for retry: \
                \(library.displayName, privacy: .public) at \
                \(library.url.path, privacy: .public) — \
                \(Self.loadFailureReason(error: store.error, isConnected: store.isConnected), privacy: .public)
                """
            )
            // The host refused this library: another try sends the same path (#6555). Stop, and say so.
            setLoadState(
                .failed(Self.loadFailureReason(error: store.error, isConnected: store.isConnected)), for: library.id
            )
            if GuestLibraryChoice.isLibraryRefusal(store.error) { guestLibraryProblem = .refused; return }
            scheduleLoadRetry(for: library)
            return
        }

        libraryLoadRetryAttempts.removeValue(forKey: library.id)
        guestLibraryProblem = nil  // a project of the host loaded: the problem bar's sentence is no longer true
        // NOTHING creates an Inbox (ruling 2026-08-31). `ensureInboxFolder` ran
        // here on every successful load: it seeded a brand-new library with a
        // folder it had no use for and re-created a deleted one forever. Loose
        // files dropped on the library land at the ROOT, which the sidebar and
        // the library pane both show, so there is nothing for an Inbox to
        // rescue. The function is gone with the call.
        setLoadState(.loaded, for: library.id)
        librariesLoadVersion += 1
    }

    /// "Leaving unloaded for retry" needs a retryer (2026-08-12: "the library
    /// isn't properly opened until the second time I open it"). The triggers
    /// the #3986-B comment counted on — backend-ready, window `.task` — all
    /// fire BEFORE or AT load time, so a load that failed once had nothing
    /// left to re-enter it short of the user reopening the library. Retry a
    /// bounded burst with backoff; on exhaustion the counter resets so a
    /// later manual reopen gets a fresh burst.
    func scheduleLoadRetry(for library: LibraryReference) {
        let attempt = (libraryLoadRetryAttempts[library.id] ?? 0) + 1
        guard attempt <= Self.maxLibraryLoadRetries else {
            libraryLoadRetryAttempts.removeValue(forKey: library.id)
            libraryManagerLogger.error(
                "Library load retries exhausted for \(library.displayName, privacy: .public) — waiting for reopen"
            )
            return
        }
        libraryLoadRetryAttempts[library.id] = attempt
        let delay = Double(attempt) * 2.0
        libraryManagerLogger.info(
            """
            Retrying library load in \(Int(delay))s \
            (attempt \(attempt)/\(Self.maxLibraryLoadRetries)): \
            \(library.displayName, privacy: .public)
            """
        )
        Task { @MainActor in
            try? await Task.sleep(for: .seconds(delay))
            // The library may have been closed while we slept.
            guard openLibraries.contains(where: { $0.id == library.id }) else { return }
            await loadLibraryDataIfNeeded(for: library)
        }
    }

    static let maxLibraryLoadRetries = 3

    /// Pure success test for a library's data load (#3986-B). `DocumentStore`
    /// signals a failed `loadCollections()` by leaving `error` non-nil and
    /// `isConnected == false` rather than throwing, so a load only counts as
    /// successful when the collections fetch connected AND recorded no error.
    /// Extracted so the load-gating decision is testable without the store.
    static func libraryLoadSucceeded(error: Error?, isConnected: Bool) -> Bool {
        error == nil && isConnected
    }

    /// Why a load did not succeed, in words (C3).
    ///
    /// `libraryLoadSucceeded` is a boolean that can be false for two different
    /// reasons — a recorded error, or a store that simply never connected — and
    /// a boolean false for two reasons is exactly what makes a log line
    /// unactionable. This says which, and when there IS an error it repeats the
    /// engine's own sentence rather than a label of our own invention.
    /// Pure, so the wording is pinned by a test.
    static func loadFailureReason(error: Error?, isConnected: Bool) -> String {
        if let error {
            return error.localizedDescription
        }
        if !isConnected {
            return "the store never connected (no error was recorded)"
        }
        return "no failure recorded — this load should have succeeded"
    }

    /// Create the .fichero package directory structure
    func createPackageStructure(at url: URL) {
        let fileManager = FileManager.default

        do {
            // Create the package directory if it doesn't exist
            if !fileManager.fileExists(atPath: url.path) {
                try fileManager.createDirectory(at: url, withIntermediateDirectories: true)
                libraryManagerLogger.info("Created .fichero package directory: \(url.path)")
            }

            // Create required subdirectories
            let contentsDir = url.appendingPathComponent("Contents")
            try fileManager.createDirectory(at: contentsDir, withIntermediateDirectories: true)

            // Create a simple plist to mark this as a package
            let infoPlistURL = contentsDir.appendingPathComponent("Info.plist")
            if !fileManager.fileExists(atPath: infoPlistURL.path) {
                let plistContent = """
                <?xml version="1.0" encoding="UTF-8"?>
                <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
                <plist version="1.0">
                <dict>
                    <key>CFBundleIdentifier</key>
                    <string>app.fichero.fichero.library</string>
                    <key>CFBundleName</key>
                    <string>\(url.deletingPathExtension().lastPathComponent)</string>
                </dict>
                </plist>
                """
                try plistContent.write(to: infoPlistURL, atomically: true, encoding: .utf8)
            }

            libraryManagerLogger.info("Package structure ready at: \(url.path)")

        } catch {
            libraryManagerLogger.error("Failed to create package structure: \(error.localizedDescription)")
        }
    }

    /// Initialize the backend database for a library
    func initializeBackendDatabase(for library: LibraryReference) async {
        do {
            // #4690: no health GET before this — readiness (health + auth) was
            // already proven by the connect path that got us here (markReady
            // does not flip until an authenticated /api/registry has 200'd),
            // so this was a second, redundant round trip per library.
            // Actually initialize: POST /api/library (idempotent) runs the
            // engine's first-open work — migrations, workflow seeding —
            // HERE, in a call named for it. Before this, the name was a lie
            // (health ping only) and init landed on the first data fetch,
            // whose deadline it blew: a fresh library recorded
            // deadlineExceeded and only opened on the second attempt
            // (2026-08-12). Failures fall through to loadLibraryData, whose
            // failure handling owns the retry.
            try await library.apiClient.initializeLibrary(path: library.url.path)
            libraryManagerLogger.info("Initialized backend database for: \(library.displayName)")
        } catch {
            libraryManagerLogger.error("Failed to initialize backend database: \(error.localizedDescription)")
        }
    }

    /// Load all data for a library (documents, searches, conversations).
    /// Workflows load when a pane that shows them appears; comparisons load here for the current project only (#5228).
    func loadLibraryData(for library: LibraryReference) async {
        libraryManagerLogger.info("⏱ loadLibraryData entry — library: \(library.displayName)")
        guard !Task.isCancelled else { return }
        await library.documentStore.loadCollections()
        let docCount = library.documentStore.collections.count
        LaunchProfile.milestone("library documents loaded", detail: "\(library.displayName): \(docCount)")
        libraryManagerLogger.info("⏱ loadLibraryData documents loaded (\(docCount) items)")

        guard !Task.isCancelled else { return }

        // #4690: these four loads are independent of each other (workflows,
        // conversations, comparisons, saved searches all read different
        // endpoints) — was four serial round trips per library, now overlapped
        // so the slowest one sets the cost instead of their sum. A cancelled
        // parent task still cancels these `async let` children (structured
        // concurrency), so the per-call cancellation guards above did not need
        // repeating here.
        // Each closure below is inferred `() async -> Void` because it awaits
        // internally — but calling an async closure is itself an async call
        // and needs its own `await` at the `()` invocation, same as calling
        // any other async function. `async let` gives the BINDING an implicit
        // child-task context; it does not exempt a nested call from that rule.
        //
        // `FeatureManager.shared.isVisible(...)` is read HERE, on the caller's
        // (Main) actor, once per gate — not inside the closures. Each closure
        // runs in its own async-let child task, so a read from in there would
        // be a cross-actor hop (implicitly async) instead of the plain
        // synchronous check it is; capturing the already-resolved Bool avoids
        // that hop entirely.
        let showChat = FeatureManager.shared.isVisible(.chat)
        // The sidebar's comparison rows (#4335) read this history, so the current project loads it at launch;
        // the other open projects load it when a comparison surface first appears (#5228).
        let showComparisons = FeatureManager.shared.isVisible(.modelComparison) && library.id == currentLibraryId
        let libraryName = library.displayName
        async let conversationsLoaded: Void = await {
            if showChat {
                try? await library.conversationService.loadConversations()
                libraryManagerLogger.info("⏱ loadLibraryData conversations loaded")
                LaunchProfile.milestone("library conversations loaded", detail: libraryName)
            }
        }()
        // The Models node's models (#5439): shown only when the engine has some.
        async let comparisonsLoaded: Void = await {
            if showComparisons {
                await library.modelComparisonStore.loadHistoryIfNeeded()
                LaunchProfile.milestone("library comparisons loaded", detail: libraryName)
            }
        }()
        async let trainedModelsLoaded: Void = await {
            await library.trainedModelsStore.loadModels()
            LaunchProfile.milestone("library trained models loaded", detail: libraryName)
        }()
        // The knowledge rows' counts (#5413): a row shows only when its count is above 0.
        async let knowledgeCountsLoaded: Void = await {
            await library.knowledgeRowCountsStore.load()
            LaunchProfile.milestone("library knowledge counts loaded", detail: libraryName)
        }()
        async let savedSearchesLoaded: Void = await {
            try? await library.savedSearchService.loadSavedSearches()
            LaunchProfile.milestone("library saved searches loaded", detail: libraryName)
        }()
        // The Trash row's icon shows whether this project's Trash is empty (#5243).
        async let trashLoaded: Void = await {
            await library.trashStore.load()
        }()
        _ = await (
            conversationsLoaded, comparisonsLoaded, savedSearchesLoaded, trainedModelsLoaded,
            knowledgeCountsLoaded, trashLoaded
        )
        libraryManagerLogger.info("⏱ loadLibraryData exit — library: \(library.displayName)")
    }
}

extension LibraryManager {
    /// Loads the current project's comparison history (#5228); a comparison surface calls it when it appears.
    func loadComparisonHistoryForCurrentLibrary() async {
        guard FeatureManager.shared.isVisible(.modelComparison),
              let library = openLibraries.first(where: { $0.id == currentLibraryId }) else { return }
        await library.modelComparisonStore.loadHistoryIfNeeded()
    }
}

extension LibraryManager.LibraryReference {
    /// Where this library dials now: its own paired Mac when pinned, else the app-wide engine host.
    var currentEndpoint: (URL, TransportMode) {
        pinnedToHost ? (host.url, .https) : (EngineConfig.host, EngineConfig.transportMode)
    }
}
