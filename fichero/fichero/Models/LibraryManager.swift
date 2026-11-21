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
    /// Why a paired guest has no library to address on its host, said in words with the buttons that fix it (#5965,
    /// `ios.project.problem-is-shown`). The iOS window draws it as `GuestLibraryProblemBar`; a library that loads clears it.
    var guestLibraryProblem: GuestLibraryProblem?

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
    /// Libraries opened while the engine was not ready: their grant, registry note and load are made when it is
    /// (`engine.launch.no-engine-call-before-ready`).
    @ObservationIgnored var openedBeforeReady: [@MainActor () -> Void] = []
    /// Saved library paths whose volume had not answered when restore went on without them (#7105). They stay in the
    /// saved list, and each opens (or is reported missing) when its answer arrives.
    var unansweredSavedLibraryPaths: [String] = []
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
    /// File ▸ Connect to Project… and the machine rows set this; the app's window shows the connect sheet.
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

    /// Set Up Fichero… from the key window `libraryId`: that window becomes the front one and shows the welcome (#5821).
    func requestAppSetUp(from libraryId: UUID) {
        currentLibraryId = libraryId
        appSetUpRequested = true
    }

    /// Inside Fichero: where a project lives when the person does not choose a place (section 7b
    /// screen 1, ruled 2026-10-05), beside the app's own Local project in the app's data folder
    /// (`~/Library/Application Support/Fichero`, or the container's, which the engine serves).
    var insideFicheroDirectory: URL? {
        globalLibrary?.url.deletingLastPathComponent().appendingPathComponent("Projects", isDirectory: true)
    }

    private init() {
        // Always load Global library on startup
        LaunchProfile.milestone("LibraryManager.shared init start")
        loadGlobalLibrary()
        LaunchProfile.milestone("LibraryManager.shared init done")
    }

    /// Load or create the Global library
    /// Global library is stored at ~/Library/Application Support/Fichero/global.fichero
    /// (the single canonical data dir, matching the engine's paths.server_state_dir;
    /// the legacy app.fichero.fichero/ location is migrated by the engine — #1526).
    private func loadGlobalLibrary() {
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

    private func hostAccessibleApplicationSupportDirectory() -> URL {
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

extension LibraryManager {
    /// Represents an open library with its associated resources
    /// Each library has one instance of each service, shared across all windows/tabs viewing this library
    @MainActor
    @Observable
    class LibraryReference: Identifiable {
        let id: UUID
        let url: URL
        /// Which backend this library talks to (#2866). Defaults to the local
        /// embedded engine; a remote library carries its own host so the app can
        /// hold several backends at once. Drives the clients' baseURL, the TLS
        /// pin, and the sidebar location badge.
        let host: BackendHost
        /// True for a library that dials its own paired Mac (`sharing.guest.library-pinned-to-its-host`, #6360, #2866):
        /// the app-wide host switch and an engine restart never repoint it, and it is always dialled over HTTPS.
        let pinnedToHost: Bool
        var displayName: String  // Display name for window title (e.g., "Untitled 2", "MyResearch")
        var document: FicheroDocument

        // Core services - one instance per library, shared across all tabs/windows
        let apiClient: APIClient
        let ficheroClient: FicheroClient  // Generated API client
        let documentStore: DocumentStore
        let savedSearchService: SavedSearchService  // Generated saved search service
        let bookmarkService: BookmarkService  // Generated bookmark service (#2755)
        let searchService: SearchService
        let conversationService: ConversationService  // Generated conversation service
        let chatService: ChatService  // Generated chat service
        let workflowStore: WorkflowStore
        let workflowService: WorkflowService  // Generated workflow service
        let workflowStreamService: WorkflowStreamService  // SSE streaming for workflow execution
        let importService: ImportService
        let documentService: DocumentService
        let storageService: StorageService
        // Renditions of a page (bbox program, 2026-08-20) — the reader's
        // rendition indicator reads this; nil environment hides it, so the
        // injection in LibraryServiceEnvironment is load-bearing.
        let renditionService: RenditionService
        let providerService: ProviderAPIService
        let modelService: ModelService
        let artifactService: ArtifactService
        /// The one segments call's only caller (`source.app.one-segment-store`,
        /// #4954). Declared here so `SegmentStore.shared(for:)` resolves the same
        /// instance for the change-stream registration and for the drawing paths.
        let segmentService: SegmentService
        /// Reading orders (Q5): the one reorder call every list makes, through `ReadingOrderStore`.
        let readingOrderService: ReadingOrderService
        let entityService: EntityService  // /api/entities + /api/claims (#728)
        let kgCurationService: KGCurationService
        let activityService: ActivityService
        let batchService: BatchService
        let automationService: AutomationAPIService
        let chainService: ChainService
        let researchService: ResearchService
        let noteService: NoteService
        let annotationService: AnnotationService
        let actionsService: ActionsService

        // Observable domain stores (#1851 / #1885) — wrap the transport wrappers
        // above. One per library, shared across that library's windows, so a
        // mutation in one window reaches every window's views through the shared
        // store. Lazy: built on first use. See
        // docs/contributor_manual/architecture/fichero/observable_data_layer.md.
        @ObservationIgnored lazy var entityStore: EntityStore = EntityStore(
            entityService: entityService,
            kgCurationService: kgCurationService,
            actions: actionsService,
            libraryPath: url.path
        )

        /// Per-library claim store (#1862) — wraps the same transport wrappers,
        /// owns the claim list for the current document/entity scope, and reacts
        /// to `claim.*` change events. Retires the `.ficheroClaim*`
        /// NotificationCenter bus.
        @ObservationIgnored lazy var claimStore: ClaimStore = ClaimStore(
            entityService: entityService,
            kgCurationService: kgCurationService,
            libraryPath: url.path
        )

        /// Per-library note store (#1882). Wraps `noteService`, owns the note
        /// list for the current scope, and reacts to `note.*` change events.
        @ObservationIgnored lazy var noteStore: NoteStore = NoteStore(noteService: noteService)

        /// Per-library annotation store (#1883). Wraps `annotationService`,
        /// owns the annotation list for the current scope, and reacts to
        /// `annotation.*` change events.
        @ObservationIgnored lazy var annotationStore: AnnotationStore =
            AnnotationStore(annotationService: annotationService)

        /// Per-library action store (#1905). Wraps `actionsService`, owns the
        /// action list + categories, and reacts to `action.*` change events.
        @ObservationIgnored lazy var actionStore: ActionStore = ActionStore(service: actionsService)

        /// Linked originals that moved, and Locate Originals (#5672). One per project, shared by its windows.
        @ObservationIgnored lazy var originalsStore = OriginalsStore(client: ficheroClient)

        /// Pages whose originals are in iCloud and not on this Mac, and Copy into the Project (#5669).
        @ObservationIgnored lazy var icloudStore = ICloudPagesStore(client: ficheroClient)

        /// Import from IIIF and a bound folder's Refresh (#5671).
        @ObservationIgnored lazy var iiifStore = IIIFImportStore(client: ficheroClient, folderImports: importService.folderImports)

        /// Whether this library's older results are being brought into the page model, and the
        /// report when they have been (#5222 part 3). One per library, shared by its windows.
        @ObservationIgnored lazy var conversionStatusStore = ConversionStatusStore(client: ficheroClient)

        /// Each topic's and recipe job's explanation, from the engine's one registry
        /// (`GET /api/topics`, #5471). Setup and the Inspector read their words here.
        @ObservationIgnored lazy var topicStore = TopicStore(client: ficheroClient)

        /// This project's setup: its answers and recipe, read and saved through ITS client, so
        /// every setup call names the project (#5477). First run, Set Up New Project… and Set Up…
        /// all use it.
        @ObservationIgnored lazy var recipeSetupStore = RecipeSetupStore(client: ficheroClient, topics: topicStore)

        /// This project's bake-off (#4951, Check on your pages): started in setup or the project
        /// Inspector, it runs as a job in Activity and is read back from here by both.
        @ObservationIgnored lazy var bakeoffStore = BakeoffStore(client: ficheroClient)
        /// The family this project's transcription text is drawn in (#5438), one per project.
        @ObservationIgnored lazy var transcriptionFontStore = TranscriptionFontStore(client: ficheroClient, undo: actionsService)
        /// The line finders' comparison for Find lines (#5660 item 7), kept apart from the readers'.
        @ObservationIgnored lazy var lineBakeoffStore = BakeoffStore(client: ficheroClient, step: BakeoffStore.lineStep)

        /// This project's model finder (#5611): the reader candidates the engine gathers, shown in the
        /// project's Inspector, Set Up… › Ready and Settings › AI; its online search is this project's
        /// `find-models` job, followed through `activityStore`.
        @ObservationIgnored lazy var modelFinderStore = ModelFinderStore(client: ficheroClient)

        /// This project's synced folders (#5480, #4952): setup's Index ties a folder here, and a
        /// folder's Inspector shows its state, intake and Untie from here.
        @ObservationIgnored lazy var syncFolderStore = SyncFolderStore(client: ficheroClient)

        /// What has been run on this project's documents (#5434): the document Inspector's
        /// "What has been run" section reads it from here.
        @ObservationIgnored lazy var runHistoryStore = RunHistoryStore(client: ficheroClient)

        /// Find the Documents' proposals waiting for a person (#5550): a folder's Inspector lists them
        /// with Accept, Reject and Accept All Above.
        @ObservationIgnored lazy var foundDocumentsStore = FoundDocumentsStore(client: ficheroClient)

        /// Where this project's pages' readers disagree (#5665): the Reader's lens and the Inspector read it.
        /// Read through `GET /api/documents/{page_id}/disagreement` on this project's client.
        @ObservationIgnored lazy var disagreementStore =
            ReadingDisagreementStore(source: ReadingDisagreementStore.engine(ficheroClient))

        /// This project's kept exports (#5485): setup's Kept exported screen keeps them, and the
        /// project's Inspector lists them with Write Now and Remove.
        @ObservationIgnored lazy var keptExportStore = KeptExportStore(client: ficheroClient)

        /// The models Fichero trained or fine-tuned, for this project's Models node (#5439).
        /// The engine's list (no card records a project), read through this library's client.
        @ObservationIgnored lazy var trainedModelsStore = TrainedModelsStore(client: ficheroClient)

        /// How many items each of this project's knowledge rows holds (#5413): the sidebar draws
        /// a row only when its count is above 0. Registered with `changeStream` below.
        @ObservationIgnored lazy var knowledgeRowCountsStore = KnowledgeRowCountsStore(client: ficheroClient)

        /// This project's Trash (#2077, #5243): the sidebar's Trash row opens it in the Library pane.
        /// Registered with `changeStream` below, so a delete or a Put Back anywhere shows here.
        @ObservationIgnored lazy var trashStore = TrashStore(client: ficheroClient)

        /// Per-library activity store (#2448). Wraps `activityService`, owns the
        /// Activity pane's run list, and signals `ActivityPaneView` to refresh on
        /// `workflow.*` SSE events (best-effort until the backend emits dedicated
        /// `activity.*` events).
        @ObservationIgnored lazy var activityStore: ActivityStore = ActivityStore(service: activityService, library: self)

        /// Per-library chain store (#3191). Wraps `chainService` so chain views
        /// observe store state instead of instantiating transports directly.
        @ObservationIgnored lazy var chainStore: ChainStore = ChainStore(chainService: chainService)

        /// Model-comparison store (#4335). The endpoint is app-wide (dev tier,
        /// no library scope), but the sidebar renders per-library, so each
        /// reference holds its own store instance — same pattern as the other
        /// lazy domain stores; the transport carries only the engine token.
        @ObservationIgnored lazy var modelComparisonStore: ModelComparisonStore = ModelComparisonStore()

        /// Per-library live workflow-execution store (#2546). Keyed by `threadId`,
        /// it is the shared home for live execution state feeding the Activity
        /// monitor: it subscribes-on-select to a running thread's SSE stream
        /// (reusing `WorkflowStreamService`) and reduces events via the shared
        /// `WorkflowExecution.apply(_:)`, so Activity shows live progress for ANY
        /// running workflow regardless of where it was started.
        @ObservationIgnored lazy var workflowExecutionStore: WorkflowExecutionStore = WorkflowExecutionStore(
            ficheroClient: ficheroClient,
            activityService: activityService
        )

        /// Per-library audit store (#2085). Reads the global "who changed what"
        /// action-registry log (`GET /api/actions/audit`) and undoes rows
        /// (`POST /api/actions/audit/{id}/undo`) through the generated client.
        @ObservationIgnored lazy var auditStore: AuditStore = AuditStore(client: ficheroClient)

        /// Per-library backup store (#2087). Lists / creates / restores / deletes
        /// point-in-time snapshots (`/api/storage/snapshots`) through the
        /// generated client.
        @ObservationIgnored lazy var backupStore: BackupStore = BackupStore(client: ficheroClient)

        /// Per-library research store (#1904). Wraps `researchService`, owns the
        /// per-project data (plans, tasks, checklists, sources, notes), and
        /// reacts to `research.*` change events.
        @ObservationIgnored lazy var researchStore: ResearchStore = ResearchStore(researchService: researchService)

        /// Per-library saved agent workspaces (#3533 / #3547). Owns the workspace
        /// list; save/list/delete route through `chatService`.
        @ObservationIgnored lazy var workspaceStore: WorkspaceStore = WorkspaceStore(chatService: chatService)

        /// Per-library workflow batch runs (#3536). Owns the batch list + the
        /// folder-fan-out create; routes through `batchService`.
        @ObservationIgnored lazy var batchStore: BatchStore = BatchStore(batchService: batchService)

        /// Per-library search store (#1903). Wraps `searchService`, owns the
        /// current result set and index stats, and invalidates stale results on
        /// `document.*` change events.
        @ObservationIgnored lazy var searchStore: SearchStore = SearchStore(searchService: searchService)

        /// Per-document artifact store (#1997). Wraps `artifactService`, owns the
        /// selected document's artifacts, and reacts to `artifact.*` change
        /// events. Built on the generic `ObservableDomainStore` substrate.
        @ObservationIgnored lazy var artifactStore: ArtifactStore = ArtifactStore(artifactService: artifactService)

        /// Per-document citation store (#1998). Wraps `entityService`, owns the
        /// selected document's inbound/outbound citations + usage rows, and
        /// reacts to `citation.*` change events.
        @ObservationIgnored lazy var citationStore: CitationStore = CitationStore(entityService: entityService)

        /// Per-document reference store (#1999). Wraps `entityService`, owns the
        /// selected document's extracted bibliography, and reacts to
        /// `reference.*` change events.
        @ObservationIgnored lazy var referenceStore: ReferenceStore = ReferenceStore(entityService: entityService)

        /// Per-document interpretation store (#2009). Wraps `entityService`, owns
        /// the selected document's hermeneutic interpretations, and reacts to
        /// `interpretation.*` change events (#2008).
        @ObservationIgnored lazy var interpretationStore: InterpretationStore =
            InterpretationStore(entityService: entityService)

        /// Per-library canvas layout store (#2293 / #3082) — ONE instance shared
        /// across this library's windows and both the 2D and future 3D renderers,
        /// so moving an item in one window moves it in the others. Scope-keyed by
        /// folder id; reacts to `canvas.*` change events for cross-device sync.
        @ObservationIgnored lazy var canvasLayoutStore: CanvasLayoutStore = CanvasLayoutStore(client: ficheroClient)

        /// Per-library canvas item store (#2294 / #3082) — sibling to
        /// `canvasLayoutStore` owning the standalone item CONTENT. Shared instance,
        /// scope-keyed, on the `canvas` change domain.
        @ObservationIgnored lazy var canvasItemStore: CanvasItemStore = CanvasItemStore(client: ficheroClient)

        /// One SSE change-stream per library (#1863), fanning events to the
        /// stores above. `start()` is idempotent — each window kicks it from
        /// its `.task`; only the first connects.
        @ObservationIgnored lazy var changeStream: LibraryChangeStream = {
            let stream = LibraryChangeStream(
                baseURLProvider: { self.apiClient.baseURL },
                libraryPath: self.url.path,
                transport: FicheroClientChangeStreamTransport(client: self.ficheroClient),
                // A restarted engine has forgotten this open library (#5468): register it again,
                // through the same call an open makes, before the stream reconnects.
                beforeReconnect: { [weak self] in
                    guard let self else { return }
                    await KnownLibraryRegistryStore.shared.noteReconnected(url: self.url, displayName: self.displayName)
                }
            )
            stream.register(self.documentStore)
            stream.register(self.entityStore)
            stream.register(self.claimStore)
            stream.register(self.noteStore)
            stream.register(self.annotationStore)
            stream.register(self.actionStore)
            stream.register(self.activityStore)
            stream.register(self.researchStore)
            stream.register(self.searchStore)
            stream.register(self.workflowStore)
            stream.register(self.artifactStore)
            // Same key the PDF/image OCR-geometry loaders resolve via
            // `ArtifactEntityStore.shared(for: artifactService)` from their
            // own `@Environment(ArtifactService.self)` — this IS that
            // instance, so no new plumbing reaches the loaders (#4890).
            stream.register(ArtifactEntityStore.shared(for: self.artifactService))
            // The same arrangement one behaviour later: the segments seam's store,
            // keyed on the service the loaders resolve it from
            // (`source.app.segment-events-patch-in-place`, #4954). Without this
            // registration the store's `apply`/`resync` exist and never run.
            let segmentStore = SegmentStore.shared(for: self.segmentService)
            let artifactEntities = ArtifactEntityStore.shared(for: self.artifactService)
            segmentStore.artifactRevision = { artifactEntities.revision(for: $0) }
            stream.register(segmentStore)
            // The teacher-line check's flags (#5446), keyed on the same service the lists resolve it from.
            stream.register(FlaggedLineStore.shared(for: self.segmentService))
            stream.register(self.citationStore)
            stream.register(self.referenceStore)
            stream.register(self.interpretationStore)
            stream.register(self.knowledgeRowCountsStore)
            stream.register(self.trashStore)
            stream.register(self.canvasLayoutStore)
            stream.register(self.canvasItemStore)
            // A finished model download (`model.installed`, #5583) reads setup's Start plan again.
            stream.register(self.recipeSetupStore)
            // The folder menu's steps to run again (#6170), read once at open, not when the menu shows.
            Task { await self.recipeSetupStore.loadRedoSteps() }
            // Remote hosts: the dedicated /changes/stream can drop over the
            // tailnet (#2479), so mutations also ride the ACL-scoped activity
            // stream (#3159). Bridge those folded change frames into the same
            // fan-out. Local hosts keep the dedicated stream as the sole source,
            // so leave the router nil there to avoid double-applying (#3159 emits
            // the folded frames unconditionally, on local as well as remote).
            if !self.host.isLocal {
                // The host turned Sharing off: say so once and close this project (#5731).
                stream.onSharingStopped = { [weak self] in
                    guard let self else { return }
                    LibraryManager.shared.hostStoppedSharing(libraryId: self.id, hostName: self.host.url.host ?? "")
                }
                self.activityStore.changeRouter = { [weak stream] event in
                    stream?.ingest(event)
                }
            }
            return stream
        }()

        /// Whether this library currently holds its security-scoped resource.
        ///
        /// Guarded by a lock rather than `nonisolated(unsafe)`, which the
        /// compiler reports as having NO EFFECT here: it documented intent and
        /// enforced nothing, while two `nonisolated` methods read-modify-wrote
        /// it. A lost update there doesn't crash — it silently loses file
        /// access, or holds a scope forever (#4216).
        ///
        /// `deinit` genuinely runs off the main actor at an unpredictable time:
        /// SwiftUI holds strong references outside `openLibraries` —
        /// `SidebarView.libraryToShare` is `@State`, and `ShareLibrarySheet`,
        /// `SidebarSectionHeader`, `LibraryWorkspaceRoot` and
        /// `LibrarySharingBadge` each take `let library: LibraryReference` — so
        /// a reference can outlive `closeLibrary` and be released by whichever
        /// thread drops it last.
        ///
        /// The methods therefore stay `nonisolated`. `@MainActor` is NOT the
        /// alternative: a `deinit` on a `@MainActor` class cannot call an
        /// isolated method and cannot await, so it fails to compile — and the
        /// workaround that invites, `Task { @MainActor in … }` inside `deinit`,
        /// CAPTURES `self` DURING DEALLOCATION, which is a use-after-free and
        /// far worse than the race it would be fixing. Don't.
        ///
        /// Retiring `deinit`'s stop entirely would close the hole instead of
        /// guarding it (#4219) — blocked today because at least one path
        /// (#4218) drops a library without stopping its scope, so `deinit` is
        /// currently load-bearing.
        private let securityScopeState = OSAllocatedUnfairLock(initialState: false)

        /// Test seam: the flag's value, read through the lock (#4216).
        nonisolated var isAccessingSecurityScope: Bool {
            securityScopeState.withLock { $0 }
        }

        /// Where this library's engine lives — local embedded engine vs a named
        /// remote device/host. Drives the sidebar local-vs-remote badge (#2574).
        /// Reflects the live app-global host today; once libraries are pinned to
        /// a SPECIFIC remote host (#2866 follow-up) this reads `host` instead —
        /// the seam is `host.isLocal`.
        var locationDescriptor: LibraryLocationDescriptor {
            LibraryLocationDescriptor.forHost(host)
        }

        @MainActor
        init(
            url: URL,
            document: FicheroDocument,
            displayName: String,
            id: UUID? = nil,
            host: BackendHost = .appDefault,
            pinnedToHost: Bool = false,
            apiClient: APIClient? = nil,
            documentStore: DocumentStore? = nil,
            searchService: SearchService? = nil,
            workflowStore: WorkflowStore? = nil,
            importService: ImportService? = nil,
            storageService: StorageService? = nil,
            providerService: ProviderAPIService? = nil,
            modelService: ModelService? = nil,
            startAccessing: Bool = false,
            session: URLSession? = nil
        ) {
            self.id = id ?? UUID()
            self.url = url
            self.host = host
            self.pinnedToHost = pinnedToHost
            // The always-there project has no name, whatever name reached here (a saved "Local").
            self.displayName = AlwaysThereProject.displayName(forPath: url.path, given: displayName)
            self.document = document

            // Persist this backend's SPKI pin so the pinned session validates
            // its cert (#2866). No-op for the local engine (no pin) and for
            // hosts already pinned.
            host.persistPinIfNeeded()

            // Reuse existing instances or create new ones. A new client targets
            // THIS library's backend host, not the global one.
            // `session` is a TEST seam: a hosted-view test serves this library's EVERY client from a
            // recorded engine (a URLProtocol on the session), so the views are tested in the window's own
            // environment and not with dependencies of their own (2026-09-28). HTTPS, because only an
            // HTTPS transport honours an injected session. Production passes nil.
            if let existingClient = apiClient {
                self.apiClient = existingClient
            } else if let session {
                self.apiClient = APIClient(client: FicheroClient(baseURL: host.url, libraryPath: url.path, session: session))
            } else {
                self.apiClient = APIClient(baseURL: host.url)
                if pinnedToHost { self.apiClient.reconfigure(baseURL: host.url, transportMode: .https) }
            }

            // Set the library path on the API client immediately
            // This ensures all services created below have access to the path
            self.apiClient.currentLibraryPath = url.path

            // Create the generated API client (shares same library path), bound
            // to this library's backend host. Pass `transportMode` so an EMBEDDED
            // engine is dialed over its UDS socket, not TCP https://127.0.0.1:8765
            // (which nothing binds when embedded → errno 61). Mirrors APIClient's
            // inner client and AppState.ficheroClient; without it every generated
            // service on this client (WorkflowStore's list_workflows was the
            // reported symptom) fails "Could not connect to the server".
            self.ficheroClient = session.map { FicheroClient(baseURL: host.url, libraryPath: url.path, session: $0) }
                ?? FicheroClient(
                    baseURL: host.url,
                    libraryPath: url.path,
                    transportMode: pinnedToHost ? .https : EngineConfig.transportMode
                )

            // Initialize all services with the library's APIClient
            self.documentStore = documentStore ?? DocumentStore(apiClient: self.apiClient)
            self.savedSearchService = SavedSearchService(ficheroClient: self.ficheroClient)
            self.bookmarkService = BookmarkService(ficheroClient: self.ficheroClient)
            self.searchService = searchService ?? SearchService(ficheroClient: self.ficheroClient)
            self.conversationService = ConversationService(ficheroClient: self.ficheroClient)
            self.chatService = ChatService(ficheroClient: self.ficheroClient)
            self.workflowStore = workflowStore ?? WorkflowStore(ficheroClient: self.ficheroClient)
            self.workflowService = WorkflowService(ficheroClient: self.ficheroClient)
            self.workflowStreamService = WorkflowStreamService(ficheroClient: self.ficheroClient)
            self.importService = importService ?? ImportService(ficheroClient: self.ficheroClient)

            #if os(macOS)
            // iOS uses document-picker grants; only the macOS sandbox needs to
            // hand a newly minted bookmark to an already-running embedded engine.
            FolderAccessManager.shared.engineAccessService =
                SandboxAccessService(ficheroClient: self.ficheroClient)
            #endif
            self.documentService = DocumentService(ficheroClient: self.ficheroClient)
            self.storageService = storageService ?? StorageService(ficheroClient: self.ficheroClient)
            self.renditionService = RenditionService(ficheroClient: self.ficheroClient)
            self.providerService = providerService ?? ProviderAPIService(ficheroClient: self.ficheroClient)
            self.modelService = modelService ?? ModelService(ficheroClient: self.ficheroClient)
            self.artifactService = ArtifactService(ficheroClient: self.ficheroClient)
            self.segmentService = SegmentService(ficheroClient: self.ficheroClient)
            self.readingOrderService = ReadingOrderService(ficheroClient: self.ficheroClient)
            self.entityService = EntityService(ficheroClient: self.ficheroClient)
            self.kgCurationService = KGCurationService(ficheroClient: self.ficheroClient)
            self.activityService = ActivityService(ficheroClient: self.ficheroClient)
            self.batchService = BatchService(ficheroClient: self.ficheroClient)
            self.automationService = AutomationAPIService(ficheroClient: self.ficheroClient)
            self.chainService = ChainService(apiClient: self.apiClient)
            self.researchService = ResearchService(ficheroClient: self.ficheroClient)
            self.noteService = NoteService(ficheroClient: self.ficheroClient)
            self.annotationService = AnnotationService(ficheroClient: self.ficheroClient)
            self.actionsService = ActionsService(client: self.ficheroClient)

            // Start accessing security-scoped resource if requested
            if startAccessing {
                self.startAccessingSecurityScope()
            }
        }

        /// Start accessing the security-scoped resource.
        ///
        /// Check-and-set happen inside ONE `withLock`: as two separate steps a
        /// concurrent start could double-acquire, and macOS reference-counts
        /// these — the extra acquire is never released (#4216).
        nonisolated func startAccessingSecurityScope() {
            securityScopeState.withLock { isAccessing in
                guard !isAccessing else { return }
                if url.startAccessingSecurityScopedResource() {
                    isAccessing = true
                }
            }
        }

        /// Stop accessing the security-scoped resource. Same atomicity argument
        /// inverted: two racing stops could each pass the guard and release a
        /// scope held once, dropping file access the app still needs.
        nonisolated func stopAccessingSecurityScope() {
            securityScopeState.withLock { isAccessing in
                guard isAccessing else { return }
                url.stopAccessingSecurityScopedResource()
                isAccessing = false
            }
        }

        deinit {
            stopAccessingSecurityScope()
        }

        /// The engine's endpoint read again from `EngineConfig` (its host and its socket path), for a library whose engine
        /// restarted: the clients built at the first connect keep dialling what they were given
        /// (`activity.reconnects-after-engine-restart`).
        func reresolveEndpoint() {
            let (baseURL, transport) = currentEndpoint
            ficheroClient.reconfigure(baseURL: baseURL, transportMode: transport)
            apiClient.reconfigure(baseURL: baseURL, transportMode: transport)
        }

        func reconfigureBackendHost() {
            // A library follows the Settings engine-host switch unless it is pinned to its own host.
            let (baseURL, transport) = currentEndpoint
            ficheroClient.reconfigure(baseURL: baseURL, transportMode: transport)
            // Also rebind the legacy APIClient's separate FicheroClient (#2349):
            // DocumentStore + ChainService are built on `apiClient`, not the shared
            // `ficheroClient`, so without this they kept the old (localhost) host
            // after pairing while every generated service had already rebound.
            apiClient.reconfigure(baseURL: baseURL, transportMode: transport)
            storageService.clearAll()
        }
    }
<<<<<<< HEAD
=======

    private init() {
        // Always load Global library on startup
        LaunchProfile.milestone("LibraryManager.shared init start")
        loadGlobalLibrary()
        LaunchProfile.milestone("LibraryManager.shared init done")
    }

    /// Load or create the Global library
    /// Global library is stored at ~/Library/Application Support/Fichero/global.fichero
    /// (the single canonical data dir, matching the engine's paths.server_state_dir;
    /// the legacy app.fichero.fichero/ location is migrated by the engine — #1526).
    private func loadGlobalLibrary() {
        // Under XCUITest the harness redirects Application Support to a
        // disposable temp dir (#1230) so smoke tests never touch the real
        // global.fichero. Outside UI tests this is the standard location.
        let appSupport = uiTestSupportDirectory()
            ?? hostAccessibleApplicationSupportDirectory()
        let ownURL = appSupport
            .appendingPathComponent("Fichero")
            .appendingPathComponent("global.fichero")
        // A device whose engine is another Mac builds the slot from the paired project, before any view mounts; with
        // none paired there is no reference until the Mac names one (`ios.project.never-its-own-path`, #6754).
        guard let globalURL = AlwaysThereProject.launchURL(
            ownURL: ownURL,
            requiresExternalEngine: EngineConfig.requiresExternalBackendConnection,
            pairedLibraryPath: RemoteAccessConfig.pairedLibraryPath
        ) else {
            libraryManagerLogger.info("Paired with no project: no project reference until the Mac names one")
            return
        }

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
            // No name in the UI for this device's own package (ruled 2026-10-10,
            // `sidebar.top-section-is-the-always-there-project`); a paired Mac's project keeps its name.
            displayName: AlwaysThereProject.displayName(
                forPath: globalURL.path, given: globalURL.deletingPathExtension().lastPathComponent),
            id: Self.globalLibraryId,
            startAccessing: false  // No security-scoped access: the app support folder, or a path on the paired Mac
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

    private func hostAccessibleApplicationSupportDirectory() -> URL {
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
>>>>>>> 685b1a775c (fix(app): a paired phone's first project reference is the Mac's project (#6754))
}

enum LibraryError: Error {
    case libraryNotFound
    case saveFailed
    case loadFailed
}
