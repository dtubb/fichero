#if canImport(AppKit)
import AppKit
#endif
import Observation
import OSLog
import SwiftUI

/// Manages folder access permissions using security-scoped bookmarks
///
/// This class handles macOS security-scoped bookmarks to persist folder access permissions
/// across app launches. Required for accessing files outside the app's sandbox.

extension Notification.Name {
    /// Posted whenever the live engine ACCEPTS a security-scoped grant — the
    /// signal that "terminal" 403 stream denials are no longer terminal
    /// (2026-08-08: streams gave up during launch, before auth; the
    /// post-ready sweep then granted access and nothing told them).
    static let ficheroEngineAccessChanged = Notification.Name("ficheroEngineAccessChanged")
}

#if os(macOS)

@MainActor
@Observable
class FolderAccessManager {
    static let shared = FolderAccessManager()

    private let logger = Logger(subsystem: "app.fichero.fichero", category: "FolderAccess")
    private let bookmarksKey = "FolderAccessBookmarks"
    private(set) var accessedFolders: [URL] = []
    /// `accessedFolders` with symlinks resolved once, when each enters the list, so `hasAccess` resolves only its target.
    @ObservationIgnored private var grantRoots: [String] = []

    /// Route to the RUNNING engine for handing over a freshly-minted bookmark (#3773).
    ///
    /// Injected by LibraryManager when it builds the API client — this manager is a
    /// singleton created long before any client exists, so it cannot construct one.
    /// nil until then, and permanently nil in the DMG build, which needs no handoff.
    @ObservationIgnored var engineAccessService: (any EngineAccessGranting)?

    /// The engine's refusal to open a folder we handed it, or nil when all is well.
    /// Observed, so the UI can say the folder is unreadable at the moment we learn it,
    /// instead of letting it resurface later as an inscrutable DuckDB permission error.
    private(set) var engineAccessFailure: String?

    private init() {
        restoreBookmarks()
    }

    /// Check if we have access to a file path (is it under an accessed folder?)
    func hasAccess(to path: String) -> Bool {
        let url = URL(fileURLWithPath: path)

        // Check if directly readable
        if FileManager.default.isReadableFile(atPath: path) {
            return true
        }

        // Check if under an accessed folder
        return Self.coveringGrant(for: url.path, in: grantRoots) != nil
    }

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
        URL(fileURLWithPath: path).resolvingSymlinksInPath().standardizedFileURL.path
    }

    /// Source roots already asked about this run — one panel per folder, never
    /// a storm: a 471-page folder whose display images all 404 must produce
    /// ONE ask, not 471 (user, 2026-08-21: "can't we ask for folder access
    /// directly if it's needed?").
    @ObservationIgnored private var promptedSourceRoots: Set<String> = []

    /// Ask for access to a failed source file's folder, at most once per
    /// folder per run. No-op when the path is already covered — the failure
    /// then isn't a grant problem (moved file, dataless Box placeholder) and
    /// a panel would be noise. `completion(true)` only on a fresh grant.
    func promptOnceForSource(path: String, completion: @escaping (Bool) -> Void) {
        promptForSource(path: path, force: false, completion: completion)
    }

    /// `force` = an EXPLICIT user action (the banner's Retry — Daniel,
    /// 2026-08-27: "if you need me to grant access to a folder, you have to
    /// select it; when I click retry, it should show me that"). The
    /// once-per-folder guard exists to stop prompt STORMS from background
    /// loads; a deliberate click is exempt. Existing access still short-
    /// circuits — force never re-asks for a folder that already works.
    func promptForSource(path: String, force: Bool, completion: @escaping (Bool) -> Void) {
        let root = URL(fileURLWithPath: path).deletingLastPathComponent().path
        guard !hasAccess(to: path) else {
            completion(false)
            return
        }
        guard force || !promptedSourceRoots.contains(root) else {
            completion(false)
            return
        }
        promptedSourceRoots.insert(root)
        requestFolderAccess(
            request: LibraryAccessGrant.Request(sourceFolder: URL(fileURLWithPath: root)), completion: completion
        )
    }

    /// After a LINK-mode import: make sure access to the source folder will
    /// survive relaunch. A drag gives this session implicit read scope and a
    /// live engine grant, but if no PERSISTENT bookmark could be minted (a
    /// dropped URL isn't security-scoped, so `.withSecurityScope` minting
    /// throws), that access dies with the session — Marshall v2's originals
    /// all 404ed on the next launch exactly this way. So ask NOW, while the
    /// user still remembers dropping the folder (user, 2026-08-21: "we need
    /// it to work if you drag and drop or add things").
    func ensurePersistedGrant(for url: URL) {
        guard !isTransientPath(url) else { return }
        let covered = Self.coveringGrant(for: url.path, in: grantRoots) != nil
        guard !covered, !promptedSourceRoots.contains(url.path) else { return }
        promptedSourceRoots.insert(url.path)
        requestFolderAccess(request: LibraryAccessGrant.Request(sourceFolder: url)) { granted in
            self.logger.info(
                "Persist-grant prompt for imported folder \(url.path): \(granted ? "granted" : "declined")"
            )
        }
    }

    /// Request access to a folder (shows NSOpenPanel)
    func requestFolderAccess(suggestedPath: String? = nil, completion: @escaping (Bool) -> Void) {
        requestFolderAccess(
            request: suggestedPath.map { LibraryAccessGrant.Request(libraryURL: URL(fileURLWithPath: $0)) }
                ?? LibraryAccessGrant.Request(libraryURL: FileManager.default.homeDirectoryForCurrentUser),
            completion: completion
        )
    }

    /// The panel for one named request.
    func requestFolderAccess(request: LibraryAccessGrant.Request, completion: @escaping (Bool) -> Void) {
        Task { @MainActor in
            // The ONE access panel (`chooseForAccess`), shared with Grant Access… (#5198).
            guard let chosen = await self.chooseForAccess(request) else {
                completion(false)
                return
            }
            self.saveBookmark(for: chosen)
            completion(true)
        }
    }

    /// The access panel: opened AT the library (its folder shown, the library selected), letting the
    /// person choose the library package itself or a folder holding it. Nil when cancelled.
    @MainActor
    func chooseForAccess(_ request: LibraryAccessGrant.Request) async -> URL? {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true  // a .fichero package is a file to the panel
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = false
        panel.directoryURL = request.directoryURL
        panel.message = request.message
        panel.prompt = request.prompt
        return await withCheckedContinuation { continuation in
            panel.begin { response in
                continuation.resume(returning: response == .OK ? panel.url : nil)
            }
        }
    }

    /// The Mac's own open panel for adding material (Set Up's Add Files or Folders…): files and folders, several at
    /// once, answered in place with the app's access to what was chosen. Empty when cancelled. Set Up's importer
    /// inside its sheet did not hand back what was chosen (2026-10-11); the panel lives here, the app's one AppKit
    /// bridge for choosing files.
    @MainActor
    func chooseMaterial() -> [URL] {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = true
        panel.prompt = "Add"
        return panel.runModal() == .OK ? panel.urls : []
    }

    /// The security-scoped bookmarks the SANDBOXED ENGINE needs, as
    /// `{"<path>": "<base64 bookmark>"}` JSON (#3747), or nil if it needs none.
    ///
    /// The engine cannot mint these itself: only the app holds the Powerbox grant
    /// the user created by picking the folder, and that grant is DYNAMIC, so it is
    /// not inherited by a child process. The app hands them over at spawn and the
    /// engine resolves them (`fichero/security_scoped_access.py`) before DuckDB
    /// opens anything.
    ///
    /// Sent only when THIS PROCESS IS SANDBOXED. An unsandboxed engine opens the
    /// library directly; handing it bookmarks would have it resolve them, be
    /// refused by `startAccessingSecurityScopedResource()`, and log a DENIED
    /// error per library per launch. So the gate stays; only the question changed.
    ///
    /// It asked the MAS build flag, on the premise that App Store was the
    /// only sandboxed channel. That died when Dev builds became sandboxed
    /// (2026-07-29): the guard answered "not sandboxed" for a sandboxed Dev
    /// engine, no bookmark reached it, `_granted_roots()` stayed empty — and
    /// since the engine's `Path.home()` is the container, every other allowed
    /// root pointed into the container too. No library outside the container
    /// could be served, which is what "creating a library doesn't work" was
    /// (2026-08-04). Asked at RUNTIME now, so it cannot go stale again.
    func engineBookmarkPayload() -> String? {
        let all = UserDefaults.standard.dictionary(forKey: bookmarksKey) as? [String: Data] ?? [:]
        // Only the grants a library needs, the rule the post-ready sweep uses (#5251, #5228): the engine
        // resolves every bookmark it is handed before it imports anything (0.33 s measured), and a
        // folder once dropped for import is granted again by the drop itself (#5219).
        let libraryPaths = LibraryManager.shared.openLibraries.map(\.url.path) + LibraryManager.shared.getSavedLibraryPaths()
        let stored = all.filter { Self.grantCoversALibrary($0.key, libraryPaths: libraryPaths) }
        return Self.engineBookmarkPayload(
            stored: stored, isSandboxed: SandboxEnvironment.isSandboxed
        )
    }

    /// Channel gate + encoding, pure. The bookmarks belong to the sandbox; a
    /// channel that has no sandbox must not be handed them (the DMG engine
    /// would try to resolve, be refused, and log DENIED per library on every
    /// launch). Pure because the old test observed the gate through the TEST
    /// HOST's own sandbox state — true when the suite was written (Dev Local
    /// unsandboxed), silently inverted on 2026-07-29 when Dev Local gained
    /// the sandbox. A gate that can only be observed in one channel per build
    /// is a gate nothing can pin; this form pins both directions.
    static func engineBookmarkPayload(
        stored: [String: Data], isSandboxed: Bool
    ) -> String? {
        guard isSandboxed else { return nil }
        return bookmarkPayload(from: stored)
    }

    /// Pure JSON encoding of the payload — separated from UserDefaults so the wire
    /// format the engine parses can be unit-tested without a sandbox or a real grant.
    /// Must stay in step with `parse_bookmarks()` in `fichero/security_scoped_access.py`.
    static func bookmarkPayload(from stored: [String: Data]) -> String? {
        guard !stored.isEmpty else { return nil }
        let encoded = stored.mapValues { $0.base64EncodedString() }
        guard let data = try? JSONSerialization.data(withJSONObject: encoded) else { return nil }
        return String(data: data, encoding: .utf8)
    }

    /// Mint a security-scoped bookmark for `url` and, unless it's a transient
    /// path, persist it to UserDefaults + register it in `accessedFolders`.
    /// Always returns the bookmark data (when minting succeeds) so the caller
    /// can hand it to the RUNNING engine — transient folders the app created
    /// via `loadFileRepresentation` (`/fichero-drop-UUID`, `/var/folders/…`)
    /// still need the engine to read them for the ONE ingest in flight, so we
    /// mint + grant even for transient paths and only skip PERSISTING them
    /// (a stored bookmark for a path that's deleted after ingest would fail to
    /// resolve on next launch and spam the log, #4068). Minting a
    /// `.withSecurityScope` bookmark for a non-security-scoped path throws and
    /// is caught → nil → no grant, which is the correct fallback for paths the
    /// engine can already reach (same-sandbox temp it inherits from the app).
    private func mintBookmark(for url: URL) -> Data? {
        try? mintBookmarkOrThrow(for: url)
    }

    /// `mintBookmark` with the refusal kept: a sandboxed Mac refuses a scoped bookmark for a folder whose
    /// scope was not started or was granted read-only, and the person is told which folder and why (#7076).
    private func mintBookmarkOrThrow(for url: URL) throws -> Data {
        let transient = isTransientPath(url)
        do {
            // Start accessing to create bookmark
            let started = url.startAccessingSecurityScopedResource()
            if !started {
                logger.warning("No security scope to start for \(url.path, privacy: .public); minting anyway")
            }

            let bookmarkData = try url.bookmarkData(
                options: .withSecurityScope,
                includingResourceValuesForKeys: nil,
                relativeTo: nil
            )

            if transient {
                logger.debug("Minted transient bookmark (not persisted) for live engine grant: \(url.path)")
            } else {
                // Save to UserDefaults
                var bookmarks = UserDefaults.standard.dictionary(forKey: bookmarksKey) as? [String: Data] ?? [:]
                bookmarks[url.path] = bookmarkData
                UserDefaults.standard.set(bookmarks, forKey: bookmarksKey)

                // Add to accessed folders
                if !accessedFolders.contains(url) {
                    accessedFolders.append(url)
                    grantRoots.append(Self.resolvedPath(url.path))
                }
                logger.info("Saved bookmark for: \(url.path)")
            }
            // Don't stop accessing - we need it throughout the app session
            return bookmarkData
        } catch {
            let detail = (error as NSError)
            logger.error("""
                Failed to mint bookmark for \(url.path, privacy: .public): \(error.localizedDescription, privacy: .public) \
                (\(detail.domain, privacy: .public) \(detail.code))
                """)
            throw error
        }
    }

    /// Transient paths are short-lived temp dirs created by the drag-drop
    /// `loadFileRepresentation` path (`/fichero-drop-UUID`) or the system temp
    /// containers (`/var/folders/`, `/tmp/`). They must NOT be persisted as
    /// bookmarks (deleted after ingest → stale on next launch) but CAN be
    /// granted to the live engine for the one ingest in flight (#4068).
    private func isTransientPath(_ url: URL) -> Bool {
        url.path.contains("/fichero-drop-")
            || url.path.hasPrefix("/var/folders/")
            || url.path.hasPrefix("/tmp/")
            // The app container's OWN tmp (…/Data/tmp/…): unit-test libraries
            // live there, and in the test host `.standard` IS the app's
            // defaults domain — Daniel's 2026-08-14 launch log carried four
            // dead "tmp/FicheroTests/…" bookmarks that failed to restore on
            // every real launch.
            || url.path.hasPrefix(FileManager.default.temporaryDirectory.path)
            || isRunningXCTests()
    }

    /// Save a security-scoped bookmark, handing it to the RUNNING engine
    /// fire-and-forget (#3773). Fine for callers that don't immediately read the
    /// folder through the engine (the open panel, restore-refresh). Storing it is
    /// not enough on its own: the spawn-time payload is an environment variable,
    /// and an environment cannot change after the process starts — so a library
    /// picked now would be invisible to the live engine until the app relaunched.
    ///
    /// Callers that DO read the path through the engine right after (folder import,
    /// opening a package) must use `saveBookmarkIfDirectory`, which AWAITS the grant.
    func saveBookmark(for url: URL) {
        guard let bookmarkData = mintBookmark(for: url) else { return }
        handOffToEngine(path: url.path, bookmark: bookmarkData)
    }

    /// Hand a freshly-minted bookmark to the live engine, fire-and-forget. App
    /// Store build only. See `grantEngineAccess` for the ORDERED variant a caller
    /// can await before it reads the folder through the engine (#3773).
    ///
    /// Sound for sync callers because the grant is IDEMPOTENT on the engine and
    /// re-sent at every spawn via the env var, so the worst case is ordering: the
    /// open fails with a permission error the app surfaces, and the retry succeeds.
    private func handOffToEngine(path: String, bookmark: Data) {
        // Runtime sandbox check, never the MAS build flag — that flag
        // was a proxy for "are we sandboxed" from when MAS was the only
        // sandboxed channel. That premise died on 2026-07-29 (every config is
        // sandboxed now); `engineBookmarkPayload` was fixed then and these two
        // methods were missed, so the runtime handoff compiled to a NO-OP in
        // every non-MAS build: zero POSTs to /api/sandbox/security-scoped-access
        // ever, every library picked after engine start unreachable, and
        // folder-drop imports 403ing (found live, 2026-08-08). Same rationale
        // as SandboxEnvironment.swift's own doc comment.
        // Sent sandboxed or not (#5219): the engine's allowed roots are a POLICY it applies either way.
        Task { @MainActor in
            // Fire-and-forget: this caller does not immediately read the path, so a
            // denial is swallowed here — it is still surfaced via engineAccessFailure
            // (set before the throw) and re-sent at the next spawn.
            try? await grantEngineAccess(path: path, bookmark: bookmark)
        }
    }

    /// Await the engine's grant for a freshly-minted bookmark (#3773). The ordered
    /// counterpart to `handOffToEngine`: a caller about to open/ingest the path
    /// through the engine awaits this so the grant is in place BEFORE the engine
    /// reads it — otherwise the read races the grant and the library stays
    /// unreadable until the app relaunches.
    ///
    /// THROWS when a live engine grant is denied, so the caller stops rather than
    /// reading a folder the engine can't open. Returns normally (no throw) for the
    /// two legitimate no-grant-needed cases: before the engine client exists (the
    /// spawn-time env var covers anything minted that early) and on the
    /// non-App-Store build (no sandbox — nothing to grant).
    private func grantEngineAccess(path: String, bookmark: Data) async throws {
        // Sent sandboxed OR NOT (#5219, Daniel's Finder drop from ~/Fichero Test Corpus): the engine
        // refuses a path outside its allowed roots as a POLICY, whatever the sandbox, and a grant is
        // what adds a root. The old "an unsandboxed app has nothing to grant" meant Dev Local never
        // sent one, and every drop outside the static roots was a bare 403.
        guard let service = engineAccessService else {
            logger.debug("No engine access service yet; \(path) will be granted at next spawn")
            return
        }
        do {
            try await service.grantAccess(toPath: path, bookmark: bookmark)
            engineAccessFailure = nil
            // Revive any stream that hit a "terminal" 403 before this grant
            // existed — the authorization answer just changed.
            NotificationCenter.default.post(name: .ficheroEngineAccessChanged, object: nil)
        } catch {
            // Unsandboxed, a refused grant is not the end: the path may sit under a static root, and the
            // engine's own answer to the read (a worded 403) is the one to show.
            guard SandboxEnvironment.isSandboxed else {
                logger.warning("Engine did not take the grant for \(path): \(error.localizedDescription)")
                return
            }
            // Loud AND fatal to the caller's engine work: the engine cannot read
            // this folder, so ingesting/opening it would fail later with an
            // inscrutable DuckDB permission error. Surface it and stop the read.
            logger.error("Engine refused folder access for \(path, privacy: .public): \(error.localizedDescription, privacy: .public)")
            engineAccessFailure = error.localizedDescription
            throw error
        }
    }

    /// Persist access for a directory (a picked folder, or a `.fichero` package)
    /// and AWAIT the engine grant before returning, so a caller about to read that
    /// path through the engine can't race the grant (#3773). Captures permission
    /// at add-time so later reads do not re-prompt.
    ///
    /// THROWS if a live engine grant is denied — the caller must not proceed to
    /// read a path the engine can't open. A mint the sandbox refuses is logged and the caller carries on (library
    /// open, import, Add Folder: #7101), except for the folder picked in Locate Originals, which stops with the
    /// reason (#7076).
    func saveBookmarkIfDirectory(_ url: URL, pickedInLocateOriginals: Bool = false) async throws {
        try await saveBookmarkIfDirectory(
            url,
            refusedMintThrows: Self.refusedMintThrows(
                sandboxed: SandboxEnvironment.isSandboxed, transient: isTransientPath(url),
                pickedInLocateOriginals: pickedInLocateOriginals
            ),
            mint: mintBookmarkOrThrow(for:)
        )
    }

    /// Whether a refused bookmark mint stops the caller: only Locate Originals' picked folder, on a sandboxed Mac.
    nonisolated static func refusedMintThrows(sandboxed: Bool, transient: Bool, pickedInLocateOriginals: Bool) -> Bool {
        sandboxed && !transient && pickedInLocateOriginals
    }

    /// The grant with its mint handed in, so a test refuses the mint.
    func saveBookmarkIfDirectory(_ url: URL, refusedMintThrows: Bool, mint: (URL) throws -> Data) async throws {
        var isDirectory: ObjCBool = false
        let exists = FileManager.default.fileExists(atPath: url.path, isDirectory: &isDirectory)
        guard exists, isDirectory.boolValue else {
            return
        }
        // Hold the panel URL's access open for the whole grant (#7076) and balance it, so the engine's
        // grant request never runs after the access ended. `mintBookmark` keeps its own start for the session.
        let didStart = url.startAccessingSecurityScopedResource()
        defer { if didStart { url.stopAccessingSecurityScopedResource() } }
        // Mint + grant even for transient paths (live grant only, no persist)
        // so the engine can read a `fichero-drop-UUID` folder for the one ingest
        // in flight (#4068). Returns nil when minting isn't possible — the
        // engine either inherits same-sandbox access or the grant is a no-op.
        let bookmarkData: Data
        do {
            bookmarkData = try mint(url)
        } catch {
            // LOUD, not silent (2026-08-26: 92 link-imports 403'd and a
            // folder-of-folders was refused with "outside every allowed
            // root" — a mint that quietly no-ops leaves the engine blind and
            // the user with an unexplained 403).
            logger.error("""
                Could not mint a security-scoped bookmark for \(url.path, privacy: .public): \
                \(error.localizedDescription, privacy: .public)
                """)
            if refusedMintThrows { throw error }
            return
        }
        try await grantEngineAccess(path: url.path, bookmark: bookmarkData)
    }

    /// Re-send EVERY persisted bookmark to the live engine.
    ///
    /// Why (Daniel's launch log, 2026-08-08): eleven grants fired DURING
    /// launch — bookmark restore/refresh runs long before the engine is
    /// authenticated — and the engine refused each one (403). Nothing ever
    /// re-sent them, so every library outside the container stayed
    /// unreachable for the whole session even though the app held valid,
    /// freshly-minted bookmarks. The lifecycle controller calls this once at
    /// first-authenticated-ready; the grant route is idempotent, so
    /// re-sending already-held paths costs nothing.
    func resendAllGrantsToEngine() async {
        let all = UserDefaults.standard.dictionary(forKey: bookmarksKey) as? [String: Data] ?? [:]
        // Only the grants a library being opened needs (#5251, #5228): every bookmark ever stored was
        // sent, one request at a time before any library loaded -- folders from long-closed libraries,
        // and the installed app's too (Dev Local shares its defaults). A folder dropped for import
        // later is granted again by the drop itself (#5219).
        let libraryPaths = LibraryManager.shared.openLibraries.map(\.url.path) + LibraryManager.shared.getSavedLibraryPaths()
        let stored = all.filter { Self.grantCoversALibrary($0.key, libraryPaths: libraryPaths) }
        guard !stored.isEmpty else {
            LibraryManager.shared.grantSweepDidComplete()
            return
        }
        // All at once, not one after another (#5228): each grant is one independent engine call, and
        // the whole sweep stands between "engine ready" and the first library load (0.43 s measured).
        let grants = stored.map { path, bookmark in
            Task { () -> Bool in
                do {
                    try await grantEngineAccess(path: path, bookmark: bookmark)
                    return true
                } catch {
                    // grantEngineAccess already logged the refusal and surfaced
                    // engineAccessFailure; the sweep reports the tally below.
                    return false
                }
            }
        }
        var granted = 0
        for grant in grants where await grant.value { granted += 1 }
        logger.info(
            "Post-ready grant sweep: \(granted) of \(stored.count) bookmark(s) granted to the live engine"
        )
        // Unstick libraries gated on a grant that FAILED before auth
        // (2026-08-21 relaunch log): the open-time grant 401s against the
        // not-yet-authenticated engine, `grantThenEngineWork` throws before
        // its engineWork leg, and `libraryIdsAwaitingGrant` never clears —
        // every later load trigger then defers forever and the library needs
        // a manual close/reopen. This sweep IS the grant landing, so it
        // clears the gate and reschedules the deferred loads.
        LibraryManager.shared.grantSweepDidComplete()
    }

    /// A stored grant is re-sent when it IS a library being opened or holds one (#5251).
    nonisolated static func grantCoversALibrary(_ grant: String, libraryPaths: [String]) -> Bool {
        let root = grant.hasSuffix("/") ? grant : grant + "/"
        return libraryPaths.contains { $0 == grant || $0.hasPrefix(root) }
    }
}

// MARK: - Restoring and clearing bookmarks

@MainActor extension FolderAccessManager {
    /// Restore bookmarks on app launch
    private func restoreBookmarks() {
        guard let stored = UserDefaults.standard.dictionary(forKey: bookmarksKey) as? [String: Data] else {
            return
        }
        // Transient paths that slipped in from prior versions are pruned.
        let kept = stored.filter { path, _ in
            let transient = path.contains("/fichero-drop-") || path.hasPrefix("/var/folders/")
                || path.hasPrefix("/tmp/") || path.hasPrefix(FileManager.default.temporaryDirectory.path)
            if transient { logger.debug("Removing stale transient bookmark: \(path)") }
            return !transient
        }
        let result = Self.restoredBookmarks(
            kept,
            resolve: { data in
                var isStale = false
                let url = try URL(
                    resolvingBookmarkData: data, options: .withSecurityScope, relativeTo: nil,
                    bookmarkDataIsStale: &isStale
                )
                // The access stays open for the session.
                let didStart = url.startAccessingSecurityScopedResource()
                return (url, isStale, didStart)
            },
            refresh: { url in
                try url.bookmarkData(options: .withSecurityScope, includingResourceValuesForKeys: nil, relativeTo: nil)
            }
        )
        accessedFolders.append(contentsOf: result.folders)
        grantRoots.append(contentsOf: result.folders.map { Self.resolvedPath($0.path) })
        if result.bookmarks != stored {
            UserDefaults.standard.set(result.bookmarks, forKey: bookmarksKey)
        }
        for url in result.folders { logger.info("Restored access to: \(url.path)") }
        for note in result.dropped { logger.error("Bookmark not restored, \(note, privacy: .public)") }
    }

    /// What `restoredBookmarks` decided: the stored set, the folders now accessible, and a note per problem.
    struct RestoredBookmarks {
        var bookmarks: [String: Data]
        var folders: [URL]
        var dropped: [String]
    }

    /// Resolve every stored bookmark, minting a stale one again from where it now resolves (a new build's
    /// signature makes the old bookmark stale, #7116) and keeping the result in the stored set. A bookmark that
    /// will not resolve or resolves into the Trash is dropped and named in `dropped`; one that will not refresh
    /// keeps its stored entry and is named in `dropped` too. Nothing here prompts.
    nonisolated static func restoredBookmarks(
        _ stored: [String: Data],
        resolve: (Data) throws -> (url: URL, isStale: Bool, didStart: Bool),
        refresh: (URL) throws -> Data
    ) -> RestoredBookmarks {
        var bookmarks: [String: Data] = [:]
        var folders: [URL] = []
        var dropped: [String] = []
        for (path, data) in stored {
            let url: URL
            let isStale: Bool
            let didStart: Bool
            do {
                (url, isStale, didStart) = try resolve(data)
            } catch {
                dropped.append("\(path): does not resolve (\(error.localizedDescription))")
                continue
            }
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
                dropped.append("\(path): resolved into the Trash (\(url.path))")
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
        return RestoredBookmarks(bookmarks: bookmarks, folders: folders, dropped: dropped)
    }

    /// Clear all bookmarks
    func clearAllAccess() {
        // Stop accessing all folders
        for url in accessedFolders {
            url.stopAccessingSecurityScopedResource()
        }
        accessedFolders.removeAll()
        grantRoots.removeAll()
        UserDefaults.standard.removeObject(forKey: bookmarksKey)
    }
}

#else

// iOS stub: folder bookmarks are not used the same way in the app sandbox;
// call sites still compile and any access check falls back to readability.
@MainActor
@Observable
class FolderAccessManager {
    static let shared = FolderAccessManager()

    private let logger = Logger(subsystem: "app.fichero.fichero", category: "FolderAccess")
    private let bookmarksKey = "FolderAccessBookmarks"
    private(set) var accessedFolders: [URL] = []

    private init() {}

    func hasAccess(to path: String) -> Bool {
        FileManager.default.isReadableFile(atPath: path)
    }

    func requestFolderAccess(suggestedPath: String? = nil, completion: @escaping (Bool) -> Void) {
        // iOS: no folder picker fallback; caller should use document picker.
        logger.info("requestFolderAccess is a no-op on iOS")
        completion(false)
    }

    func saveBookmark(for url: URL) {
        logger.debug("Bookmark persistence is macOS-only; ignoring on iOS for: \(url.path)")
    }

    func saveBookmarkIfDirectory(_ url: URL, pickedInLocateOriginals: Bool = false) async throws {
        // iOS: importing through document picker already grants access.
    }

    func grantAccessForImport(_ url: URL) async throws {
        // iOS: importing through document picker already grants access.
    }

    func clearAllAccess() {
        accessedFolders.removeAll()
        UserDefaults.standard.removeObject(forKey: bookmarksKey)
    }
}

#endif

#if os(macOS)
extension FolderAccessManager {
    /// Grant the engine access to ANY user-provided import URL — file or
    /// directory (2026-08-27, the import-403 class). `saveBookmarkIfDirectory`
    /// deliberately skips files, which was right for library packages and
    /// wrong for LINK imports: the engine reads each linked FILE server-side,
    /// so a file outside the static allowed roots 403'd with no grant ever
    /// attempted. Directories keep the existing path; files mint + grant
    /// their own URL (the engine treats a granted file path as its own root).
    func grantAccessForImport(_ url: URL) async throws {
        var isDirectory: ObjCBool = false
        let exists = FileManager.default.fileExists(atPath: url.path, isDirectory: &isDirectory)
        guard exists else { return }
        if isDirectory.boolValue {
            try await saveBookmarkIfDirectory(url)
            return
        }
        guard let bookmarkData = mintBookmark(for: url) else {
            logger.error("""
                Could not mint a security-scoped bookmark for file \(url.path) \
                — a link import of it will 403 unless it falls under a static \
                allowed root
                """)
            return
        }
        try await grantEngineAccess(path: url.path, bookmark: bookmarkData)
    }
}
#endif

// The grant-before-engine-read ordering seam (#3773), shared across platforms.
extension FolderAccessManager {
    /// Sequence the sandbox grant before engine work that reads the granted path.
    /// Both after-start attach paths — folder import and opening a package — route
    /// through here so the grant runs to completion FIRST; if the engine read
    /// raced ahead, a library added after the engine started would be unreadable
    /// until the app relaunched.
    ///
    /// A DENIED grant throws BEFORE `engineWork` runs, so the engine is never asked
    /// to read a path it can't open (the error propagates to the caller). One
    /// awaited seam so the ordering is unit-testable without a live sandbox
    /// (the runtime sandbox guard answers false in the unsandboxed test
    /// target, so the real grant is a no-op there — this pins the contract
    /// both paths rely on).
    @MainActor
    static func grantThenEngineWork<T>(
        grant: () async throws -> Void,
        engineWork: () async throws -> T
    ) async rethrows -> T {
        try await grant()
        return try await engineWork()
    }
}

/// What the folder grants are handed to: the running engine (`SandboxAccessService`), or a test's recorder.
@MainActor
protocol EngineAccessGranting: AnyObject {
    func grantAccess(toPath path: String, bookmark: Data) async throws
}

extension SandboxAccessService: EngineAccessGranting {}
