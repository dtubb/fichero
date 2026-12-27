@testable import Fichero
import Foundation
import Testing

/// The launch path must reach the interface on its own — no modal, no decision,
/// no blocking prompt between the user double-clicking Fichero and the window.
///
/// A modal here is uniquely bad: `NSAlert.runModal()` runs a nested run loop on
/// the main thread during `FicheroApp.init()`, before the scene graph exists.
/// The move-to-Applications prompt did exactly that, and its dev-build guard
/// missed (it matched the literal "/Build/Products/" against a real path of
/// `build/xcode/Products/`), so it fired on developer builds and stalled the
/// launch on a dialog nobody wanted.
///
/// Source-level because the invariant is structural — it costs nothing and needs
/// no engine, unlike launching the real app to watch a dialog not appear.
struct LaunchPathNoModalTests {
    private static func appSource(_ relativePath: String) throws -> String {
        let url = try AppSource.root()
            .appendingPathComponent(relativePath)
        return try String(contentsOf: url, encoding: .utf8)
    }

    /// `runModal` is the load-bearing token: every blocking AppKit prompt goes
    /// through it. Modal-free legitimate uses (Sparkle, menu commands, save
    /// panels) live in their own files and are user-initiated — this pins only
    /// the launch path.
    @Test("the launch path presents no modal")
    func launchPathPresentsNoModal() throws {
        let source = try Self.appSource("FicheroApp.swift")
        #expect(!source.contains("runModal"), "a modal on the launch path blocks the app from opening")
    }

    /// The move-to-Applications flow is gone, not merely bypassed: a guard that
    /// returns false on today's paths would break again the moment the build
    /// directory moves.
    @Test("no move-to-Applications flow on the launch path")
    func noMoveToApplicationsFlow() throws {
        let source = try Self.appSource("FicheroApp.swift")
        #expect(!source.contains("AppInstaller"))
        #expect(!source.contains("promptToMoveToApplications"))
    }

    /// The other half of "it launches": having removed the blocker, the launch
    /// path must still reach the engine spawn — now owned by the app-scoped
    /// EngineLifecycleController (#3945), not FicheroApp/a window.
    @Test("launch proceeds to the engine spawn")
    func launchProceedsToEngineSpawn() throws {
        let source = try Self.appSource("Services/EngineLifecycleController.swift")
        #expect(source.contains("try await backendService.start()"))
    }

    /// A modal is not the only way to hold the window hostage: a full-window
    /// "Connecting to backend…" spinner (or a "Backend Not Running" error
    /// screen) does the same thing for as long as the health probe takes, and
    /// it is worse because it looks like the app. Engine state belongs in
    /// toolbar chrome; content mounts on the first frame regardless (#4036).
    @Test("no full-window backend gate holds the content off screen")
    func noFullWindowBackendGate() throws {
        let source = try Self.appSource("Views/Shell/ContentView/ContentView.swift")
        #expect(!source.contains("Backend Not Running"))
        #expect(!source.contains("Connecting to backend"))
        #expect(
            !source.contains("if appState.isCheckingBackend {"),
            "a checking-backend branch here gates the whole window on the probe"
        )
    }

    /// Auth is chrome, never a wall (#4359): the main content mounts
    /// unconditionally and sign-in — when a resolved gate genuinely requires
    /// it — is presented as a sheet gated on BOTH the backend having answered
    /// AND the session phase having resolved (`requiresAuthUI` excludes
    /// `.checking`, so an undetermined or failed probe presents nothing —
    /// loopback bootstrap, always the owner, never sees sign-in, #3941).
    @Test("auth presents as chrome, gated on a resolved session phase")
    func authGateWaitsForBackend() throws {
        // The sheet's binding lives in the Layout extension, split out of ContentView's body to hold the type-body limit.
        let source = try Self.appSource("Views/Shell/ContentView/ContentView.swift")
            + Self.appSource("Views/Shell/ContentView/Layout/ContentView+WorkflowDecisions.swift")
        #expect(source.contains("appState.isBackendRunning"))
        #expect(source.contains("requiresAuthUI"))
        #expect(
            !source.contains("AuthGateView"),
            "the full-window login takeover was deleted in #4359 and must not come back"
        )
    }

    /// Restoring saved libraries is local work (UserDefaults paths + security
    /// scope), so it runs BEFORE the scene graph builds — the first frame then
    /// mounts the real library shell instead of `noLibraryView` (#4036). Data
    /// loading still defers; see `restoreSavedLibraries`.
    @Test("saved libraries materialize before the scene graph builds")
    func savedLibrariesMaterializeEarly() throws {
        let source = try Self.appSource("FicheroApp.swift")
        #expect(source.contains("LibraryManager.shared.restoreSavedLibrariesAtLaunch()"))
    }
}
