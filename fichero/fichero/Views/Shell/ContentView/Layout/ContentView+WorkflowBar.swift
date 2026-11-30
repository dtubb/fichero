import OSLog
import SwiftUI

private let barLogger = Logger(
    subsystem: "app.fichero.fichero",
    category: "WorkflowBar"
)

// Hosting for the capability bar (2026-08-28). Kept in its own file, and as
// ONE small property, because the layout files it attaches to already carry
// chained-modifier lists split three ways to stay inside the Swift
// type-checker's budget — see ContentView+RootLayout.
extension ContentView {

    /// Whether Source shows a page (one document that is not a folder): the only content the Markup tools act on
    /// (`affordances.toolbar.markup-only-on-a-page`). Resolves the shown document (the one the Preview head names) with
    /// two linear scans, so `detailColumn` reads it once per pass and hands the value to the inset and, through
    /// `markupPageShown`, to the toolbar.
    var sourceShowsPage: Bool {
        let shown = CanvasDocumentPolicy.documentForCanvas(
            selectedDocumentIds: browserSelection,
            documents: selectedDocuments,
            detailDocument: detailDocument,
            inspectorDocument: inspectorDocument
        ) ?? detailDocument
        return ToolbarFollowsContent.sourceShowsPage(
            selectionCount: browserSelection.count, shownIsFolder: shown.map { $0.docType == .folder })
    }

    /// The bar, or nothing when it is switched off. Attached as a top safe-area
    /// inset on the detail column so it spans the content and NOT the sidebar
    /// or inspector: it acts on the content selection, and a window-wide row
    /// would claim a scope it does not have.
    /// The window-level annotation bar (Daniel, 2026-08-30): same detail-
    /// column scope as the workflow bar, directly under the toolbar.
    @ViewBuilder
    func annotationBarInset(sourceShowsPage: Bool) -> some View {
        if ToolbarFollowsContent.markupBarShown(chosen: showAnnotationBar, sourceShowsPage: sourceShowsPage) {
            AnnotationBar(
                showsLabels: showWorkflowBarLabels,
                onSetLabels: { showWorkflowBarLabels = $0 },
                segmentVerbs: previewChrome.segmentVerbs
            )
            .background { ToolbarTextModeSync(showsLabels: $showWorkflowBarLabels) }
        }
    }

    @ViewBuilder
    var workflowBarInset: some View {
        if showWorkflowBar {
            WorkflowBar(
                workflows: workflowStore.workflows,
                target: workflowBarTarget,
                folders: workflowStore.folderPresentation,
                modelChoices: workflowBarModelChoices,
                showsLabels: showWorkflowBarLabels,
                // The bar's own right-click writes the SAME flag the window
                // toolbar's text mode does (Daniel, 2026-09-02) — the
                // representable below carries it back to the NSToolbar.
                onSetLabels: { showWorkflowBarLabels = $0 },
                staged: $stagedWorkflowChain,
                // ▶ runs now when idle, or — with a run already active —
                // launches this composition to run CONCURRENTLY (Daniel,
                // 2026-09-07: "it can run in parallel").
                onRunChain: { launchStagedChain() },
                onStopChain: { Task { await stopStagedChain() } },
                // The rail shows the inline spinner + Stop + chips ONLY while the
                // bar's own chain is the attached running one. After "New"
                // detaches it, the bar is a fresh composition, so ▶ returns and
                // that run's status moves to the compact "N running" row.
                isRunning: isRunningStagedChain && !barChainDetached,
                runningStepIndex: runningStagedStepIndex,
                onOpenStep: { openStagedStepResult($0) },
                chainCost: stagedChainCost,
                chainActualCost: stagedChainActualCost,
                tools: Array(workflowStore.toolRegistry.values),
                // ⓘ goes to the node editor — the existing .workflow content
                // mode, not a new surface: graph, steps, prompt preview.
                onInspectWorkflow: { viewMode = .workflow($0) },
                targetDetail: workflowBarTargetDetail,
                userContext: $workflowUserContext,
                scopeOptions: workflowBarScopeOptions,
                onSelectScope: { selectWorkflowScope($0) },
                onRunCompare: { runs, groupId in
                    Task { await runModelCompare(runs: runs, groupId: groupId) }
                },
                compareProgress: chromeUX.compareRunProgress,
                compareCostCeiling: chromeUX.stagedCompareCostCeiling,
                // The sentence names the model a run would REALLY use
                // (Daniel, 2026-08-31: "rather than say default model,
                // actually use the model name").
                defaultModelName: selectionPrefersVisionModel
                    ? cachedAIDefaults.visionMediumModel
                    : cachedAIDefaults.mediumModel,
                prefersVisionModel: selectionPrefersVisionModel,
                // Both tiers, so the bar can pick one PER STEP from what that
                // step's tool needs (Daniel, 2026-09-01: every step of a chain
                // had inherited the selection's vision default, and Translate
                // cannot run on an OCR pass).
                textTierDefault: workflowBarTextTierDefault,
                visionTierDefault: workflowBarVisionTierDefault,
                // Launch a run, then compose the next — several run at once
                // (Daniel, 2026-09-07). The registry counts the concurrent
                // detached runs; "New" detaches the bar's own running chain.
                runningCount: workflowRunRegistry.count,
                runningTitle: workflowRunRegistry.latestTitle,
                onNewRun: { startNewChainComposition() },
                onOpenActivity: {
                    openWindow(id: ActivityWindowSelectionState.monitorWindowID)
                }
            )
            // On BOTH bars: labels follow the toolbar when only one is shown.
            .background { ToolbarTextModeSync(showsLabels: $showWorkflowBarLabels) }
            .task(id: chainCostKey) { await refreshChainCostCeiling() }
            // Warm the folder subject's children so the "Everything inside" row
            // can state an accurate count (Daniel, 2026-09-06).
            .task(id: workflowBarFolderSubject?.id) { await prefetchFolderScopeChildren() }
            // Persist/restore keyed on the chain's STRUCTURE — steps, order,
            // pins — never run-state churn. See ContentView+WorkflowChainEngine.
            .task(id: WorkflowBarChainPersistence.structureKey(for: stagedWorkflowChain)) {
                await syncStagedChainWithEngine()
            }
            .task {
                // Warm the provider cache from the BAR's lifecycle, not the
                // pin menu's: AppKit snapshots a menu at open, so a list
                // loaded by the menu itself always renders one open stale
                // (the same lesson the library's run menu learned on
                // 2026-08-24). The pin list is every configured model now,
                // so this fetch is what makes it more than the tiers.
                let chatService = libraryManager
                    .getLibrary(id: windowState.libraryId)?
                    .chatService
                    ?? libraryManager.globalLibrary?.chatService
                await WorkflowRunProviderCache.shared.ensureLoaded(
                    chatService: chatService
                )
            }
            .task(id: appState.isBackendRunning) {
                // Refresh when the bar appears rather than at launch: the menu
                // is only consulted here, and a stale tier would offer a model
                // the user has since changed.
                //
                // Bounded retry, not one `try?` (review, 2026-08-29): the
                // first attempt fires when a scene restores with the bar
                // already on, which loses a race with the engine coming up —
                // the model chip already learned this the hard way, and one
                // lost race here left the per-step pin menu EMPTY forever.
                // Keyed on readiness: the engine is not called before it is up, and the task runs again when it is.
                guard appState.isBackendRunning else { return }
                for attempt in 0..<6 {
                    if let loaded = try? await appState.fetchAIDefaults() {
                        cachedAIDefaults = loaded
                        return
                    }
                    try? await Task.sleep(for: .seconds(Double(attempt + 1)))
                }
            }
        }
    }

    /// Run a DETACHED staged chain client-side, one step after another on the same selection.
    ///
    /// The engine owns the bar's own chain (`runStagedChainViaEngine`). This loop remains only for the concurrent
    /// detached runs (`launchDetachedRun`), which the engine's single persisted "Workflow Bar" chain cannot carry; it
    /// is to go (`activity.run.one-way-to-run`, #4949).
    ///
    /// Sequential, not fire-and-forget: step two should read what step one
    /// wrote (transcribe then clean up then catalogue), so each awaits the
    /// one before it. The chain is NOT cleared on completion — a run you can
    /// repeat on the next folder is the point of having assembled it.
    ///
    /// A DETACHED run (`attached: false`) supplies its own frozen `steps`,
    /// `scope` and `userContext` — a run launched to run CONCURRENTLY alongside
    /// others (Daniel, 2026-09-07: "it can run in parallel") — and tracks purely
    /// through Activity, never touching the bar's chips, its `isRunningStagedChain`
    /// lock, or its cost/scope state, because the rail now holds a different
    /// composition and other detached runs may be executing at the same time.
    /// The attached case (all-nil, `attached: true`) is the bar's own chain and
    /// behaves exactly as before.
    @MainActor
    func runStagedChainClientSide(
        steps: [StagedWorkflowStep]? = nil,
        scope scopeOverride: WorkflowBarPolicy.RunScope? = nil,
        userContext: String? = nil,
        attached: Bool = true
    ) async {
        let chainSteps = steps ?? stagedWorkflowChain
        // The `isRunningStagedChain` lock guards only the bar's OWN chain: it is
        // one flag and cannot represent several concurrent detached runs, so a
        // detached run neither checks nor sets it.
        if attached {
            guard !chainSteps.isEmpty, !isRunningStagedChain else { return }
            isRunningStagedChain = true
            // A plain run supersedes whatever the last compare showed — stale
            // per-model capsules under a fresh chain run would claim runs this
            // press never made.
            chromeUX.compareRunProgress = []
        } else {
            guard !chainSteps.isEmpty else { return }
        }
        defer {
            if attached {
                isRunningStagedChain = false
                runningStagedStepIndex = nil
            }
        }
        let runContext = userContext ?? workflowUserContext

        // Freeze the SCOPE once. Selection can move while a long chain runs,
        // and step four landing on documents the user picked mid-run is the
        // kind of surprise a paid job must never spring. The scope, not just
        // ids: an artifact scope also carries the type/step hint every step
        // of this run must keep honoring. A detached run's scope was already
        // frozen at ▶-press and rides in as `scopeOverride`.
        let scope = scopeOverride ?? workflowBarRunScope
        guard let targets = await frozenChainTargets(for: scope) else { return }
        var artifactTypeHint: String?
        var artifactStepNameHint: String?
        if case .artifact(_, _, _, _, let artifactType, let stepName) = scope {
            artifactTypeHint = artifactType
            artifactStepNameHint = stepName
        }
        // "This folder" runs on the folder itself, not its files — frozen with
        // the scope so it cannot drift as the selection wanders mid-chain.
        let expandFolders = WorkflowBarPolicy.expandFolders(
            for: scope, folderSubjectId: workflowBarSelectionSnapshot.folderSubjectId
        )
        // What "see what it produced" opens later, however the live selection
        // wanders during the run. Only the attached run drives the bar's "open
        // result" — a detached run's output is opened from Activity.
        if attached {
            lastChainRunTargets = targets
        }

        // Every step starts pending again, so a re-run does not show last
        // time's greens while this time's work is still ahead. Only for an
        // ATTACHED run: a detached run's steps are not in the bar (which now
        // holds a fresh composition), so this must not reset those chips.
        if attached {
            for index in stagedWorkflowChain.indices {
                stagedWorkflowChain[index].state = .pending
            }
        }

        // All chip-state writes go through the step's ID, not its index
        // (review, 2026-08-29): chips stay removable and draggable while a
        // chain runs, so a captured index can drift onto a DIFFERENT step —
        // painting the wrong chip green, or writing past the end. For a
        // detached run the id is not in the bar, so every write no-ops and the
        // run is followed through Activity alone — exactly the intent.
        func update(_ stepId: UUID, _ mutate: (inout StagedWorkflowStep) -> Void) {
            if let liveIndex = stagedWorkflowChain.firstIndex(where: { $0.id == stepId }) {
                mutate(&stagedWorkflowChain[liveIndex])
            }
        }

        for step in chainSteps {
            // A Stop press cancels this driver Task (stopStagedChain) — halt
            // before starting the next paid step rather than pressing on.
            if Task.isCancelled { break }
            // The rail's running-index highlight is the attached run's; a
            // detached run has no chips to point at.
            if attached {
                runningStagedStepIndex = stagedWorkflowChain.firstIndex { $0.id == step.id }
            }
            update(step.id) { $0.state = .running }
            // Each step carries its own model, so a chain can read a hard hand
            // with the best available and then count entities with something
            // cheap. nil means the workflow resolves its own alias.
            guard let workflowId = await resolveWorkflowId(for: step) else {
                // Could not realise this step. STOP, exactly as an engine
                // failure stops the chain — the earlier `continue` ran step
                // N+1 against an input step N never produced (review,
                // 2026-08-29).
                update(step.id) { $0.state = .failed }
                break
            }
            // The model the SENTENCE shows for this step — the SAME resolution
            // the engine chain path stamps, so the two run paths cannot
            // disagree about what a step runs (2026-09-05). nil for a preset
            // that refuses overrides, which then keeps its own models.
            let choice = chainStepRunChoice(for: step)
            let threadId = await awaitWorkflowExecution(
                workflowId: workflowId,
                workflowName: step.name,
                docIds: targets,
                providerOverride: choice?.provider,
                modelOverride: choice?.model,
                userContextOverride: runContext,
                artifactTypeHint: artifactTypeHint,
                artifactStepNameHint: artifactStepNameHint,
                expandFolders: expandFolders,
                onThreadId: { threadId in
                    // Stamped the moment the server accepts, not when the run
                    // ends — the point is to watch a step WHILE it works.
                    update(step.id) { $0.threadId = threadId }
                }
            )
            // A Stop press cancels this driver mid-step (stopStagedChain, which
            // also cancels the run on the engine). A deliberate stop is neither
            // a success nor a failure (#4321), so the chip goes back to pending
            // rather than wearing a red X.
            if Task.isCancelled {
                update(step.id) { $0.state = .pending }
                break
            }
            // The chip states the run's OUTCOME, not merely that it returned.
            // The first version set .succeeded unconditionally, so an engine
            // failure wore a green check — the observer already knows the
            // settled status, so ask it (review fix, 2026-08-29).
            let settled = executionObserver.getExecution(threadId: threadId)?.status
            let stepSucceeded = settled == .completed
            update(step.id) { $0.state = stepSucceeded ? .succeeded : .failed }
            // A chain is sequential BECAUSE step N+1 reads what step N wrote.
            // Running the review pass after the transcription failed spends
            // money on an input that does not exist; stop and leave the later
            // chips pending so the rail shows exactly where it stopped.
            if !stepSucceeded { break }
        }
        // Whatever the chain settled to — all green, or stopped early — read
        // each step's recorded cost so the chip states what the run actually
        // spent, the same source of truth as the engine path. Only the attached
        // run owns the bar's cost chip; a detached run's spend is read in
        // Activity, and writing it here would overwrite the bar's own numbers.
        if attached {
            await refreshChainActualCost()
        }
    }

    /// The workflow a step runs.
    ///
    /// A workflow step already has one. A TOOL step does not: the engine
    /// executes stored workflows only, so the tool is realised as a one-step
    /// workflow in a `/Tools` folder — created HERE, at run time, because the
    /// user pressed play, and never while merely browsing the tools popover.
    /// It is reused on later runs and is a real workflow the node editor can
    /// open, which is what makes "run a tool" honest rather than a hidden
    /// special case.
    @MainActor
    func resolveWorkflowId(for step: StagedWorkflowStep) async -> String? {
        if let workflow = step.workflow { return workflow.id }
        guard case .tool(let toolName, let displayName, _, _) = step.kind else { return nil }
        return await workflowStore.realizeToolWorkflow(
            toolName: toolName, displayName: displayName
        )
    }

    /// Identity of the current cost question: re-price when the chain, its
    /// models, or the number of targets changes — and not on every render.
    var chainCostKey: String {
        let steps = stagedWorkflowChain
            .map { "\($0.stepKey):\($0.modelOverride ?? "")" }
            .joined(separator: "|")
        return "\(steps)#\(workflowBarTargetCount)"
    }

    /// The scope, NAMED: an inspector selection names what it resolved to
    /// ("5 regions of 4_Hoja_531_Verso", "Transcription Review of …"); one
    /// document shows its display name, several show the same typed noun the
    /// status island uses ("3 images", "5 pages").
    var workflowBarTargetDetail: String? {
        let scope = workflowBarRunScope
        if let named = WorkflowBarPolicy.scopeDetail(scope) {
            return named
        }
        let ids = scope.documentIds
        guard !ids.isEmpty else { return nil }
        let docs = documentStore.currentDocuments.filter { Set(ids).contains($0.id) }
        if ids.count == 1 {
            if let doc = docs.first ?? detailDocument {
                let name = DocumentTitle.displayName(for: doc)
                // Name the folder AS a folder so the chip is unambiguous: this
                // scope runs on the folder document itself, not its contents —
                // "Everything inside" in the subject menu is the other choice
                // (Daniel, 2026-09-06).
                return doc.docType == .folder ? "\(name) (folder)" : name
            }
            return nil
        }
        let noun: String
        if !docs.isEmpty, docs.allSatisfy({ $0.fileType == .image }) {
            noun = "images"
        } else if !docs.isEmpty, docs.allSatisfy({ $0.docType == .page }) {
            noun = "pages"
        } else if !docs.isEmpty, docs.allSatisfy({ $0.docType == .folder }) {
            noun = "folders"
        } else {
            noun = "items"
        }
        return "\(ids.count) \(noun)"
    }

    var workflowBarTargetCount: Int {
        workflowBarRunScope.documentIds.count
    }

    /// Price the staged chain as a CEILING, summed across steps.
    ///
    /// A ceiling rather than a point estimate: the models are known, the item
    /// count is known and max_tokens is an explicit bound, so an upper limit
    /// is a promise that can be kept where "about \$0.30" is guesswork. Steps
    /// the engine cannot price (no registry entry) are skipped rather than
    /// counted as zero, and the total is marked approximate.
    @MainActor
    func refreshChainCostCeiling() async {
        // The chain's STRUCTURE, models or targets changed (this runs keyed on
        // chainCostKey), so any actuals from a prior run describe a plan that no
        // longer exists — drop them before re-pricing, or the chip would pair a
        // fresh estimate with last run's measured cost.
        stagedChainActualCost = nil
        guard !stagedWorkflowChain.isEmpty, workflowBarTargetCount > 0 else {
            stagedChainCost = nil
            chromeUX.stagedCompareCostCeiling = nil
            return
        }
        // ONE line per staged step, in order — the breakdown Daniel asked the
        // chip to expand into, and the routing truth he reads before a paid
        // run. A step the engine cannot price is kept as an UNPRICED line, not
        // dropped: a tool step (no workflow until the run makes one) and a
        // step whose model the registry cannot price both belong in the
        // breakdown, marked as such, so the tail is honest about what the
        // total leaves out.
        // The SELECTED ids, so the engine can expand a folder/PDF to its true
        // page count rather than pricing it as one file (Daniel's 90-page
        // case). workflowBarTargetCount stays the fallback the server uses when
        // nothing resolves.
        let selectedDocIds = workflowBarRunScope.documentIds
        var lines: [StagedChainCost.Line] = []
        for step in stagedWorkflowChain {
            let estimate: Double?
            if let workflowId = step.workflow?.id {
                estimate = await workflowStore.estimateStepCost(
                    workflowId: workflowId,
                    fileCount: workflowBarTargetCount,
                    provider: step.providerOverride,
                    model: step.modelOverride,
                    selectedDocIds: selectedDocIds
                )
            } else {
                estimate = nil
            }
            lines.append(StagedChainCost.Line(id: step.id, estimate: estimate))
        }
        stagedChainCost = StagedChainCost(lines: lines)
        await refreshCompareCostCeiling()
    }

    /// Show what a step produced: the document it wrote, in whichever surface
    /// suits — Preview for a page, the Reader for its text.
    @MainActor
    func openStagedStepResult(_ step: StagedWorkflowStep) {
        // A RUNNING step opens its live trace instead of its output, because
        // it has not produced one yet (Daniel, 2026-08-28: "we should be able
        // to click when its running to see the output"). The Activity detail
        // window streams the step trace as it happens.
        // A FAILED step also opens its trace: the question a red chip raises
        // is "why", and the answer is in the run, not in the document
        // (review fix, 2026-08-29).
        if step.state == .running || step.state == .failed,
           let threadId = step.threadId {
            // The run's details (#5561): its job and its project; the view reads the rest live.
            ActivityWindowSelectionState.shared.select(
                ActivitySelection(jobId: threadId, libraryId: windowState.libraryId)
            )
            openWindow(id: ActivityWindowSelectionState.monitorWindowID)
            return
        }

        // The run acted on the targets FROZEN at press time — opening the
        // live selection instead showed whatever the user had wandered to
        // since (review, 2026-08-29). Falls back to the live selection for a
        // step opened before any chain has run.
        let targets = lastChainRunTargets.isEmpty
            ? workflowBarRunScope.documentIds
            : lastChainRunTargets
        guard let first = targets.first ?? detailDocument?.id,
              let doc = documentStore.currentDocuments.first(where: { $0.id == first })
        else { return }
        detailDocument = doc
        setPaneVisible(.reading, true)
    }

    /// Models a chain step can be pinned to: EVERY configured model, tiers
    /// first (Daniel, 2026-09-04: "workflow not letting us see all models,
    /// just showing 2"). It used to be the four Settings tiers, which dedupe
    /// to two on a normal install — so the menu offered two rows to a user
    /// with a dozen models configured, and the model they wanted was not one
    /// of them. Same provider cache the toolbar chip and the Run Workflow
    /// menu read, so the three surfaces cannot disagree about what exists.
    /// Nothing is filtered by capability here; the menu MARKS what a step
    /// cannot use, with the reason.
    var workflowBarModelChoices: [WorkflowBarModelChoice] {
        let defaults = cachedAIDefaults
        return WorkflowBarPolicy.pinnableModels(
            providers: WorkflowRunProviderCache.shared.providers,
            // Named in full rather than `.init(...)`: four positional
            // shorthand literals in a row read as noise, and the type is the
            // only thing that says what the tuple MEANS.
            tierDefaults: [
                WorkflowBarPolicy.TierDefault(
                    tier: "Vision", provider: defaults.visionMediumProvider,
                    model: defaults.visionMediumModel),
                WorkflowBarPolicy.TierDefault(
                    tier: "Text", provider: defaults.mediumProvider,
                    model: defaults.mediumModel),
                WorkflowBarPolicy.TierDefault(
                    tier: "Large", provider: defaults.largeProvider,
                    model: defaults.largeModel),
                WorkflowBarPolicy.TierDefault(
                    tier: "Small", provider: defaults.smallProvider,
                    model: defaults.smallModel)
            ],
            // #4883: the bar offers all six role defaults, unconditionally —
            // `includeVision: true` always. This list is SHARED across every
            // staged step's pin menu (not step-specific), and its own
            // existing rule for concrete models is "never filter by
            // capability, only MARK what a step cannot use" (see the doc
            // comment above) — the node popover's `toolRequiresVision` gate
            // is a DIFFERENT, stricter rule that fits its single-tool scope,
            // not this multi-step list; showing all five aliases here and
            // letting per-step suitability marking do its job keeps ONE
            // philosophy (mark, don't filter) rather than force-matching a
            // gate that does not fit this list's shape.
            roleDefaults: SharedModelListBuilder.roleDefaultAliases(
                from: defaults, includeVision: true
            )
        )
    }

    /// The configured Text default as a choice the tier rule can read.
    /// nil when nothing is configured, which the rule reads as "no tier" —
    /// never as an empty model name it could put in the sentence.
    var workflowBarTextTierDefault: WorkflowBarModelChoice? {
        let defaults = cachedAIDefaults
        guard !defaults.mediumModel.isEmpty else { return nil }
        return WorkflowBarModelChoice(
            label: "\(ModelChipToolbarItem.shorten(defaults.mediumModel))  ·  Text",
            provider: defaults.mediumProvider,
            model: defaults.mediumModel
        )
    }

    /// The configured Vision default, same shape.
    var workflowBarVisionTierDefault: WorkflowBarModelChoice? {
        let defaults = cachedAIDefaults
        guard !defaults.visionMediumModel.isEmpty else { return nil }
        return WorkflowBarModelChoice(
            label: "\(ModelChipToolbarItem.shorten(defaults.visionMediumModel))  ·  Vision",
            provider: defaults.visionMediumProvider,
            model: defaults.visionMediumModel
        )
    }

    /// Whether a run on the current selection would go to a VISION model.
    ///
    /// Images and pages are read by a vision model; everything else by a text
    /// one. The chip states the tier the run would really use rather than one
    /// fixed "default", because the two differ and only one of them is true
    /// for what is selected.
    var selectionPrefersVisionModel: Bool {
        let scope = workflowBarRunScope
        switch scope {
        case .artifact:
            // An artifact is text an earlier step wrote — the whole point of
            // scoping to it is NOT re-reading the pixels.
            return false
        case .regions, .marqueeSelection:
            // Region nodes and marquee crops are cut from a page image; they
            // may not be in the browser's currentDocuments, so answer from
            // what a crop IS.
            return true
        case .documents, .detailDocument, .folderContents, .nothing:
            // Folder contents are ordinary documents; ask the same question of
            // the child ids the run will act on.
            let ids = Set(scope.documentIds)
            let docs = documentStore.currentDocuments.filter { ids.contains($0.id) }
            if docs.isEmpty {
                guard let detail = detailDocument else { return false }
                return detail.fileType == .image || detail.docType == .page
            }
            return docs.contains { $0.fileType == .image || $0.docType == .page }
        }
    }

    /// What the bar is pointed at.
    ///
    /// Projected from the resolved run scope, so the verb filtering and the
    /// run itself can never disagree about what "the selection" means.
    var workflowBarTarget: WorkflowBarPolicy.Target {
        workflowBarRunScope.target
    }
}
