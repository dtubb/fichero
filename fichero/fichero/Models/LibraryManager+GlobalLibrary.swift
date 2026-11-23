import Foundation

extension LibraryManager {
    /// Load or create the Global library
    /// Global library is stored at ~/Library/Application Support/Fichero/global.fichero
    /// (the single canonical data dir, matching the engine's paths.server_state_dir;
    /// the legacy app.fichero.fichero/ location is migrated by the engine — #1526).
    func loadGlobalLibrary() {
        // Under XCUITest the harness redirects Application Support to a
        // disposable temp dir (#1230) so smoke tests never touch the real
        // global.fichero. Outside UI tests this is the standard location.
        let appSupport = uiTestSupportDirectory()
            ?? hostAccessibleApplicationSupportDirectory()
        let globalURL = appSupport
            .appendingPathComponent("Fichero")
            .appendingPathComponent("global.fichero")

        // Check if Global library already exists
        if openLibraries.contains(where: { $0.id == Self.globalLibraryId }) {
            libraryManagerLogger.info("Global library already loaded")
            return
        }

        // Package structure (mkdir + Info.plist) is created lazily in
        // loadLibraryDataIfNeeded once the backend is ready — NOT here. This runs
        // inside LibraryManager.shared's init during App construction, before the
        // first frame, and synchronous disk I/O on that path delays launch (#3974).

        // Load or create Global library document
        let document = FicheroDocument()

        // The always-there project's reference, with its fixed ID and its one name
        // Note: apiClient.currentLibraryPath is set in LibraryReference.init()
        let library = LibraryReference(
            url: globalURL,
            document: document,
            // No name in the UI (ruled 2026-10-10, `sidebar.top-section-is-the-always-there-project`).
            displayName: "",
            id: Self.globalLibraryId,
            startAccessing: false  // No security-scoped access needed for app support folder
        )

        // Always insert Global at the beginning
        openLibraries.insert(library, at: 0)

        libraryManagerLogger.info("Loaded Global library at: \(globalURL.path)")

        // #4511: a unit-test host must not require a live engine to exist.
        //
        // `LibraryManager.shared` is a singleton whose `init` always loads the
        // Global library, and this call is the head of the chain
        // scheduleLoadWhenBackendReady → loadLibraryDataIfNeeded →
        // loadLibraryData → DocumentStore.loadCollections →
        // DocumentService.getRoots → GET /api/documents/roots. So merely
        // TOUCHING the singleton dials the engine, from anywhere, including a
        // test over an enum table that never mentions a library.
        //
        // FicheroApp.init already carves XCTest out of installer + saved-library
        // restore, but that guard cannot cover this one: it does not live in the
        // App's init, it lives in a singleton that anything can touch first.
        //
        // Guarded HERE rather than at the top of this method on purpose. The
        // `LibraryReference` above is still built and still inserted into
        // `openLibraries`, so `globalLibrary` stays non-nil and a test that
        // needs a library object still gets one — only the network load is
        // skipped. Shipping behaviour is untouched: `isRunningXCTests()` is
        // false in a released app, so it still dials the engine at launch.
        if isRunningXCTests() {
            libraryManagerLogger.info("XCTest host — skipping Global library data load (#4511)")
            return
        }

        scheduleLoadWhenBackendReady(for: library)
    }

    func hostAccessibleApplicationSupportDirectory() -> URL {
        #if targetEnvironment(simulator) && !os(macOS)
        if EngineConfig.engineIsLocal {
            if let hostHome = ProcessInfo.processInfo.environment["SIMULATOR_HOST_HOME"],
               !hostHome.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                return URL(fileURLWithPath: hostHome)
                    .appendingPathComponent("Library/Application Support")
            }
        }
        #endif
        return FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first!
    }

    /// Get the Global library (always available)
    var globalLibrary: LibraryReference? {
        return openLibraries.first(where: { $0.id == Self.globalLibraryId })
    }

    /// The open library currently running a folder import, if any (#4203).
    ///
    /// Deliberately not "the selected library": the Activity window and the
    /// toolbar island are global, and an import running in a library the user
    /// has since navigated away from is exactly the one they need to see. One
    /// accessor so both surfaces resolve the same import.
    var importingLibrary: LibraryReference? {
        openLibraries.first { $0.importService.activeIngest != nil }
            // #4235: a task-less import is still an import. Staging the drop,
            // minting the folder grant and the create call all happen BEFORE
            // the engine has a task to report progress for, so keying only on
            // `activeIngest` left the island blank for that whole window — the
            // user drops a folder and the app looks like it did not notice.
            // `isImporting` is set at the top of the drop path, so it covers
            // exactly the gap `activeIngest` cannot.
            ?? openLibraries.first { $0.importService.isImporting }
    }
}
