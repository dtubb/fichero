import FicheroAPIClient
import Observation
import os
import OSLog
import SwiftUI

let libraryManagerLogger = Logger(subsystem: "app.fichero.fichero", category: "LibraryManager")

/// Manages multiple open .fichero libraries
/// Allows multiple windows and tabs to reference the same library instance
@MainActor
@Observable
class LibraryManager {
    static let shared = LibraryManager()

    /// Fixed UUID for the Global library (cross-library searches, chats, workflows)
    nonisolated static let globalLibraryId = UUID(uuidString: "00000000-0000-0000-0000-000000000001")!

    /// All currently open libraries (Global is always last)
    var openLibraries: [LibraryReference] = []

    /// The currently active library (used for new tabs/windows)
    var currentLibraryId: UUID?
    /// Why a paired guest has no library to address on its host (the host serves none for it), said in words (#5965).
    var guestLibraryProblem: String?

    /// Cross-window "Open in New Tab / New Window" intent (#1685). Set just
    /// before `openWindow(id: "main")`; the destination LibraryView consumes
    /// and clears it once its documents load, so the freshly opened window
    /// focuses the requested document. Reuses the Safari new-window path —
    /// no parallel tab system.
    var pendingOpenDocumentId: String?

    /// Cross-window library handoff queue for open-in-new-window flows. The
    /// caller appends one library id per `openWindow(id: "main")`; each new
    /// destination scene consumes the oldest pending id during initialization
    /// so batched opens don't clobber one another.
    var pendingWindowLibraryIds: [UUID] = []

    /// Counter for unsaved library numbering (Untitled, Untitled 2, Untitled 3, etc.)
    var untitledCounter: Int = 1

    /// Library data loads are deferred until the backend is confirmed running.
    /// FicheroApp restores libraries before EmbeddedBackendService finishes its
    /// startup probe; firing document/workflow/search requests during that
    /// window creates noisy Network.framework path-check errors on launch (#1163).
    var backendIsReady = false
    var loadedLibraryIds: Set<UUID> = []
    var loadingLibraryIds: Set<UUID> = []
    /// The order the open libraries load at launch, the front one first (`LibraryOpeningProgress`, #6430).
    var launchOpenOrder: [UUID] = []

    /// Failed-load retry counter per library (`scheduleLoadRetry`). A load
    /// left "unloaded for retry" (#3986-B) previously had no retryer — the
    /// library only opened on the user's second attempt (2026-08-12).
    var libraryLoadRetryAttempts: [UUID: Int] = [:]

    /// Security-scoped libraries whose sandbox grant is still in flight (#3986-A).
    /// A user-picked package on the MAS/sandbox build must NOT be loaded until its
    /// grant's network round-trip completes — otherwise the restore / backend-ready
    /// path races the grant and the engine reads the package before it has access
    /// (#3773). `loadAndRegister` adds the id when it issues the grant and the
    /// grant's own engineWork removes it, so only that path fires the first load.
    /// Non-sandbox builds and temporary/remote/global libraries never enter this
    /// set (their grant is a no-op) and so are never deferred.
    var libraryIdsAwaitingGrant: Set<UUID> = []

    /// Bumped each time a library's data finishes loading. SidebarView observes
    /// this via @State to trigger rebuildCaches() — ensures the sidebar
    /// populates on iPhone even when its .task fires before loadCollections() (#2472).
    var librariesLoadVersion: Int = 0

    /// The alert after a host stopped sharing a library this Mac had open (#5731), or a shared library that would not open
    /// (Step 8.8): the app's root shows it, and closing it clears it.
    var sharingFailure: FailureAlertPrompt?
    /// Shared projects whose host turned Sharing off: greyed in the sidebar until Forgotten (#5739).
    /// Kept across a relaunch by `HostGoneRowStore`.
    var hostGoneRows: [HostGoneRow] = HostGoneRowStore.load() {
        didSet { HostGoneRowStore.save(hostGoneRows) }
    }

    /// The Macs this device has paired with (`sharing.guest.machines-group`, #6360); kept by `PairedMachineStore`.
    var pairedMachines: [PairedMachine] = PairedMachineStore.load()
    /// Shared Libraries rows whose host answered and no longer lists the library (`SharedRowAvailability.key`); asked again at
    /// launch and focus, never kept across a relaunch. `hostRowsLastAsked` is the throttle.
    var greyedSharedRows: Set<String> = []
    @ObservationIgnored var hostRowsLastAsked: [String: Date] = [:]
    /// What each paired Mac's last answer said, for the connection popover's rows (#6434): answered, or did not.
    var hostStates: [String: ConnectionRows.State] = [:]
    var hostLastAnswered: [String: Date] = [:]
    /// Per paired Mac, the libraries it has open now, once it has answered (#6556): its sidebar section lists only those.
    var hostOpenLibraries: [String: Set<String>] = [:]
    /// File ▸ Connect to Library… and the machine rows set this; the app's window shows the connect sheet.
    var connectToLibraryRequested = false
    /// Set by the app's window: opens a shared library by switching to its host (`SharedLibraryOpener`).
    var openSharedLibrary: (@MainActor (PairedMachine, String) async -> Void)?

    /// The project `createProject(at:)` made last. The sidebar selects its row when this changes
    /// (`create.project.appears-and-is-selected`, #5430).
    var createdProjectId: UUID?

    /// The project whose setup (`FirstRunWindow(mode: .setUp)`) is asked for: by File › Set Up
    /// Project…, or by an empty project's Set Up… (#5421). The window showing that project
    /// presents setup and clears this when it closes. Never gated on
    /// `FeatureManager.firstRunCompleted`, which governs only the app's first launch.
    var setUpRequestedLibraryId: UUID?
    /// The Set Up stage that request is for (`SetupStages`), or nil for setup as it opens (#5670).
    var setUpRequestedStage: String?

    /// File › Set Up New Project… was chosen with no window to show it (#4530): the window that
    /// opens next presents setup from Your project, and clears this.
    var newProjectSetUpRequested = false

    /// The first launch's Set Up a New Project… was chosen (#5828): once the welcome sheet has closed, the front
    /// window presents the new project's own Set Up in place, and clears this.
    var newProjectSetUpAfterWelcome = false

    /// Fichero › Set Up Fichero… was chosen: the front window shows the app's welcome again (`appWelcomeIsDue`).
    var appSetUpRequested = false

    private init() {
        // Always load Global library on startup
        LaunchProfile.milestone("LibraryManager.shared init start")
        loadGlobalLibrary()
        LaunchProfile.milestone("LibraryManager.shared init done")
    }

}

enum LibraryError: Error {
    case libraryNotFound
    case saveFailed
    case loadFailed
}
