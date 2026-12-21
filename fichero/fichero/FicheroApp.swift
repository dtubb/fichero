// The macOS app entry declares every top-level Scene (main window, duplicate
// window, five detail scenes, activity monitor, settings) plus the full command
// menu in one `body`, so it runs past the generic length heuristics. Splitting
// the Scene graph across files buys nothing but indirection. (#2381 added the
// Option-launch remote-chooser wiring.)
// swiftlint:disable file_length
#if canImport(AppKit)
import AppKit
import FicheroAPIClient
import OSLog
import SwiftUI

// MARK: - App Delegate

/// Custom AppDelegate — the APP-scoped owner of the engine lifecycle (#3945).
/// The engine is started here in `applicationWillFinishLaunching` and stopped in
/// `applicationWillTerminate`, NOT from a window's `.task`. Opening or closing a
/// window is not an engine event; windows read the controller off the delegate
/// and observe its `EngineSession` phase, they never trigger it.
@MainActor
final class FicheroAppDelegate: NSObject, NSApplicationDelegate, ObservableObject {
    private let logger = Logger(subsystem: "app.fichero.fichero", category: "FicheroAppDelegate")

    /// The single app-scoped engine lifecycle controller (#3945). Owns the
    /// spawn/watch/stop (`EmbeddedBackendService`) and the connect/probe/heartbeat
    /// (`AppState`) halves; `EngineSession` inside it is the sole phase writer.
    let controller = EngineLifecycleController()

    /// The engine connection starts HERE, before any window is built (#5228): the dial, the
    /// readiness probe and the library opens then run while the window lays out, rather than
    /// queueing behind it. From `applicationDidFinishLaunching` it began only after the first
    /// frame, ~1 s later again before `connect()` got the main actor.
    func applicationWillFinishLaunching(_ notification: Notification) {
        // The unit-test host must never start a real engine (#3902).
        guard !isRunningXCTests() else { return }
        // Neither may the Xcode Previews host (2026-08-08): it launches the
        // REAL app to render one view, and an engine spawned here fought the
        // live ⌘R instance over the container socket while blowing the
        // preview's 30s launch window — previews render pure SwiftUI against
        // fixtures and need no engine. `FicheroApp.init` already skips its
        // side effects for previews; this is the delegate half of that guard.
        guard ProcessInfo.processInfo.environment["XCODE_RUNNING_FOR_PREVIEWS"] != "1" else { return }
        // Shift held at launch: start with nothing open (2026-10-09, #5628). Before the engine
        // starts and before any window or saved project is restored.
        if StartFresh.askIfShiftHeld() {
            logger.notice("Starting fresh: no projects reopened, window layout forgotten")
            StartFresh.reset()
        }
        logger.info("App will finish launching — starting engine app-scoped (#3945, #5228)")
        // Self-measured main-thread stalls (#4550): FICHERO_STALL_LOG=1 in the
        // scheme makes every ordinary ⌘R a ratchet-grade perf session — no
        // Instruments, no minutes of "modeling data". Started HERE, not at
        // DidFinish (#5228): the launch's own ~2 s main-thread stall happens
        // between the two, where a DidFinish start could never see it.
        MainThreadStallSampler.startIfEnabled()
        LaunchProfile.milestone("applicationWillFinishLaunching — engine connect starts")
        // The engine's async startup lives in the delegate, not in a scene `.task`: `@main
        // App.init` is synchronous and `.task` is per-scene, so the delegate is the
        // one app-level hook that fires exactly once, independent of any window.
        if EngineConfig.dropUnchosenPairedHost() {
            logger.notice("A paired Mac was stored as this Mac's engine without being chosen: using this Mac's own engine (#6418)")
        }
        Task { await controller.start() }
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        guard !isRunningXCTests() else { return }
        guard ProcessInfo.processInfo.environment["XCODE_RUNNING_FOR_PREVIEWS"] != "1" else { return }
        LaunchProfile.milestone("applicationDidFinishLaunching")
        ResizeProfile.install()
        // Windows are restored by now; a fresh start skips restoring for that one launch only.
        UserDefaults.standard.removeObject(forKey: StartFresh.ignoreSavedStateKey)
    }

    /// True once a quit has been accepted, so a second ⌘Q (or a Dock quit while
    /// the teardown is in flight) doesn't start a second teardown or double
    /// `reply(toApplicationShouldTerminate:)`.
    private var isTerminatingWithDeferredTeardown = false

    /// #4291: quit must be instant from the user's side. The old path did the
    /// whole teardown inside `applicationWillTerminate` — which included
    /// SIGTERM-then-`Thread.sleep`-poll for up to 5s on the MAIN thread — so ⌘Q
    /// beachballed for as long as the engine took to exit.
    ///
    /// The Mac-correct shape: accept the quit with `.terminateLater`, run the
    /// teardown off-main under a hard deadline (`TerminationDeadlinePolicy`),
    /// escalate SIGTERM → SIGKILL past it, and reply either way. Nothing is lost
    /// by not waiting longer: the engine's own `FICHERO_PARENT_PID` watchdog
    /// self-terminates any child that outlives us.
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        // The unit-test host never spawned an engine (see
        // `applicationDidFinishLaunching`), so there is nothing to tear down and
        // an unanswered `.terminateLater` would hang the harness.
        guard !isRunningXCTests() else { return .terminateNow }
        guard !isTerminatingWithDeferredTeardown else { return .terminateLater }
        isTerminatingWithDeferredTeardown = true

        // Drop unresolved DRAG-pasteboard promises BEFORE AppKit's terminate
        // path resolves them (Daniel's force-quit backtrace, 2026-08-10:
        // CFPasteboardResolveAllPromisedData → SwiftUI
        // loadDataRepresentationSynchronously → semaphore_wait ON the main
        // thread, waiting for promise data only the main thread can produce
        // — a guaranteed deadlock whenever a sidebar/library drag happened
        // that session). Drag-pasteboard content is worthless after quit;
        // clearing it removes the promises terminate would block on. The
        // GENERAL pasteboard is untouched — user copies survive quit.
        NSPasteboard(name: .drag).clearContents()

        logger.info("Quit requested — deferring termination for bounded engine teardown (#4291)")
        Task {
            // `stopAndAwaitExit` signals on the main actor and then polls off it
            // with `Task.sleep`, so the run loop keeps drawing/servicing events
            // while the child exits.
            await controller.stopAndAwaitExit()
            logger.info("Engine teardown finished (or deadline spent) — replying terminate (#4291)")
            NSApp.reply(toApplicationShouldTerminate: true)
        }
        return .terminateLater
    }

    func applicationWillTerminate(_ notification: Notification) {
        logger.info("App will terminate - stopping backend...")
        // Backstop only: `applicationShouldTerminate` has normally already reaped
        // the child, which clears the tracked pid and makes this a no-op. It still
        // matters for termination paths that skip `shouldTerminate` (e.g. a
        // programmatic `NSApp.terminate` short-circuit or the test host).
        controller.stop()
    }

    /// Opens the primary `id: "main"` scene. Installed by `libraryWindowRoot`
    /// the first time a window mounts (#4530) — `openWindow` is a SwiftUI
    /// environment action and cannot be read from an AppDelegate, but the
    /// action itself is app-scoped and stays valid after its window closes,
    /// so capturing it once is enough to reopen later.
    var openMainWindow: (() -> Void)?

    /// Dock-icon click with every window closed (#4530).
    ///
    /// DOCUMENTED behavior, not a guess: AppKit's default handling "goes
    /// through the standard untitled document creation" when it finds no
    /// visible windows. Fichero is not document-based — there is no
    /// NSDocumentController and no untitled document to create — so the
    /// default does nothing at all, and clicking the Dock icon left the user
    /// with a running app and no way into it.
    ///
    /// Per the same documentation, handling the event ourselves means
    /// returning `false`. We return `true` (let AppKit proceed as normal) only
    /// when we cannot handle it: windows already exist, or no window has ever
    /// mounted so there is no captured action — returning `false` there would
    /// suppress AppKit's handling in exchange for nothing.
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows: Bool) -> Bool {
        guard !hasVisibleWindows, let openMainWindow else { return true }
        logger.info("Dock reopen with no visible windows — opening main window (#4530)")
        openMainWindow()
        return false
    }

    func applicationSupportsSecureRestorableState(_ app: NSApplication) -> Bool {
        true
    }

    /// #8510: the unit-test host opens no window at launch. Every test-host SIGSEGV on the iMac gate ran out of the main
    /// thread's 8 MB stack on this path: AppKit's launch open-untitled, SwiftUI's `showInitialWindows`, `makeKeyAndOrderFront`
    /// of the main window, then six nested `scenesDidChange`/`graphDidChange` levels over the Debug build's scene and
    /// ContentView bodies. A unit test builds the views it checks itself. A person's launch opens the window.
    func applicationShouldOpenUntitledFile(_ sender: NSApplication) -> Bool {
        Self.opensWindowAtLaunch(underTests: isRunningXCTests())
    }

    nonisolated static func opensWindowAtLaunch(underTests: Bool) -> Bool { !underTests }
}

@main
struct FicheroApp: App {
    private let logger = Logger(subsystem: "app.fichero.fichero", category: "FicheroApp")
    @Environment(\.openWindow) private var openWindow
    // App delegate for lifecycle events
    @NSApplicationDelegateAdaptor(FicheroAppDelegate.self) private var appDelegate

    // The engine lifecycle is app-owned (#3945): the AppDelegate holds the single
    // EngineLifecycleController. These read its instances so the whole App body —
    // every appState/backendService reference and the .environment injections —
    // stays unchanged, while ownership + startup move to the delegate. @Observable
    // objects are tracked wherever their properties are read in body; @State is
    // only about ownership/lifetime, which now belongs to the controller.
    private var backendService: EmbeddedBackendService { appDelegate.controller.backendService }
    private var appState: AppState { appDelegate.controller.appState }
    @State private var viewSettings = ViewSettings()
    private let featureManager = FeatureManager.shared
    @State private var claimFocusState = ClaimFocusState.shared
    @State private var kgFocusState = KGFocusState.shared

    // Library manager - the app-owned controller holds the shared singleton (#3945).
    private var libraryManager: LibraryManager { appDelegate.controller.libraryManager }

    // App-level fallback observer injected into secondary scenes (artifact-detail,
    // citation-detail, etc.) that don't go through LibraryWindow. Prevents
    // @Environment(WorkflowExecutionObserver.self) crashes if workflow-aware views
    // are ever embedded in those scenes (#1587). LibraryWindow's own per-window
    // observer overrides this for the main window tree.
    @State private var appExecutionObserver = WorkflowExecutionObserver()

    /// #2381: true when the app launched with Option held, so the remote-client
    /// connection chooser should be presented over the main window. Decided once
    /// at launch in `init()`; never set for non-interactive (preview/UI-test)
    /// hosts.
    @State private var showRemoteConnectionChooser: Bool

    init() {
        // #4227: engine -> server rename; copy the saved host forward before
        // any store reads the canonical key.
        EngineConfig.migrateLegacyHostKeyIfNeeded()
        // #2381: decide the launch connection mode BEFORE any early return so
        // this @State is initialized on every path. A normal launch uses the
        // embedded local engine; holding Option surfaces the remote-host chooser.
        let env = ProcessInfo.processInfo.environment
        // #3968: `isUITesting()` is also true in embedded-engine UI-test mode
        // (which is *defined* as `isUITesting() && hasFlag`), but that mode is
        // supposed to launch the real engine interactively. The carve-out lives
        // in ONE predicate now — `suppressesBootSideEffectsForUITesting()` —
        // rather than being spelled out both here and in
        // `currentEngineProvisioningInputs`, with nothing forcing the two to agree.
        let interactiveLaunch = !(env["XCODE_RUNNING_FOR_PREVIEWS"] == "1"
            || env["XCODE_RUNNING_FOR_PLAYGROUNDS"] == "1" || isRunningXCTests()
            || suppressesBootSideEffectsForUITesting())
        // Nothing but the health check dials the engine until it has answered health (`engine.launch.no-engine-call-before-ready`);
        // `EngineReadinessProbe` opens the gate.
        if interactiveLaunch { EngineReadyGate.shared.close() }
        let optionHeld = interactiveLaunch && EngineConfig.optionKeyHeldAtLaunch()
        self._showRemoteConnectionChooser = State(
            initialValue: EngineConfig.macLaunchConnectionMode(
                optionKeyHeld: optionHeld,
                isInteractiveLaunch: interactiveLaunch
            ) == .remoteConnectionChooser
        )

        // Xcode Previews / Playgrounds host the app to render a single view —
        // skip everything that blocks (modal "Move to Applications?" prompt,
        // saved-library restore that opens DuckDB files). The preview canvas
        // doesn't need either; renders are pure SwiftUI tree walks against
        // mock data.
        if env["XCODE_RUNNING_FOR_PREVIEWS"] == "1"
            || env["XCODE_RUNNING_FOR_PLAYGROUNDS"] == "1"
            || isRunningXCTests() {
            logger.info("FicheroApp.init: preview/playground/XCTest host — skipping installer + library restore")
            return
        }

        // XCUITest run (#1230): open an explicit fixture in either mode. The
        // non-embedded path then skips installer and saved-library side effects;
        // embedded tests continue so they can launch the bundled engine.
        if isUITesting() {
            openUITestLibraryOverrideIfNeeded()
            if !isEmbeddedEngineUITesting() { return }
        }

        // Materialize saved libraries BEFORE the scene graph builds (launch
        // speed, #4036): the first window frame then mounts the real library
        // shell showing whatever this restores (Global, if nothing else, per
        // #4783 — the bespoke "no library" screen is gone). This no longer
        // races the engine bind — restore is local-only now; data loads and registry writes
        // defer/fail-soft until the authenticated probe flips ready (see
        // `restoreSavedLibraries`'s doc comment).
        //
        // NOT in embedded-engine UI-test mode: that path reaches here (its
        // early-return above is carved out on purpose), but restoring would
        // open the DEVELOPER'S real saved libraries into the test app — the
        // harness seeds its own library through the engine registry instead.
        if !isUITesting() {
            LibraryManager.shared.restoreSavedLibraries()
            LibraryManager.shared.savedLibrariesRestoredAtLaunch = true
            LaunchProfile.milestone("saved libraries materialized (pre-ready)")
        }
    }

    // MARK: - File Opening

    private func handleOpenURL(_ url: URL) {
        logger.info("handleOpenURL: \(url.path)")

        // Account invite link (#3157): route to the redeem gate. The token is a
        // secret query param, so it is never logged.
        if let token = SessionStore.inviteToken(from: url) {
            appState.sessionStore.beginInviteRedemption(token: token)
            return
        }

        // Pairing link (#3788). The app MINTS fichero:// links, offers Copy and
        // Share buttons for them, and iOS has a full receive path — but macOS fell
        // through to `openLibrary(at:)` and tried to open "fichero://pair?…" as a
        // LIBRARY FOLDER. So a tapped link did nothing (and the scheme was not even
        // registered — see Info.plist CFBundleURLTypes, added in the same commit).
        //
        // It does NOT pair silently: pairing repoints this Mac at a remote host, so
        // the link prefills the existing pairing field and the user presses Connect.
        // Accepts both fichero://pair and the https://tubb.ca/apps/fichero/pair universal
        // link (#3791) so a tapped invite works even where the scheme isn't
        // registered.
        if RemoteClientPairing.isPairingInviteLink(url) {
            logger.info("handleOpenURL: pairing link received")  // never log the payload
            appState.pendingPairingInvite = url.absoluteString
            appState.openSettings(tab: .connect)
            return
        }

        // A citable segment reference (#5164): resolve it in the current library and open its page with
        // the segment selected. Never a library path: before this it fell through and was opened as one.
        if let reference = SegmentReference.parse(url) {
            Task { await openSegmentReference(reference) }
            return
        }

        // Check if this library is already open
        if let existingLibrary = libraryManager.openLibraries.first(where: { $0.url == url }) {
            logger.info("Library already open: \(existingLibrary.displayName)")
            libraryManager.currentLibraryId = existingLibrary.id
        } else {
            // Open the library and add to list
            let library = libraryManager.openLibrary(at: url)
            libraryManager.currentLibraryId = library.id
            logger.info("Opened library: \(library.displayName)")
        }

        // Safari model: just switch the current window, don't open new ones
        // App auto-activates on URL handling
    }

    /// The shared library-window root + its environment. Used by BOTH the
    /// primary `id: "main"` window and the value-seeded Duplicate Window group
    /// (#2262), so there is exactly one LibraryWindow scene definition — the
    /// duplicate path reuses it rather than introducing a parallel one.
    ///
    /// AnyView return — LOAD-BEARING (#4331 class, 2026-08-11): the composed
    /// scene generic overflowed the stack while SwiftUI's NewItemCommands
    /// resolved a KEYPATH into it (swift_getTypeByMangledName →
    /// buildEnvironmentPath, EXC_BAD_ACCESS code=2 building the File menu).
    /// Property splits bound the type-checker, not runtime type depth; only
    /// erasure truncates the generic the keypath walk must demangle. Same fix
    /// as requestBusesAndAppleScript (401d08ecd), applied at the widest
    /// boundary: the window root every scene shares.
    private func libraryWindowRoot(seed: WindowSeed?) -> AnyView {
        // App-level FALLBACK observer beneath the window tree (2026-09-17).
        // `LibraryWorkspaceRoot` injects the per-window observer and OVERRIDES
        // this wherever it renders — but anything mounted before/outside that
        // root (the no-library prompt, the backend gate, a detached hosting
        // boundary) had no observer at all and trapped on a non-optional
        // `@Environment(WorkflowExecutionObserver.self)` read. Injecting the
        // fallback here costs nothing (an inner injection wins) and removes the
        // whole class of "found nothing at this boundary".
        AnyView(libraryWindowRootContent(seed: seed).environment(appExecutionObserver))
    }

    @ViewBuilder
    private func libraryWindowRootContent(seed: WindowSeed?) -> some View {
        // #2864/#3107: the root switches on the single `engine.phase` sum
        // type — one authoritative "is the backend usable" decision, not
        // ANDed booleans. `.setupNeeded` (iOS first-run pairing; never on
        // macOS, where the engine is embedded) renders BackendConnectionView.
        // Every other phase — `.starting`, `.ready`, and all failure phases
        // (`.portConflict` / `.authRejected` / `.unreachable` / `.failed`) —
        // renders LibraryWindow content immediately; per #4036 those
        // failures surface as toolbar chrome (`EngineStatusToolbarItem`),
        // not a full-window takeover, and a mid-session drop that exhausts
        // restarts raises the `appState.showBackendDropModal` alert (#4064).
        // The full-window BackendConnectionView is no longer the failure
        // surface, so the real UI is never hidden behind a connect splash.
        BackendRootGate(
            appState: appState,
            // The connection view's Retry runs the SAME connect sequence as
            // launch, respawning a wedged embedded engine (#3108) — the button
            // no longer re-implements start().
            onRetry: { await appDelegate.controller.retry() },
            setup: {
                // `.setupNeeded` never occurs on macOS (the engine is embedded,
                // not paired); render the connection view for symmetry if it does.
                BackendConnectionView(appState: appState)
            },
            content: {
                LibraryWindow(seed: seed)
            }
        )
        .environment(backendService)
        .environment(appState)
        .environment(viewSettings)
        .environment(libraryManager)
        .environment(featureManager)
        .environment(claimFocusState)
        .environment(kgFocusState)
        .environment(appState.mcpService)
        // Same retry closure as `onRetry` above, threaded via the environment
        // so `EngineStatusToolbarItem` (inside `content()`, which now renders
        // during `.starting` / failures too — #startup-transport-ux S1) can
        // offer Retry without re-implementing `start()` (#3108).
        .environment(\.engineRetry, { await appDelegate.controller.retry() })
        .environment(\.engineRestart, { try await appDelegate.controller.restart(reason: $0, whileStopped: $1) })
        // #4530: hand the app-scoped `openWindow` action to the delegate so
        // `applicationShouldHandleReopen` can reopen a window after the last
        // one closes. Captured while a window exists because that is the only
        // place the environment action is readable; the action itself outlives
        // the window that provided it.
        .onAppear { appDelegate.openMainWindow = { openWindow(id: "main") } }
        .onAppear {
            SharedLibraryOpener.install(libraryManager: libraryManager)
            SharingAddressFollower.install(appState: appState) { reason in
                try await appDelegate.controller.restart(reason: reason)
            }
        }
        .task { await libraryManager.checkSharedRows() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            Task { await libraryManager.checkSharedRows() }
        }
        .frame(minWidth: 640, minHeight: 700)
        // ★ EVERY FRAME PERFECT (#3615): the semantic surface color is the BASE
        // layer under the whole window, so the BackendConnectionView → LibraryWindow
        // → ContentView handoffs (and any first-frame gap while content lays out)
        // read as the app surface, never a bare system-white flash. Matches
        // BackendConnectionView's own fill so the swap is seamless.
        .background(Color(platformColor: .windowBackgroundColor))
    }

    var body: some Scene {
        WindowGroup("Fichero", id: "main") {
            libraryWindowRoot(seed: nil)
                // A host stopped sharing, or a shared library would not open: one alert (Step 8.8).
                .background { Color.clear.failureAlert(Bindable(libraryManager).sharingFailure) }
                // What the quit left unfinished: one alert, nothing runs until the person chooses (#6584).
                .modifier(StoppedAtQuitAlertModifier(libraryManager: libraryManager, engineReady: appState.isBackendRunning))
                .onOpenURL { url in
                    openOrImport(url)
                }
                // #2381: Option-at-launch surfaces the remote-host connection
                // chooser over the main window. A normal launch never sets this,
                // so the embedded local engine path is unchanged.
                .sheet(isPresented: SharedLibraryOpener.connectSheet(
                    libraryManager, optionLaunch: $showRemoteConnectionChooser)) {
                    RemoteConnectionChooserSheet(
                        appState: appState,
                        backendService: backendService,
                        libraryManager: libraryManager
                    )
                }
            // The engine is started by FicheroAppDelegate.applicationDidFinishLaunching,
            // NOT here (#3945). A window no longer triggers connect/auth — it only
            // observes EngineSession — so opening a second window/tab can't re-run
            // the sequence, which is what shouldReuseExistingConnection existed to
            // suppress (#3394/#3407). That guard is deleted.
        }
        .defaultSize(ContentView.defaultWindowSize)
        .windowStyle(.titleBar)
        .windowToolbarStyle(.unified(showsTitle: false))
        // #8510: the unit-test host presents and restores no main window at launch. SwiftUI shows the scene's first window
        // itself, past the delegate's applicationShouldOpenUntitledFile (the train still found "main-AppWindow-1" open);
        // the scene's own launch and restoration behaviour is what keeps it shut.
        .defaultLaunchBehavior(Self.mainWindowLaunch)
        .restorationBehavior(Self.mainWindowRestoration)
        .commands {
            #if os(macOS)
            // Replace the default About item with one that opens the custom
            // About window (#2557).
            // The app menu in Apple's order (Daniel, 2026-10-11, reviewed against iTerm): About and Check for Updates,
            // then Settings… with Set Up Fichero… beside it, Services and Hide, the one-time installers above Quit.
            // Reference windows (Language Coverage, Feature Tiers) live in Help (ViewMenuPaneSections).
            CommandGroup(replacing: .appInfo) {
                AboutWindowMenuButton()
                // Sparkle auto-update is the DMG/Developer-ID channel only. The Mac App Store forbids Sparkle's
                // helpers and does its own updates, so the MAS build (APP_STORE, no Sparkle) hides this (#3340).
                #if !APP_STORE
                Button("Check for Updates…") {
                    SparkleUpdater.shared.checkForUpdates()
                }
                #endif
            }
            #endif
            CommandGroup(after: .appSettings) {
                // The app's welcome, again: beside Settings, as File › Set Up New Project… is for a project.
                SetUpFicheroButton(libraryManager: libraryManager)
            }
            CommandGroup(before: .appTermination) {
                #if os(macOS)
                // The BBEdit pattern (Daniel, 2026-08-27): install the fichero CLI and MCP launchers from the app.
                // At the bottom, as iTerm keeps its installers: done once, out of the way.
                Button("Install Command-Line & MCP Tools…") {
                    openWindow(id: "install-tools")
                }
                #endif
                // Log out of the multi-user session (#2021/#2022). Only shown when a session is active; clears the
                // Keychain token and drops back to the login gate.
                LogOutMenuButton(appState: appState)
                Divider()
            }

            // The Models & Providers window has no commands of its own (a fourth `.newItem` replacement looped scenesDidChange).
            // Its item sits in the singleton-windows section, directly under Activity's automatic item, with its own chord.
            CommandGroup(after: .singleWindowList) {
                ModelsWindowMenuButton()
                RecipesWindowMenuButton()
            }

            // File menu - Database/Library management
            CommandGroup(replacing: .newItem) {
                FileMenuCommands()
                    .environment(libraryManager)
            }

            // Edit menu — ⌘Z drives the audited-action undo (#2015), replacing
            // SwiftUI's view-local UndoManager items so there's exactly one Undo.
            // ⌘⇧Z Redo added (menu audit 2026-09-17): this group previously
            // supplied Undo only, so text editors had no way back once undone.
            CommandGroup(replacing: .undoRedo) {
                UndoLastActionButton()
                RedoLastActionButton()
            }

            // Edit menu
            // REPLACING, not after: `after: .pasteboard` left the system's own
            // Select All in place, so the Edit menu showed TWO rows — ours with
            // the shortcut and the system's disabled beneath it (Daniel, live
            // 2026-08-23). One chord, one row, one owner. `.textEditing` is the
            // group that carries Select All; the app has no menu-driven Find
            // (its search surfaces own ⌘F themselves), so nothing else in the
            // group is being displaced.
            CommandGroup(replacing: .textEditing) {
                // ⌘A, routed by focus (#4376). It disables itself whenever the
                // app has no business claiming ⌘A — so the reader's WebKit
                // surface still gets its own select-all through the responder
                // chain.
                SelectAllButton()

                Divider()

                FocusedRenameButton()

                FocusedDeleteButton()
                    .keyboardShortcut(.delete, modifiers: [.command])

                // Exclude / Include, Bookmark…, Add to Workspace…: the context menus' own items (#5652).
                FocusedItemOrganiseButtons()
                // Proposed Document ▸ and Direction ▸: the Items list's own menus (#5652).
                FocusedProposalAndDirectionMenus()

                // The Trash's verbs (#5243): the same components the Trash pane's context menu shows.
                FocusedPutBackButton()
                FocusedEmptyTrashButton()

                GroupItemsMenuSection()

                // Edit › Segments ▸ (#6413; was Page › Segments).
                SegmentsEditMenu()

                Divider()

                // Find section (CD 2026-09-16): ⌘F "Search" is the native library
                // search field (`.searchable` owns ⌘F — no menu twin, so no second
                // owner of the chord); ⌘⌥F "Find in Page" finds within the focused
                // document. Two distinct finds, both here where macOS users expect them.
                ShowFindBarButton()
            }

            // View menu items
            CommandGroup(after: .toolbar) {
                ViewMenuCommands()
                    .environment(viewSettings)
            }

            // No hand-rolled Activity item here (#4524): a `Window` scene's
            // title is listed "in the list of available singleton windows that
            // the Windows menu displays automatically" (SwiftUI `Window` docs),
            // so the Activity scene below already owns its Window-menu entry —
            // in the standard singleton-windows section, not the menu bottom —
            // and a CommandGroup copy would be a duplicate.

            // Go menu (#4121, Finder's Go/View split): Back/Forward/Go Up
            // leave the View menu. ONE CommandsBuilder element (arity is at
            // the 10-entry cap, #3347) composing the menu + the .sidebar
            // replacement that keeps the system sidebar items suppressed.
            GoMenuCommands()

            // Read + Knowledge menus — declared after View/Go, before Format
            // (menus-and-commands spec: `… View · Go · Read · Knowledge · …`).
            // The former `CommandMenu("Data")` is renamed to Knowledge and its
            // verbs organized into Workflows ▸ / Chat ▸ flyouts; the reading
            // verbs (Reader Lens, Zoom) move out of View into Read. Composed as
            // ONE CommandsBuilder element so this stays under the 10-entry
            // arity cap (#3347), same as GoMenuCommands / FormatMenuCommands.
            PageAndProjectMenuCommands()

            // One CommandsBuilder element (arity limit): Format's system
            // commands + Show Ruler, which lives in Format not View (#4121
            // View-menu diet — TextEdit/Pages precedent).
            FormatMenuCommands()

        }

        // Duplicate Window (#2262, reform master plan §J): a value-seeded
        // sibling of the primary "Fichero" window. `openWindow(value: WindowSeed)`
        // lands here; LibraryWindow seeds the cloned window's library + selection
        // + lens (the #2273 scene-storage keys) from the WindowSeed before its
        // content mounts. Reuses the exact same LibraryWindow root + environment
        // as the primary window — no parallel scene. Gated in the menu on
        // `@Environment(\.supportsMultipleWindows)`.
        WindowGroup("Fichero", for: WindowSeed.self) { $seed in
            libraryWindowRoot(seed: seed)
        }
        .defaultSize(ContentView.defaultWindowSize)
        .windowStyle(.titleBar)
        .windowToolbarStyle(.unified(showsTitle: false))
        // #4331: every scene WITHOUT this synthesizes SwiftUI's default
        // NewItemCommands, whose keypath demangle walks the whole scene-graph
        // generic environment on scenesDidChange (2026-08-12 main-thread
        // trace). The first fix here was `.commandsRemoved()`, on the belief
        // that "the menu bar is app-wide and the MAIN WindowGroup supplies
        // every command". FALSIFIED LIVE (Daniel 2026-08-13 morning, "no
        // file menu?"): with a seed-group window key — which is what session
        // restore brings back — the menu bar drops the app's custom menus,
        // File first among them. So this scene replaces the crash-prone
        // default new-item group with the SAME File menu the main group
        // declares: a seed window IS a library window, and an empty
        // replacement would hide File again whenever one is key.
        .commands {
            CommandGroup(replacing: .newItem) {
                FileMenuCommands()
                    .environment(libraryManager)
            }
        }

        // Track B (#2003): a detachable artifact-detail scene. Torn off from
        // the inspector's Artifacts tab, it follows the shared FocusedArtifact
        // selection by default (with a pin toggle to park on one artifact).
        // Read-only — it observes FocusedArtifact.shared's resolved snapshot,
        // so it needs no library-service environment plumbing.
        #if os(macOS)
        // Standard About window (#2557), opened from the App menu's About item.
        // Single-instance `Window`, sized to its content.
        Window("About Fichero", id: "about") {
            AboutView()
                .environment(appState)
                // #4703: app-level fallback observer on every scene root — a
                // non-optional @Environment(WorkflowExecutionObserver.self) read
                // anywhere under this scene must never trap.
                .environment(appExecutionObserver)
        }
        .windowResizability(.contentSize)
        .defaultPosition(.center)
        // About lives ONLY in the App menu (the CommandGroup(replacing:
        // .appInfo) button). A titled `Window` scene otherwise lists itself
        // in the Windows menu automatically — which put a second "About
        // Fichero" there (live-repro 2026-08-04). Same suppression contract
        // as the Activity Detail scene (#4524).
        .commandsRemoved()

        Window("Feature Tier Legend", id: "feature-tier-legend") {
            FeatureTierLegendWindow()
                // #4703: app-level fallback observer on every scene root — a
                // non-optional @Environment(WorkflowExecutionObserver.self) read
                // anywhere under this scene must never trap.
                .environment(appExecutionObserver)
        }
        .windowResizability(.contentSize)
        .defaultSize(width: 420, height: 520)
        // Opened from the App menu's tier button only — suppress the
        // automatic Windows-menu entry, as with About above (#4524).
        .commandsRemoved()
        .defaultPosition(.center)

        Window("Install Command-Line & MCP Tools", id: "install-tools") {
            InstallToolsWindow()
                // #4703: app-level fallback observer on every scene root — a
                // non-optional @Environment(WorkflowExecutionObserver.self) read
                // anywhere under this scene must never trap.
                .environment(appExecutionObserver)
        }
        .defaultSize(width: 560, height: 560)
        // App-menu button only — same Windows-menu suppression as the
        // legend and About windows (#4524).
        .commandsRemoved()
        .defaultPosition(.center)
        #endif

        detailScenes

        // The Models and Providers window (#6588), its own scene file.
        ModelsWindowScene(appState: appState, libraryManager: libraryManager, observer: appExecutionObserver)

        // The Recipes window (`recipes-window.window.opens-on-the-row`), its own scene file.
        RecipesWindowScene(appState: appState, libraryManager: libraryManager, observer: appExecutionObserver)

        // Activity monitor (#2546 / B2): the poppable live workflow monitor —
        // the window's root IS the hierarchical outline table. Resolves the
        // active library's shared WorkflowExecutionStore via LibraryManager and
        // observes it live; needs libraryManager + the app-level execution
        // observer injected here (env from the main window does not flow into a
        // separate scene). Opened via `openWindow(id: "activity-monitor")`.
        // `Window`, not `WindowGroup`: there is exactly one activity monitor and
        // one detail. A WindowGroup lets the user open unlimited copies and
        // RESTORES every one of them at launch — five had accumulated in a real
        // session. It also breaks `openWindow(id:)`, which targets a group
        // rather than a specific instance, so the menu item raised whichever
        // copy AppKit picked instead of the one holding the selection.
        Window("Activity", id: ActivityWindowSelectionState.monitorWindowID) {
            ActivityMonitorWindow()
                .environment(appState)  // ActivityDetailsView reads it; absent, the window traps (#5811)
                .environment(libraryManager)
                .environment(appExecutionObserver)
        }
        // Above the content's minimum, so a first open is not pinned to it (#6661).
        .defaultSize(width: ActivityPaneView.windowMinWidth + 60, height: ActivityPaneView.windowMinHeight + 80)
        // The Window menu's automatic "Activity" item is this scene's own
        // command (#4524); the shortcut rides it — documented: "A scene's
        // keyboard shortcut is bound to the command it adds for … bringing a
        // singleton window forward (in the case of Window)"
        // (Scene.keyboardShortcut docs). ⌥⌘0, matching the Xcode navigator
        // grammar Daniel asked for (2026-08-28); it replaced ⌥⌘A, which sat
        // one modifier away from Select All on a window that lists runs.
        .keyboardShortcut("0", modifiers: [.option, .command])
        // #4331: keep the automatic Window-menu item (#4524 needs it — so no
        // blanket commandsRemoved here), but replace the default new-item
        // group so this scene never builds NewItemCommands' keypath demangle.
        //
        // Replace WITH THE FILE MENU, never with `{}` (Daniel 2026-08-13/14,
        // "still no file menu"): scenes' `.newItem` replacements merge with
        // one winner app-wide, and this scene's EMPTY replacement was the
        // winner — the File menu held no items and macOS hid it entirely.
        // Every scene that replaces `.newItem` supplies the SAME
        // FileMenuCommands, so there is no losing order.
        .commands {
            CommandGroup(replacing: .newItem) {
                FileMenuCommands()
                    .environment(libraryManager)
            }
        }

        // The Activity Detail window is gone (`activity.one-window`, #6441): the one Activity window's Inspector shows the
        // selected row.

        // `Settings` is a SEPARATE Scene: environment objects injected into the
        // main WindowGroup do NOT flow into it. Every object a settings pane
        // reads via @EnvironmentObject must be re-injected here, or its body
        // traps with "No ObservableObject of type … found" the moment the pane
        // is constructed. TabView builds ALL tabs eagerly, so AI's Downloads
        // area (which needs LibraryManager) is constructed on open even when it
        // isn't the front segment — hence the crash guard from #2051.
        Settings {
            SettingsView()
                .environment(appExecutionObserver)
                .environment(appState)
                .environment(backendService)
                .environment(libraryManager)
                // The Settings scene is separate — inject the SAME app-wide
                // ViewSettings the main window uses so the per-view panes (#3680)
                // edit the live view config, not a detached copy.
                .environment(viewSettings)
                // Same reasoning for the feature flags (#3033/#3034): the panes now
                // read @Environment(FeatureManager.self) var featureManager instead of
                // grabbing FeatureManager.shared themselves, so the scene must inject it.
                // A singleton is legitimate at the composition root — not in a pane.
                .environment(FeatureManager.shared)
                // The Settings panes that restart the engine read this; the main window's value does not reach here.
                .environment(\.engineRestart, { try await appDelegate.controller.restart(reason: $0, whileStopped: $1) })
        }
    }
}

extension FicheroApp {
    /// #8510: false in the unit-test host, so its main window scene is neither presented nor restored at launch.
    static var mainWindowOpensAtLaunch: Bool { FicheroAppDelegate.opensWindowAtLaunch(underTests: isRunningXCTests()) }
    static var mainWindowLaunch: SceneLaunchBehavior { mainWindowOpensAtLaunch ? .automatic : .suppressed }
    static var mainWindowRestoration: SceneRestorationBehavior { mainWindowOpensAtLaunch ? .automatic : .disabled }

    /// A folder or file dropped on the Dock icon (#4182) imports like a window drop; every other URL
    /// was, and still is, handled by `handleOpenURL`.
    fileprivate func openOrImport(_ url: URL) {
        if DroppedURLs.classify([url]).importURLs.isEmpty {
            handleOpenURL(url)
        } else {
            importAppOpenedURL(url)
        }
    }

    /// Import a URL the system opened in the app (Dock drop) into the current library, with the
    /// batches and the copy mode a content-pane drop uses (#4182). The engine announces each
    /// created document, so the sidebar fills as the import runs; the trailing refresh covers a
    /// dropped change stream.
    private func importAppOpenedURL(_ url: URL) {
        let library = libraryManager.currentLibraryId.flatMap { libraryManager.getLibrary(id: $0) }
            ?? libraryManager.globalLibrary
        guard let library else {
            logger.error("Dock drop import failed: no target library")
            return
        }
        let inboxId = library.documentStore.collections.first(where: {
            $0.name == "Inbox" && $0.parentId == nil && $0.docType == .folder
        })?.id
        let batches = DroppedURLs.appOpenImportBatches(url, inboxId: inboxId)
        Task { @MainActor in
            do {
                for batch in batches {
                    _ = try await library.importService.importFiles(
                        batch.urls, mode: .copy, parentId: batch.parentId
                    )
                }
            } catch {
                logger.error("Dock drop import failed: \(String(describing: error))")
            }
            await library.documentStore.refresh()
        }
    }
}

private struct FeatureTierLegendWindow: View {
    private let featureManager = FeatureManager.shared

    private var orderedTiers: [FeatureTier] {
        FeatureTier.allCases.sorted { $0.rawValue < $1.rawValue }
    }

    private func features(for tier: FeatureTier) -> [FeatureDescriptor] {
        FeatureTiers.map.values
            .filter { $0.tier == tier }
            .sorted { $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending }
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Text(featureManager.buildTierStatusText)
                    .font(.headline)

                ForEach(orderedTiers, id: \.self) { tier in
                    VStack(alignment: .leading, spacing: 8) {
                        HStack(spacing: 8) {
                            Circle()
                                .fill(tier.legendColor)
                                .frame(width: 10, height: 10)
                            // Legend teaches the glyph (#4122): "β BETA".
                            Text(
                                tier.tierBadgeGlyph.isEmpty
                                    ? tier.tierBadgeText
                                    : "\(tier.tierBadgeGlyph) \(tier.tierBadgeText)"
                            )
                            .font(.headline)
                            Text("- visible in \(tier.environmentValue) builds and above")
                                .foregroundStyle(.secondary)
                        }

                        ForEach(features(for: tier), id: \.name) { feature in
                            Text(feature.name)
                                .font(.body)
                                .foregroundStyle(.primary)
                        }
                    }
                }
            }
            .padding(20)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}

// MARK: - Detail scenes

extension FicheroApp {
    /// The five detachable detail scenes (artifact/citation/annotation/note/
    /// document). In an extension so `FicheroApp`'s struct body stays inside
    /// the type-body budget — the #4331 launch-crash fix added
    /// `.commandsRemoved()` to each (see the note on the Artifact scene).
    @SceneBuilder
    var detailScenes: some Scene {
        WindowGroup("Artifact", id: "artifact-detail") {
            ArtifactDetailWindow()
                .environment(appExecutionObserver)
        }
        .defaultSize(width: 480, height: 620)
        // #4331 launch crash (2026-08-12): SwiftUI builds its DEFAULT
        // NewItemCommands for any scene that doesn't replace/remove commands,
        // and that build walks a keypath through the app's composed scene
        // generic — the demangle overflowed the stack under scene-restore
        // recursion. The MAIN scene replaces .newItem; every auxiliary scene
        // must remove its defaults so the walk never runs for them.
        .commandsRemoved()

        // Track B (#2004): detachable citation detail scene, torn off from the
        // Citations inspector tab and following FocusedCitation.shared by default.
        // Read-only — no library-service environment plumbing needed.
        WindowGroup("Citation", id: "citation-detail") {
            CitationDetailWindow()
                .environment(appExecutionObserver)
        }
        .defaultSize(width: 480, height: 560)
        .commandsRemoved()

        // Track B (#2010 / #2011): detachable annotation + note detail scenes,
        // each torn off from its inspector tab and following the matching shared
        // focus holder by default. Read-only in the detached scene, so they
        // need no library-service environment plumbing.
        WindowGroup("Annotation", id: "annotation-detail") {
            AnnotationDetailWindow()
                .environment(appExecutionObserver)
        }
        .defaultSize(width: 480, height: 620)
        .commandsRemoved()

        WindowGroup("Note", id: "note-detail") {
            NoteDetailWindow()
                .environment(appExecutionObserver)
        }
        .defaultSize(width: 480, height: 620)
        .commandsRemoved()

        WindowGroup("Document", id: "document-detail") {
            documentDetailSceneRoot()
                // #4703: app-level fallback observer on every scene root — a
                // non-optional @Environment(WorkflowExecutionObserver.self) read
                // anywhere under this scene must never trap.
                .environment(appExecutionObserver)
        }
        .defaultSize(width: 540, height: 720)
        .commandsRemoved()

        // loove language-coverage matrix (#1820/#2116): its own window, opened
        // from the App menu's "Language Coverage…" button and the AI settings
        // header, both via `openWindow(id: "loove-coverage")`. Self-contained —
        // LooveCoverageView owns its LooveCoverageService, which talks to the
        // existing /api/model-comparison/language-fit route through the generated
        // client, so it needs no library-service environment plumbing. Lives here
        // (not in the main `body`) so the App struct's Scene buildBlock stays under
        // the 10-arity cap. Windows-menu entry suppressed like the sibling
        // diagnostic windows; it's reached from the menu button and settings.
        Window("Language Coverage", id: "loove-coverage") {
            LooveCoverageView()
                // #4703: app-level fallback observer on every scene root — a
                // non-optional @Environment(WorkflowExecutionObserver.self) read
                // anywhere under this scene must never trap.
                .environment(appExecutionObserver)
        }
        .defaultSize(width: 1080, height: 640)
        .commandsRemoved()
        .defaultPosition(.center)

        // SPARQL console (#3298, #4705 increment 3): its own window, opened
        // from the Knowledge menu's "SPARQL Console…" item via
        // `openWindow(id: "sparql-console")`. Recovered from the retired
        // `OntologyBrowser`'s sheet (creative director 2026-06-25 ruling
        // #2593/#2614: SPARQL must stay visible, never deleted). Self-contained
        // like `loove-coverage` — `KGQueryStore` is an app-level store
        // (`AppState.kgQueryStore`, built from the API client, not
        // library-scoped), so no `.libraryServiceEnvironment(library)` is
        // needed. Windows-menu entry suppressed like every sibling diagnostic
        // window; reached only from the Knowledge menu.
        Window("SPARQL Console", id: "sparql-console") {
            SPARQLConsoleView()
                .environment(appState.kgQueryStore)
                // #4703: app-level fallback observer on every scene root — a
                // non-optional @Environment(WorkflowExecutionObserver.self) read
                // anywhere under this scene must never trap.
                .environment(appExecutionObserver)
        }
        .defaultSize(width: 720, height: 560)
        .commandsRemoved()
        .defaultPosition(.center)
    }
}

extension FicheroApp {
    /// The document-detail scene's root, with the FULL boundary re-injection
    /// (#4513, the Mac crash class): a detached scene inherits NOTHING, and
    /// DocumentDetailWindow's subtree reads thirteen services non-optionally.
    /// The ONE shared list (libraryServiceEnvironment) — never a hand-copied
    /// subset. The window still resolves its own per-document library inside;
    /// this covers the first mount before FocusedDocument publishes.
    @ViewBuilder
    func documentDetailSceneRoot() -> some View {
        if let library = libraryManager.getLibrary(
            id: FocusedDocument.shared.libraryId ?? UUID()
        ) ?? libraryManager.globalLibrary {
            DocumentDetailWindow()
                .environment(libraryManager)
                .environment(claimFocusState)
                .environment(kgFocusState)
                .libraryServiceEnvironment(library)
        } else {
            // No library open at all — the window renders its own
            // "select a document" empty state and reads no services.
            DocumentDetailWindow()
                .environment(libraryManager)
                .environment(claimFocusState)
                .environment(kgFocusState)
        }
    }
}

// The URL handler's segment-reference step (#5164), apart so the app's body stays under its length limit.
extension FicheroApp {
    /// `fichero:segment/…` opened from outside (#5164): the engine resolves it (following a merge or a
    /// split, refusing another library's), then the sidebar reveals the page and the window selects the
    /// segment. A reference that does not resolve is logged and beeps -- never opened as something else.
    fileprivate func openSegmentReference(_ reference: SegmentReference) async {
        guard let library = libraryManager.openLibraries.first(where: { $0.id == libraryManager.currentLibraryId }) else {
            logger.error("handleOpenURL: a segment reference, but no library is open")
            NSSound.beep()
            return
        }
        do {
            let locations = LocationService(ficheroClient: library.segmentService.client)
            guard let landing = try await reference.resolve(with: locations) else {
                logger.error("handleOpenURL: the referenced segment was deleted and has no successor")
                NSSound.beep()
                return
            }
            NotificationCenter.default.post(
                name: .sidebarRevealDocument, object: nil,
                userInfo: ["documentId": landing.documentId, "segmentId": landing.segmentId]
            )
        } catch {
            logger.error("handleOpenURL: the segment reference did not resolve: \(error.localizedDescription)")
            NSSound.beep()
        }
    }
}
#endif
