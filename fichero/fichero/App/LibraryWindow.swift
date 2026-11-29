#if canImport(AppKit)
import AppKit
#endif
import FicheroAPIClient
import OSLog
import SwiftUI

#if os(macOS)

// MARK: - LibraryWindow

/// Whether a library counts as GENUINELY EMPTY for first-run purposes (#4017b).
///
/// Two things must both be true, and the first is the one that matters:
///
/// 1. **The library is LOADED** — `loadedLibraryIds` is only written after a
///    verified successful load; a failed load is deliberately left unloaded so
///    it retries (#3986-B). So "loaded" means confirmed, never "we have not
///    looked yet". Presenting onboarding during load would be the same bug
///    wearing a better gate: an absence read as an answer.
/// 2. **Nothing is in it but (at most) a leftover Inbox.** A new library is
///    now genuinely empty: NOTHING creates an Inbox any more (ruling
///    2026-08-31), so `allSatisfy` is vacuously true on its zero roots. The
///    Inbox clause stays only for libraries created BEFORE that ruling, which
///    still carry the empty folder they were seeded with — their one root must
///    not read as "has content", or those users would never see onboarding.
///    That is why this is an `allSatisfy` and not an `isEmpty`; it can become
///    one once no library in the wild carries a seeded Inbox.
func libraryIsLoadedAndEmpty(isLoaded: Bool, rootCollections: [Document]) -> Bool {
    guard isLoaded else { return false }
    return rootCollections.allSatisfy { document in
        document.name == "Inbox" && document.docType == .folder && document.parentId == nil
    }
}

/// Whether a window presents the app's welcome (`FirstRunWindow(mode: .firstRun)`): Fichero › Set Up
/// Fichero… asked for it and this is the window in front, or it is the app's first launch in an empty
/// project (#4017b). Asked for, it shows whatever the project holds (Daniel, 2026-10-11).
func appWelcomeIsDue(requested: Bool, isFrontWindow: Bool, firstRunCompleted: Bool, libraryIsLoadedAndEmpty: Bool) -> Bool {
    requested ? isFrontWindow : (!firstRunCompleted && libraryIsLoadedAndEmpty)
}

/// Whether a window presents setup (`FirstRunWindow(mode: .setUp)`) now: setup was asked for the
/// project THIS window shows, and the app's own first run is not already showing (it runs the
/// same recipe steps). Deliberately never reads `firstRunCompleted`, which governs only the app's
/// first launch (#5430, #5421).
func projectSetUpIsDue(requestedLibraryId: UUID?, windowLibraryId: UUID, firstRunShowing: Bool) -> Bool {
    !firstRunShowing && requestedLibraryId == windowLibraryId
}

/// Whether the main view's empty state offers Set Up… (`source.onboard.reachable`, #5421): only
/// for an empty container the person is browsing (`offersImport`) in a project that is loaded and
/// empty — the same "empty" first run uses — never for an empty folder in a full project or a
/// filter that hid every row.
func projectOffersSetUp(reason: LibraryEmptyReason, isLoaded: Bool, rootCollections: [Document]) -> Bool {
    reason.offersImport && libraryIsLoadedAndEmpty(isLoaded: isLoaded, rootCollections: rootCollections)
}

/// Main window view - simplified to just track one library per window
struct LibraryWindow: View {
    @Environment(LibraryManager.self) var libraryManager
    @Environment(AppState.self) var appState
    @Environment(ViewSettings.self) var viewSettings

    // internal (not private) so the same-type extension in LibraryWindow+Actions.swift can reach it
    @State var windowState: WindowState

    // App-wide workflow execution observer (uses @Observable, not ObservableObject)
    @State private var executionObserver = WorkflowExecutionObserver()

    // Observed so the first-run sheet binding is reactive to completion.
    private let featureManager = FeatureManager.shared

    @State private var hasInitialized = false
    @State private var showingFileImporter = false
    // #4783: the "provably unreachable" branch in `libraryWindowContent` was seen live once, so it
    // must be diagnosable, not just theoretically impossible. Guards the one-shot `.notice` log in
    // that branch so a window stuck there logs ONCE, not every re-render.
    @State private var loggedUnresolvedLibraryOnce = false
    // ponytail: NEVER auto-present a sheet in the same update cycle that flips
    // `isBackendRunning` — that's when DocumentTabView swaps ContentView in and the window's
    // NSToolbar does its FIRST full layout. Presenting mid-layout re-enters the toolbar update and
    // double-inserts an item → EXC_BREAKPOINT in -[NSToolbar _insertNewItemWithItemIdentifier:…]
    // (#3163, same class as the AddProvider first-launch crash fixed in AppState.loadProviders).
    // This flag trails backend-ready by a settle beat (see the .task in `body`) so the first-run
    // sheet can only present AFTER that first toolbar layout.
    @State private var firstRunSheetArmed = false
    @State private var firstLaunchDue = false  // `firstLaunchIsDue`, decided when armed (2026-10-10)
    /// File › Set Up New Project… in this window (#5482); internal for LibraryWindow+Actions.
    @State var showingNewProjectSetUp = false
    @State var hostWindow: NSWindow?
    @SceneStorage("libraryWindow.libraryId") var persistedLibraryId: String?

    // #2273 per-window state keys for duplicate-window restore and capture.
    // ContentView owns the live state; LibraryWindow just mirrors it.
    @SceneStorage("selectedSidebarItem") var sceneSelectedItemId: String?
    @SceneStorage("viewModeType") var sceneViewModeType: String = "library"
    @SceneStorage("viewModeItemId") var sceneViewModeItemId: String?

    @Environment(\.openWindow) var openWindow
    // #4064: the app-scoped retry entry point threaded down from the app root
    // (see FicheroApp.libraryWindowRoot). The Retry/Quit modal reuses it so a
    // mid-session drop never re-implements the connect sequence.
    @Environment(\.engineRetry) private var engineRetry

    /// Seed handed to a window opened via `openWindow(value: WindowSeed)`
    /// (Duplicate Window, #2262). `nil` for the primary / File ▸ New Window
    /// path, which keeps its existing pending-library + restore behavior.
    let seed: WindowSeed?

    let libraryWindowLogger = Logger(subsystem: "app.fichero.fichero", category: "LibraryWindow")

    init(seed: WindowSeed? = nil) {
        self.seed = seed
        // Seed the GLOBAL library, matching iOS (#4017).
        //
        // This was `UUID()` — a fresh random id that `getLibrary(id:)` can
        // never resolve, so `windowState.library` was nil on the first frame of
        // every launch and the window rendered the old no-library prompt: "Create a new
        // library or open an existing one to get started". A wall in front of
        // the app, asking a question whose answer is almost always "the one I
        // had last time", before showing anything.
        //
        // `LibraryManager.shared` inserts the Global library during its own
        // init — App construction, before the first frame — so this id resolves
        // immediately and the prompt never renders. `initializeWindow` still
        // upgrades to a restored or seeded library afterwards; this only
        // decides what the window shows before that arrives.
        //
        // iOS already did exactly this (`FicheroApp_iOS.swift:12`). Two
        // platforms seeding one window differently, with nothing forcing them
        // to agree, is why only one of them had the prompt.
        _windowState = State(wrappedValue: WindowState(libraryId: LibraryManager.globalLibraryId))
    }

    // Extracted from `body` so the ~40-modifier per-library environment chain
    // type-checks as its own expression — keeping it inline with the window's
    // sheet/onChange/focusedSceneValue chain overran the Swift type-checker's
    // budget once the #2262 Duplicate-Window plumbing was added.
    @ViewBuilder
    private var libraryWindowContent: some View {
        Group {
            if let library = windowState.library {
                LibraryWorkspaceRoot(
                    library: library,
                    windowState: windowState,
                    executionObserver: executionObserver
                )
            } else {
                // Theoretically unreachable by the id-resolution proof (#4783):
                // `windowState.libraryId` is always Global on the first frame (see
                // `init` below) and every later write goes through
                // `resolvedLibraryID`, whose final fallback IS Global — which
                // `LibraryManager.shared.init` loads synchronously before any
                // window can read it. But that proof is about the ID; this branch
                // is reached when the id is set yet `libraryManager.getLibrary(id:)`
                // still returns nil for it — e.g. the LIBRARY OBJECT it names was
                // closed/unregistered out from under this window, or hasn't been
                // (re-)registered yet. That gap is exactly what the creative
                // director hit live, so — unlike the deleted no-library prompt
                // takeover screen — it must recover and be diagnosable, not silent.
                //
                // Recovery: `windowState.library` reads `libraryManager.openLibraries`
                // (an `@Observable` stored property) through `getLibrary(id:)`, and
                // that read happens while THIS view's body is being evaluated —
                // SwiftUI's observation tracking attaches to any `@Observable`
                // property read during body evaluation, however indirectly it's
                // reached. So whenever `libraryManager.openLibraries` next mutates
                // (a library loads/re-registers) OR `windowState.libraryId` changes
                // (`assignLibrary` fires again), this view re-evaluates and takes
                // the `if` branch once the id resolves — it is not a dead end.
                //
                // A native `ProgressView` — the same loading affordance used
                // throughout the app — covers the wait honestly without inventing
                // new chrome; the one-shot `.notice` below makes a STUCK window
                // (never recovers) diagnosable from a sysdiagnose instead of
                // reading as a silent forever-spinner.
                ProgressView()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .onAppear {
                        guard !loggedUnresolvedLibraryOnce else { return }
                        loggedUnresolvedLibraryOnce = true
                        libraryWindowLogger.notice("""
                            libraryWindowContent unresolved (#4783): libraryId=\(windowState.libraryId, privacy: .public), \
                            isGlobal=\(windowState.libraryId == LibraryManager.globalLibraryId), \
                            openLibraries=\(libraryManager.openLibraries.count), \
                            globalRegistered=\(libraryManager.globalLibrary != nil)
                            """)
                    }
            }
        }
    }

    // Window chrome (accessor, file importer, scene-value command wiring, titles)
    // split out so neither this nor the sheet chain below overruns the type-checker.
    private var libraryWindowChrome: some View {
        libraryWindowContent
        .background(WindowAccessor { window in
            hostWindow = window
            // The window a UI verb drives once it is key (#5453).
            windowState.hostWindow = window
            syncHostWindowMetadata()
        })
        .fileImporter(
            isPresented: $showingFileImporter,
            allowedContentTypes: [.package],
            allowsMultipleSelection: false
        ) { result in
            handleFileImport(result)
        }
        // Scene-scoped so the File-menu commands resolve whenever this window
        // is key — not only while a descendant view holds keyboard focus.
        // Plain `.focusedValue` left "New Library…" disabled until some
        // inner control happened to be focused (#2042). Matches the rest of the
        // app's menu plumbing (sidebarMode, showInspector, librarySelectAll…).
        .focusedSceneValue(
            \.openLibraryAction, FocusedLibraryAction(isEnabled: true, run: { showingFileImporter = true })
        )
        .focusedSceneValue(\.newWindowAction, FocusedLibraryAction(isEnabled: true, run: { handleNewWindow() }))
        .focusedSceneValue(\.newTabAction, FocusedLibraryAction(isEnabled: true, run: { handleNewTab() }))
        .focusedSceneValue(\.duplicateWindowAction, duplicateWindowAction)
        .focusedSceneValue(\.newLibraryAction, FocusedLibraryAction(isEnabled: true, run: { handleNewLibrary() }))
        .focusedSceneValue(\.saveLibraryAction, FocusedLibraryAction(isEnabled: true, run: { handleSaveLibrary() }))
        .focusedSceneValue(\.closeLibraryAction, closeLibraryAction)
        // This window's step stack (#5658): views register their changes on it, and the Edit menu's
        // ⌘Z reads the key window's.
        .environment(windowState.steps)
        .focusedSceneValue(\.windowSteps, windowState.steps)
        .overlay(alignment: .bottom) { UndoRefusalNotice(steps: windowState.steps) }
        // Fichero › Set Up Fichero… on the key window (#5821).
        .focusedSceneValue(\.setUpAppAction, FocusedLibraryAction(
            isEnabled: true,
            target: windowState.libraryId.uuidString,
            run: { libraryManager.requestAppSetUp(from: windowState.libraryId) }
        ))
        // Project › Set Up… for this window's project (`source.onboard.reachable`, #5421).
        .focusedSceneValue(\.setUpProjectAction, FocusedLibraryAction(
            isEnabled: true,
            target: windowState.libraryId.uuidString,
            run: { libraryManager.requestSetUp(for: windowState.libraryId) }
        ))
        // Titlebar tracks the open library so the window title matches its
        // proxy icon (representedURL, set in syncHostWindowMetadata) — macOS
        // convention (#2489). Empty when no library is open. Folder/document
        // selection in the subtitle is a follow-up; ContentView still owns the
        // in-window breadcrumb context. The always-there project has no name, so its
        // window reads "Fichero" (`library.always-there-project.window-title`).
        .navigationTitle(AlwaysThereProject.windowTitle(projectName: windowState.library?.displayName))
        .navigationSubtitle("")
    }

    // App-level sheet presenters, split out from the onChange chain in `body`.
    private var libraryWindowSheets: some View {
        libraryWindowChrome
        // The run sheet (`segment-actions.run-sheet-from-the-outline`, #7112): shown by the window of the project it names.
        .sheet(item: Binding(
            get: { RunSheetPresenter.shared.item.flatMap { $0.libraryId == windowState.libraryId ? $0 : nil } },
            set: { if $0 == nil { RunSheetPresenter.shared.item = nil } }
        )) { item in
            if let library = windowState.library { RunSheet(item: item, library: library).environment(appState) }
        }
        // App-level sheets must be here to work when no library is open.
        // AI providers/models now live inside the native Settings window (#2586).
        .sheet(isPresented: Binding(
            get: { appState.showAddProvider },
            set: { appState.showAddProvider = $0 }
        )) {
            AddProviderSheet(
                onAdd: {
                    await appState.loadProviders()
                    appState.isFirstLaunchProviderSetup = false
                },
                isFirstLaunch: appState.isFirstLaunchProviderSetup
            )
            .environment(appState.providerService)
        }
        // First-run onboarding (#1947 — sole first-run path, replaces ContentView sheet).
        // It opens once the backend is reachable and stays up until Finish, even if a
        // library is assigned while the user moves through the onboarding steps.
        // Gated on `firstRunSheetArmed` so it never presents in the same update
        // cycle that mounts ContentView / first-populates the NSToolbar (#3163).
        .sheet(isPresented: Binding(
            get: {
                firstRunSheetArmed
                    && appState.isBackendRunning
                    // #4017b: on its own, a first launch shows only over a VERIFIED empty library.
                    // The flag alone said "nobody set a boolean", which is not the same fact as
                    // "this user has nothing yet".
                    && appWelcomeShowing
            },
            set: {
                guard !$0 else { return }
                libraryManager.appSetUpRequested = false
                featureManager.firstRunCompleted = true
                // First run already ran the recipe steps; a setup asked for this project is done.
                if libraryManager.setUpRequestedLibraryId == windowState.libraryId {
                    libraryManager.setUpRequestedLibraryId = nil
                }
            }
        ), onDismiss: {
            // Set Up a New Project… on the last screen: its Set Up opens here, in this window, now the welcome is gone
            // (#5828; no new window).
            if libraryManager.newProjectSetUpAfterWelcome {
                libraryManager.newProjectSetUpAfterWelcome = false
                showingNewProjectSetUp = true
            }
        }, content: {
            FirstRunWindow(mode: .firstRun, onProjectReady: { assignLibrary(id: $0) })
                .environment(appState)
        })
        .modifier(NewProjectSetUpSheet(isPresented: $showingNewProjectSetUp) { assignLibrary(id: $0) })
        // Setup for THIS window's project (#5421): Project › Set Up…, or an empty project's
        // Set Up…. The same flow as Inspector › Info › Recipe › Set Up….
        // Armed like first run (#3163), and never gated on `firstRunCompleted`.
        .sheet(isPresented: Binding(
            get: {
                firstRunSheetArmed
                    && appState.isBackendRunning
                    && projectSetUpIsDue(
                        requestedLibraryId: libraryManager.setUpRequestedLibraryId,
                        windowLibraryId: windowState.libraryId,
                        firstRunShowing: appWelcomeShowing
                    )
            },
            set: {
                if !$0 {
                    libraryManager.setUpRequestedLibraryId = nil
                    libraryManager.setUpRequestedStage = nil
                }
            }
        )) {
            // A stage asked for opens its page: Train a Model… opens Train, any other stage Ready (`SetupStep.opening`).
            FirstRunWindow(mode: .setUp, project: windowState.library,
                           initialStep: SetupStep.opening(requestedStage: libraryManager.setUpRequestedStage))
                .environment(appState)  // the window adds the project's services itself (`FirstRunWindow`)
        }
        // #4064: the supervised backend dropped AND auto-restart ran out — show a
        // MODAL Retry/Quit over the live main GUI (the toolbar popover stays for
        // the in-flight failure, but a mid-session drop that exhausted restarts
        // needs a blocking decision, not a quiet toolbar item). Retry reuses the
        // one `engineRetry` entry point; Quit is user-chosen terminate (only an
        // app-chosen terminate is banned, #3042). Never shown in the release/
        // embedded build's normal path — the spawn supervisor auto-restarts
        // transparently before this flag ever flips.
        .alert(
            "Fichero Server Couldn't Restart",
            isPresented: Binding(
                get: { appState.showBackendDropModal },
                set: { appState.showBackendDropModal = $0 }
            )
        ) {
            Button("Retry") {
                appState.showBackendDropModal = false
                Task { await engineRetry?() }
            }
            Button("Quit Fichero", role: .destructive) {
                appState.showBackendDropModal = false
                #if canImport(AppKit)
                NSApplication.shared.terminate(nil)
                #endif
            }
        } message: {
            Text("The Fichero server stopped and couldn't restart automatically. Retry to try again, or quit.")
        }
    }

    /// #4017b: VERIFIED loaded and empty, or a first launch (2026-10-10). Read by first run and setup.
    private var appWelcomeShowing: Bool {
        appWelcomeIsDue(
            requested: libraryManager.appSetUpRequested,
            isFrontWindow: libraryManager.currentLibraryId == windowState.libraryId,
            firstRunCompleted: featureManager.firstRunCompleted,
            libraryIsLoadedAndEmpty: windowLibraryIsLoadedAndEmpty
        )
    }

    private var windowLibraryIsLoadedAndEmpty: Bool {
        firstLaunchDue || libraryIsLoadedAndEmpty(
            isLoaded: libraryManager.loadedLibraryIds.contains(windowState.libraryId),
            rootCollections: windowState.library?.documentStore.collections ?? []
        )
    }

    var body: some View {
        BodyCount.tick("LibraryWindow")
        return libraryWindowSheets
        // React to currentLibraryId changes (from Finder open, etc.)
        // Safari model: switch current window to the new library
        .onChange(of: libraryManager.currentLibraryId) { _, newId in
            guard let id = newId,
                  libraryManager.getLibrary(id: id) != nil else { return }

            // Switch this window to the new library. Route through assignLibrary
            // so the scene's @SceneStorage("libraryWindow.libraryId") stays in
            // sync — otherwise a window that switched library via Finder open /
            // Open Recent would restore the STALE library on relaunch (#2273).
            guard windowState.libraryId != id else { return }
            assignLibrary(id: id)
            libraryWindowLogger.info("Switched to library: \(id)")
        }
        .onChange(of: windowState.libraryId) { _, _ in
            syncHostWindowMetadata()
        }
        .onChange(of: windowState.library?.url) { _, _ in
            syncHostWindowMetadata()
        }
        .onAppear {
            guard !hasInitialized else { return }
            hasInitialized = true
            LaunchProfile.milestone("LibraryWindow first onAppear")
            initializeWindow()
            syncHostWindowMetadata()
        }
        // Arm (never disarm) the first-run sheet ONE SETTLE BEAT after
        // backend-ready, so the sheet misses the NSToolbar's first-layout
        // window that ContentView's mount kicks off in the same cycle the
        // `isBackendRunning` flip renders (#3163 re-entrant double-insert
        // crash). `.task(id:)` also runs on appear, covering the Debug case
        // where the external engine is already up before this window exists.
        .task(id: appState.isBackendRunning) {
            guard appState.isBackendRunning, !firstRunSheetArmed else { return }
            try? await Task.sleep(for: .seconds(1))
            guard !Task.isCancelled else { return }
            firstLaunchDue = firstLaunchIsDue
            firstRunSheetArmed = true
        }
    }

}

private struct WindowAccessor: NSViewRepresentable {
    let onResolve: (NSWindow?) -> Void

    func makeNSView(context: Context) -> NSView {
        let view = NSView()
        DispatchQueue.main.async {
            onResolve(view.window)
        }
        return view
    }

    func updateNSView(_ nsView: NSView, context: Context) {
        DispatchQueue.main.async {
            onResolve(nsView.window)
        }
    }
}

#endif
