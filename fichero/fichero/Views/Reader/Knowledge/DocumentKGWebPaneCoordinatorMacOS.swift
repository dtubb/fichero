#if canImport(AppKit)
import AppKit
import FicheroAPIClient
import Foundation
import Observation
import OSLog
import WebKit

final class DocumentKGWebPaneCoordinatorMacOS: NSObject, WKNavigationDelegate, WKScriptMessageHandler {
    var parent: DocumentKGWebPane?
    /// Last Reader font scale re-injected (#3681); NaN so the first compare fires.
    var lastReaderFontScale: Double = .nan
    /// Last Reader wrap mode re-injected (#3684); "" so the first compare fires.
    var lastReaderTextWrap: String = ""
    /// Per-window source-navigation bus, captured from the environment each
    /// `updateNSView` so async bridge callbacks route to THIS window (#3437).
    var claimSourceNavigationState: ClaimSourceNavigationState?
    /// Per-window reader page-activation bus (#4373), captured the same way and
    /// for the same reason: a click on a page arrives on an async bridge
    /// callback, outside view evaluation, where reading `@Environment` is unsafe.
    var readerPageActivationState: ReaderPageActivationState?
    /// Retained weakly so the Coordinator can apply zoom without a full updateNSView cycle.
    weak var webView: GuardedWKWebView?
    /// The library this pane reads, captured in `updateNSView` like the buses above, and the store
    /// the Reader's line moves go through (3c part d) -- the same type as the Inspector's list.
    weak var library: LibraryManager.LibraryReference?
    var lineOrderStore: ReadingOrderStore?
    /// The window's focused Source-view selection (#5155), captured like the buses above; and the
    /// lines last shown to the page, so an unchanged selection is not sent again.
    weak var windowState: WindowState?
    var lastShownLines: [String]?
    /// The region rules last sent to the page (#5426), so unchanged ones are not sent again.
    var lastShownRegions: [ReaderRegionRules.Block]?

    var lastLoadedDocumentId: String?
    var lastLoadedLibraryPath: String?
    var lastLoadedPageIds: [String]?
    /// The representation the loaded page reads (nil = live content) —
    /// flipping the switcher re-requests the SAME page (2026-08-29).
    var lastLoadedRepresentation: String??
    var lastSelectedEntityId: String?
    var lastSelectedClaimId: String?
    var lastSelectedClaimCharStart: Int?
    var lastSelectedClaimCharEnd: Int?
    /// The library-search match last lit in the transcript (page id + char
    /// range), so `highlightMatchInPage` is re-issued only when it moves.
    var lastSearchMatchSignature: String?
    var lastActivePageNumber: Int?
    /// The page id last scrolled to (#reader-page-id). Separate from the ordinal
    /// tracker: the id path lands pages whose `sequence` is null, which the
    /// ordinal path leaves at nil forever.
    var lastActivePageId: String?
    var lastActiveTab: String?
    var suppressActivePageSyncUntil = Date.distantPast
    var cachedBootstrapScript: String?
    /// The last bootstrap script actually evaluated in the page — the dedupe
    /// behind injectContext (perf audit 2026-08-19). Reset on navigation.
    var lastInjectedBootstrapScript: String?
    var cachedBootstrapLibraryPath: String?
    /// In-reader find sync (#4338) — shared query/index dedupe.
    let findSync = WebPaneFindSync()
    /// Per-page run progress + live page writes (#4357) — shared dedupe so only
    /// changed pages are patched, and the view is never reloaded.
    let progressSync = WebPaneProgressSync()
    /// Bounded reload budget for a dying WebContent process.
    var processRecovery = WebContentProcessRecovery.State()
    /// Separate budget from `processRecovery`: a renderer crash and an
    /// engine load failure are different faults and must not share a count.
    var loadFailureRecovery = WebContentProcessRecovery.State()
    /// The pending automatic reload after a failed engine load; cancelled by
    /// the next explicit load so a stale retry cannot race a fresh document.
    var failureRetryTask: Task<Void, Never>?
    /// The engine URL last asked for, so the failure page can offer Retry (#6450).
    var lastRequestURL: URL?
    /// Whether the engine answers after a typed line could not reach it (13b out of reach), and the task
    /// that tells the page each change of it.
    var reachability: EngineReachabilityStore?
    var reachabilityFollow: Task<Void, Never>?

    /// The store whose page revisions this Reader follows, and the revisions it has seen. A segment edit made
    /// anywhere -- a direction from the Segment menu or the Inspector, a move, its ⌘Z, a direction stated on a
    /// source -- reaches `SegmentStore` by the engine's change stream; a page whose revision moved is re-read
    /// here if it is shown (#5171).
    private var followedStore: SegmentStore?
    private let segmentChains = ObserverChains()
    /// The library whose claim and entity stores this Reader follows, and the pending debounced refresh (#1857).
    fileprivate weak var followedKnowledgeLibrary: LibraryManager.LibraryReference?
    fileprivate let knowledgeChains = ObserverChains()
    fileprivate var knowledgeRefreshTask: Task<Void, Never>?

    init(parent: DocumentKGWebPane) {
        self.parent = parent
        super.init()
    }

    /// Follow the library's `SegmentStore`; a second call for the same store does nothing.
    func followSegmentStore() {
        guard let library else { return }
        let store = SegmentStore.shared(for: library.segmentService)
        guard followedStore !== store else { return }
        followedStore = store
        segmentChains.reset()
        segmentChains.observe(
            signature: { [weak store] in store?.revisions ?? [:] },
            onChange: { [weak self] old, new in
                guard let self else { return }
                let moved = new.filter { old[$0.key] != $0.value }.keys
                Task { for pageId in moved { await Self.refreshIfShown(pageId, in: self.webView) } }
            }
        )
    }

    func loadIfNeeded(_ webView: WKWebView) {
        guard lastLoadedDocumentId != parent?.documentId || lastLoadedLibraryPath != parent?.libraryPath
            || lastLoadedPageIds != parent?.pageIds
            || lastLoadedRepresentation != parent?.representation else { return }
        // A page swap: the old page sends the line being typed first (#5001), so no words are lost.
        if lastLoadedDocumentId != nil { webView.evaluateJavaScript(ReaderTextEdit.commitPendingScript) }
        // An explicit load supersedes any scheduled failure retry.
        failureRetryTask?.cancel()
        failureRetryTask = nil

        lastLoadedDocumentId = parent?.documentId
        lastLoadedLibraryPath = parent?.libraryPath
        lastLoadedPageIds = parent?.pageIds
        lastLoadedRepresentation = parent?.representation
        // A fresh document means a fresh DOM — clear the sync trackers so
        // didFinish re-applies the active tab + selection to the new page.
        lastActiveTab = nil
        lastSelectedEntityId = nil
        lastSelectedClaimId = nil
        lastSelectedClaimCharStart = nil
        lastSelectedClaimCharEnd = nil
        lastActivePageNumber = nil
        lastActivePageId = nil
        lastSearchMatchSignature = nil
        findSync.reset()
        progressSync.reset()
        guard let parent, let request = DocumentKGPaneRoute.request(
            documentId: parent.documentId,
            libraryPath: parent.libraryPath,
            pageIds: parent.pageIds,
            representation: parent.representation
        ) else {
            // Only reachable when the document id can't form a URL — the
            // remote-host availability gate is retired (loads route through
            // FicheroClient, which applies auth + pinning itself).
            webView.loadHTMLString(
                DocumentKGPaneRoute.loadFailureHTML(detail: "The document's address could not be constructed."),
                baseURL: nil
            )
            return
        }
        lastRequestURL = request.url
        webView.load(request)
    }

    func injectContext(into webView: WKWebView) {
        // Dedupe (perf audit 2026-08-19): updateNSView runs on EVERY SwiftUI
        // pass — an unrelated document.updated anywhere in the library used
        // to fire a cross-process WebKit evaluateJavaScript here each time.
        // The script only changes when the library path (→ token/context)
        // changes, so inject only then.
        let script = bootstrapScript()
        guard !script.isEmpty, script != lastInjectedBootstrapScript else { return }
        lastInjectedBootstrapScript = script
        webView.evaluateJavaScript(script)
    }

    func bootstrapScript(forceRefresh: Bool = false) -> String {
        guard let parent else { return "" }
        if DocumentKGPaneRoute.shouldRefreshBootstrapScript(
            hasCachedScript: cachedBootstrapScript != nil,
            cachedLibraryPath: cachedBootstrapLibraryPath,
            libraryPath: parent.libraryPath,
            force: forceRefresh
        ) {
            cachedBootstrapLibraryPath = parent.libraryPath
            cachedBootstrapScript = DocumentKGPaneRoute.bootstrapScript(
                token: AuthTokenMiddleware.readTokenFromDisk(),
                libraryPath: parent.libraryPath
            )
        }
        return cachedBootstrapScript ?? ""
    }

    func syncSelection(into webView: WKWebView) {
        guard let parent else { return }
        syncActiveTab(into: webView, activeTab: parent.activeTab)
        syncSelectedClaim(into: webView, selectedClaimId: parent.selectedClaimId)
        syncSelectedEntity(into: webView, selectedEntityId: parent.selectedEntityId)
        syncActivePage(into: webView, parent: parent)
        syncSearchMatch(into: webView)
        // In-reader find (#4338): query re-run + current-match select.
        findSync.sync(
            into: webView,
            query: parent.searchQuery,
            activePageId: parent.activePageId ?? "",
            selectionIndex: parent.searchSelectionIndex,
            onMatchCount: parent.onSearchMatchCount
        )
        // Per-page run progress + live page writes (#4357).
        progressSync.sync(
            into: webView,
            busyPages: parent.busyPageNumbers,
            pageContent: parent.pageContentPatches
        )
    }

    func syncActiveTab(into webView: WKWebView, activeTab: String) {
        if lastActiveTab != activeTab {
            lastActiveTab = activeTab
            let literal = DocumentKGPaneRoute.jsStringLiteral(activeTab)
            webView.evaluateJavaScript("window.fichero?.showTab('\(literal)');")
        }
    }

    func syncSelectedClaim(into webView: WKWebView, selectedClaimId: String?) {
        if lastSelectedClaimId != selectedClaimId {
            lastSelectedClaimId = selectedClaimId
            if let claimId = selectedClaimId {
                let literal = DocumentKGPaneRoute.jsStringLiteral(claimId)
                webView.evaluateJavaScript("window.fichero?.highlightClaim('\(literal)');")
                syncClaimSpan(claimId: claimId, into: webView)
            } else {
                lastSelectedClaimCharStart = nil
                lastSelectedClaimCharEnd = nil
            }
        }
    }

    func syncSelectedEntity(into webView: WKWebView, selectedEntityId: String?) {
        if lastSelectedEntityId != selectedEntityId {
            lastSelectedEntityId = selectedEntityId
            if let entityId = selectedEntityId {
                let literal = DocumentKGPaneRoute.jsStringLiteral(entityId)
                webView.evaluateJavaScript("window.fichero?.highlightEntity('\(literal)');")
            }
        }
    }

    /// Move the transcript's own selected-page border to the page-focus cursor
    /// (#4373). The decision is pure and lives in `ReaderActivePageSync`; this
    /// only performs it.
    func syncActivePage(into webView: WKWebView, parent: DocumentKGWebPane) {
        let suppressed = Date() < suppressActivePageSyncUntil
        let webDriving = parent.scrollSync.isDriving(.web)
        // Scroll-by-id (#reader-page-id) FIRST, and INDEPENDENTLY of the border
        // guard below: a null-sequence page collapses to ordinal 1 for EVERY
        // page (readerActivePageNumber → max(1, sequence ?? 1)), so decide()'s
        // "no change" guard would skip the scroll for the 2nd+ such page. The JS
        // falls back to the ordinal when the id names no article (legacy
        // transcript-parse payloads), so this never scrolls nowhere. Virtual
        // page cursors carry a nil activePageId and stay on the ordinal path.
        if let pageId = parent.activePageId {
            if pageId != lastActivePageId, !suppressed, !webDriving {
                lastActivePageId = pageId
                webView.evaluateJavaScript(ReaderActivePageSync.scrollByIdScript(
                    pageId: pageId,
                    fallbackPage: parent.activePageNumber,
                    fallbackCount: parent.pageCount
                ))
            }
        } else {
            lastActivePageId = nil
        }
        let decision = ReaderActivePageSync.decide(
            lastSent: lastActivePageNumber,
            desired: parent.activePageNumber,
            isScrollSuppressed: suppressed,
            isWebDriving: webDriving
        )
        guard decision.sendsHighlight else { return }
        // Record ONLY what actually went out. The old code recorded before its
        // early returns, so a suppressed tick marked the border delivered and
        // left it on the wrong page (#4373). The border stays cursor-driven.
        lastActivePageNumber = parent.activePageNumber
        webView.evaluateJavaScript(
            ReaderActivePageSync.highlightScript(page: parent.activePageNumber)
        )
        // Ordinal SCROLL only when there is NO page id: the id scroll above
        // already landed the exact page, and a second scrollScript to the
        // ordinal (1 for a null-sequence page) would fight it. The border
        // highlight above still tracks the ordinal in both cases.
        if decision.sendsScroll,
           parent.activePageId == nil,
           let pageNumber = parent.activePageNumber,
           let pageCount = parent.pageCount {
            webView.evaluateJavaScript(
                ReaderActivePageSync.scrollScript(page: pageNumber, pageCount: pageCount)
            )
        }
    }

    /// Light the library search's hits on their page from the backend anchors
    /// (`ReaderSearchMatchState`) — every matched passage at once, the current
    /// one stronger (#5466), through the find bar's one lighting rule
    /// (`pageHitsScript`). Re-issued only when the hits or the current one
    /// move; no match clears them. The JS scopes to the page's own article, so
    /// hits for a page not currently rendered are a harmless no-op.
    func syncSearchMatch(into webView: WKWebView) {
        let match = ReaderSearchMatchState.shared
        guard match.signature != lastSearchMatchSignature else { return }
        lastSearchMatchSignature = match.signature
        if let pageId = match.pageId, !match.spans.isEmpty {
            NavTrace.log(
                "reader.highlightMatch",
                "loaded=\(lastLoadedDocumentId ?? "nil") page=\(pageId) hits=\(match.spans.count) current=\(match.currentIndex)"
            )
            webView.evaluateJavaScript(
                DocumentKGPaneRoute.pageHitsScript(pageId: pageId, spans: match.spans, current: match.currentIndex)
            )
        } else {
            NavTrace.log("reader.highlightMatch", "CLEAR loaded=\(lastLoadedDocumentId ?? "nil")")
            webView.evaluateJavaScript(DocumentKGPaneRoute.pageHitsScript(pageId: nil, spans: [], current: 0))
        }
    }

    /// Scroll the transcript to the char range carried by ClaimFocusState for
    /// the given claim ID when it differs from the last-synced range.
    func syncClaimSpan(claimId: String, into webView: WKWebView) {
        let focusState = ClaimFocusState.shared
        guard focusState.selectedClaimId == claimId,
              let charStart = focusState.selectedClaimCharStart,
              let charEnd = focusState.selectedClaimCharEnd,
              charStart != lastSelectedClaimCharStart || charEnd != lastSelectedClaimCharEnd
        else { return }
        lastSelectedClaimCharStart = charStart
        lastSelectedClaimCharEnd = charEnd
        webView.evaluateJavaScript("window.fichero?.scrollToSpan(null, \(charStart), \(charEnd));")
    }

    /// A genuine fetch failure (e.g. a pinned remote host the client can't reach,
    /// or the engine returning non-2xx) fails the `fichero-server://` provisional
    /// navigation. Fall back to the static failure page rather than leaving
    /// WebKit's default error surface. Only fires for `fichero-server://` loads so
    /// the `about:blank` failure page itself can't re-trigger a loop.
    func webView(
        _ webView: WKWebView,
        didFailProvisionalNavigation navigation: WKNavigation!,
        withError error: any Error
    ) {
        loadFailurePageIfEngineLoad(webView, error: error)
    }
}

// MARK: - Web view callbacks

extension DocumentKGWebPaneCoordinatorMacOS {
    private func loadFailurePageIfEngineLoad(_ webView: WKWebView, error: any Error) {
        if error.isCancellationError { return }
        // Scheme-handler failures lack a failing URL, while transport failures include one.
        // Limit fallback to engine-origin loads so the standalone failure page cannot loop.
        let failingURL = (error as NSError).userInfo[NSURLErrorFailingURLErrorKey] as? URL
        guard failingURL == nil || failingURL?.scheme == EngineWebViewURL.scheme else { return }
        // Un-poison the cache key, ON A BUDGET. `loadIfNeeded` stamps
        // `lastLoadedDocumentId` BEFORE it knows the load succeeded, so a
        // failure (engine still starting, engine quit) left the coordinator
        // believing this document was loaded and every later attempt for the
        // SAME document was skipped — the pane sat on its failure page until
        // the document changed, which is why selecting a different item
        // "fixed" it (Daniel, 2026-08-28).
        //
        // Clearing the keys unconditionally is worse: a URL the engine answers
        // 500 for every time (a workflow pseudo-document) then retries
        // forever, and each attempt costs a main-thread stall — a reload storm
        // in the logs within seconds. The same budget the renderer-crash path
        // uses gates it: retry a few times, then stay on the honest failure
        // page. A transient engine restart recovers; a genuine 500 stops.
        if WebContentProcessRecovery.shouldReload(&loadFailureRecovery) {
            lastLoadedDocumentId = nil
            lastLoadedLibraryPath = nil
            lastLoadedPageIds = nil
            // ACTIVE retry, not a passive un-poison (2026-08-29). Un-poisoning
            // alone waits for something to call loadIfNeeded again — at window
            // restore nothing does, so the pane sat on its failure page while
            // the engine finished opening the library seconds later (33
            // straight 404s for one folder in the launch log, then 200s once
            // POST /api/library landed). The budget above still caps this at
            // 3 tries per minute, so a genuine 500 stops instead of storming.
            failureRetryTask?.cancel()
            failureRetryTask = Task { @MainActor [weak self, weak webView] in
                try? await Task.sleep(for: .seconds(2))
                guard !Task.isCancelled, let self, let webView else { return }
                self.loadIfNeeded(webView)
            }
        }
        webView.loadHTMLString(
            DocumentKGPaneRoute.loadFailureHTML(detail: EngineWebViewError.words(for: error), retryURL: lastRequestURL),
            baseURL: nil
        )
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        // Fresh DOM: the dedupe must not skip the first injection.
        lastInjectedBootstrapScript = nil
        injectContext(into: webView)
        // A fresh page knows no selection: show it the current one (#5155).
        lastShownLines = nil
        syncSelectedLines(into: webView)
        lastShownRegions = nil
        syncRegionRules(into: webView)
        webView.evaluateJavaScript(DocumentKGPaneRoute.themeInjectionScript())
        webView.evaluateJavaScript(DocumentKGPaneRoute.scrollSyncScript(pageCount: parent?.pageCount))
        // A finished navigation is a FRESH DOM: nothing has been patched into it,
        // so drop the progress dedupe or the spinner/live text would be skipped.
        progressSync.reset()
        syncSelection(into: webView)
    }

    // webViewWebContentProcessDidTerminate(_:) — the renderer-death recovery —
    // lives in DocumentKGWebPaneCoordinator+Recovery.swift, shared with iOS.

    /// Validate the engine's TLS certificate against Fichero's persisted
    /// SPKI pin — the same pinned transport the URLSession stack uses. Post
    /// -#2538 the loopback engine serves a self-signed pinned HTTPS cert;
    /// without this the WebContent default trust evaluation rejects it and
    /// the reading / KG pane loads nothing.
    @MainActor
    func webView(
        _ webView: WKWebView,
        didReceive challenge: URLAuthenticationChallenge,
        completionHandler: @escaping @MainActor @Sendable (URLSession.AuthChallengeDisposition, URLCredential?) -> Void
    ) {
        let (disposition, credential) = RemoteCertificatePinning.resolveServerTrustChallenge(challenge)
        completionHandler(disposition, credential)
    }

    func userContentController(
        _ userContentController: WKUserContentController,
        didReceive message: WKScriptMessage
    ) {
        guard
            message.name == "ficheroBridge",
            let body = message.body as? [String: Any],
            let kind = body["kind"] as? String
        else { return }

        switch kind {
        case "entitySelected":
            guard let entityId = body["entityId"] as? String else { return }
            Task { @MainActor in
                parent?.kgFocusState.focusEntity(entityId: entityId)
            }
        case "claimSelected":
            guard let claimId = body["claimId"] as? String else { return }
            focusKGSource(
                documentId: body["sourceDocumentId"] as? String,
                entityId: body["entityId"] as? String,
                claimId: claimId,
                body: body
            )
        case "pageSelected":
            handlePageSelected(body)
        case "pageActivated":
            // A CLICK, not a scroll (#4373). It is allowed to move the library
            // selection and the preview, which `pageSelected` deliberately is
            // not (#1463) — hence the separate kind and the separate bus. No
            // scroll-sync driving claim: the user is not scrolling.
            handlePageActivated(body)
        case "pageRevealRequested":
            handlePageRevealRequested(body)
        case "lineMove":
            handleLineMove(body)
        case "lineFocused":
            if let focus = ReaderLineSelection.focus(from: body) { focusLine(focus) }
        case "readingEdit", "lineSplit", "lineJoin":
            if let edit = ReaderTextEdit.message(from: body) { Task { @MainActor in await applyTextEdit(edit) } }
        case "textSelected":
            // The WebKit reader's selection joins the same seam the native
            // readers post (Daniel, 2026-08-30): the annotation bar applies
            // highlight/underline/strikethrough to it as a char span.
            let documentId = parent?.documentId ?? ""
            var info: [String: Any] = ["documentId": documentId]
            if let start = body["charStart"] as? Int, let end = body["charEnd"] as? Int, end > start {
                info["charStart"] = start
                info["charEnd"] = end
                if let text = body["text"] as? String { info["text"] = text }
            }
            Task { @MainActor in
                NotificationCenter.default.post(
                    name: .readerTextSelection, object: nil, userInfo: info
                )
            }
        default:
            break
        }
    }

}

// Bridge-message routing, in an extension so the coordinator's own body stays
// under the SwiftLint type-body threshold.
extension DocumentKGWebPaneCoordinatorMacOS {
    /// ⌥⌘↑ / ⌥⌘↓ / ⌥⌘⇞ / ⌥⌘⇟ on the Reader's caret line (3c part d): the Inspector's move, ⌘Z
    /// included. The page's text follows the order, so it is reloaded after a move and an undo.
    /// Typing in the Reader (#5154): each page message is one audited action, ⌘Z by its own audit id;
    /// the page is told how it went so it can re-read its text in place.
    @MainActor
    func applyTextEdit(_ edit: ReaderTextEdit.Message) async {
        guard let library else { return }
        let webView = webView
        let runner = ReaderTextEditRunner(
            actionsService: library.actionsService, segmentService: library.segmentService,
            steps: windowState?.steps,
            refreshPage: { pageId in await DocumentKGWebPaneCoordinatorMacOS.refreshPage(pageId, in: webView) }
        )
        // The page's answer is a courtesy (it re-reads itself on a refusal), so a failure to deliver it
        // is ignored. In an async context the async-throwing overload is chosen.
        guard let answer = await runner.apply(edit) else { return }
        _ = try? await webView?.evaluateJavaScript(answer.script)
        if let reason = answer.unreachableReason { engineWentAway(reason, client: library.segmentService.client) }
    }

    /// The engine could not be reached (13b, "out of reach of the engine the text is read-only"): the page
    /// holds every edit and goes read-only until the engine answers again -- then it posts its held edits
    /// as ordinary `readingEdit`s. The probe is the STORE's (`EngineReachabilityStore`); this follows its
    /// `reachable` and tells the page on each change.
    @MainActor
    func engineWentAway(_ reason: String, client: FicheroClient) {
        let store = reachability ?? EngineReachabilityStore(client: client)
        if reachability == nil {
            reachability = store
            reachabilityFollow = Task { @MainActor [weak self] in
                await store.tellEachChange { script in _ = try? await self?.webView?.evaluateJavaScript(script) }
            }
        }
        store.wentAway(reason)
    }

    /// The Reader's caret line becomes the window's shared selection (#5155, #6482), revealed in a focused Preview:
    /// scrolled and zoomed to (#5424), and shown in the Inspector -- the Lines view's click, one action.
    @MainActor
    func focusLine(_ focus: ReaderLineSelection.Focus) {
        guard let library else { return }
        windowState?.pickInReader(
            [focus.segmentId], documentId: focus.pageId, store: SegmentStore.shared(for: library.segmentService)
        )
    }

    /// The window's shared selection -- the focused Preview's, else the window's own -- shown in the Reader's text (#5155,
    /// #6482). Sent only on change.
    @MainActor
    func syncSelectedLines(into webView: WKWebView) {
        guard let library else { return }
        var ids: [String] = []
        if let selection = windowState?.sharedRegionSelection, let pageId = selection.documentId {
            ids = InspectorPath.selectedSegmentIds(
                selection: selection, documentId: pageId, store: SegmentStore.shared(for: library.segmentService)
            )
        }
        guard ids != lastShownLines else { return }
        lastShownLines = ids
        webView.evaluateJavaScript(ReaderLineSelection.showLinesScript(ids))
    }

    /// Each region's block of lines on the pages shown, ruled in its hue (#5426): from the working pass's
    /// segments, read from the ONE store (`SegmentStore`), so a segment event re-rules the page. A page whose
    /// segments are not read yet is asked for once; its rules follow when they arrive.
    @MainActor
    func syncRegionRules(into webView: WKWebView) {
        guard let library else { return }
        let store = SegmentStore.shared(for: library.segmentService)
        let pageIds = (parent?.pageIds ?? []).isEmpty ? [lastLoadedDocumentId].compactMap { $0 } : (parent?.pageIds ?? [])
        var blocks: [ReaderRegionRules.Block] = []
        for pageId in pageIds {
            if store.segments(documentId: pageId).isEmpty, !store.isLoading(documentId: pageId) {
                Task { await store.load(documentId: pageId) }
            }
            blocks += ReaderRegionRules.blocks(store.workingSegments(documentId: pageId))
        }
        guard blocks != lastShownRegions else { return }
        lastShownRegions = blocks
        webView.evaluateJavaScript(ReaderRegionRules.showRegionsScript(blocks))
    }

    func handleLineMove(_ body: [String: Any]) {
        guard let request = ReaderLineMove.request(from: body) else { return }
        Task { @MainActor in await moveLine(request) }
    }

    @MainActor
    func moveLine(_ request: ReaderLineMove.Request) async {
        guard let library else { return }
        let store = lineOrderStore ?? ReadingOrderStore(transport: library.readingOrderService)
        lineOrderStore = store
        guard let auditId = await ReaderLineMove.perform(request, store: store) else { return }
        let webView = webView
        let pageId = request.pageId
        store.registerUndo(
            auditId: auditId, steps: windowState?.steps, actionsService: library.actionsService,
            afterUndo: { Task { @MainActor in await DocumentKGWebPaneCoordinatorMacOS.refreshPage(pageId, in: webView) } }
        )
        await DocumentKGWebPaneCoordinatorMacOS.refreshPage(pageId, in: webView)
    }

    /// `refreshPage` for a page this Reader SHOWS; nothing for one it does not -- a change on a page
    /// elsewhere must not reload the whole view (`refreshPage`'s fallback).
    @MainActor
    static func refreshIfShown(_ pageId: String, in webView: WKWebView?) async {
        guard let webView else { return }
        let shown = try? await webView.callAsyncJavaScript(
            "return document.querySelector(`article[data-page-id=\"${CSS.escape(pageId)}\"]`) !== null;",
            arguments: ["pageId": pageId], in: nil, contentWorld: .page
        )
        guard (shown as? Bool) == true else { return }
        await refreshPage(pageId, in: webView)
    }

    /// Patch the one page in place (`window.fichero.refreshPage` in `document_view.html`), so the
    /// scroll and the caret's line survive a move and its ⌘Z; a whole reload only when the page
    /// could not patch itself.
    @MainActor
    static func refreshPage(_ pageId: String, in webView: WKWebView?) async {
        guard let webView else { return }
        let patched = try? await webView.callAsyncJavaScript(
            "return await window.fichero.refreshPage(pageId);",
            arguments: ["pageId": pageId], in: nil, contentWorld: .page
        )
        if (patched as? Bool) != true { webView.reload() }
    }

    /// A reader page click (#4373). Validates the bridge payload and publishes
    /// it on the per-window activation bus, where ContentView routes it through
    /// the SAME selection path a sidebar click uses — so the sidebar highlight,
    /// the preview and the inspector all follow as observers rather than
    /// through a parallel navigation of their own.
    ///
    /// A malformed or out-of-range page is REPORTED, never clamped: silently
    /// selecting page 1 because the payload said 0 is precisely the kind of
    /// quiet wrong answer that makes a navigation bug unfindable.
    /// A transcript SCROLL landing on a new page (#1463): moves the preview,
    /// never the library selection. Extracted with the other bridge handlers
    /// so the message switch stays a router.
    func handlePageSelected(_ body: [String: Any]) {
        guard let pageNumber = pageNumber(from: body) else { return }
        if parent?.activePageNumber != pageNumber {
            suppressActivePageSyncUntil = Date().addingTimeInterval(0.25)
        }
        guard parent?.scrollSync.beginDriving(.web) ?? false else { return }
        parent?.onPageSelected(max(0, pageNumber - 1))
    }

    /// The per-page proxy icon (2026-08-29): reveal that page node in the
    /// sidebar — the same seam a pane-head crumb click uses, so selection
    /// follows through the one selection path.
    func handlePageRevealRequested(_ body: [String: Any]) {
        guard let pageId = body["pageId"] as? String, !pageId.isEmpty else { return }
        Task { @MainActor in
            NotificationCenter.default.post(
                name: .sidebarRevealDocument,
                object: nil,
                userInfo: ["documentId": pageId]
            )
        }
    }

    func handlePageActivated(_ body: [String: Any]) {
        guard let pageNumber = pageNumber(from: body) else {
            readerPageActivationLogger.error("Reader page click carried no usable page number")
            return
        }
        // The click came from INSIDE the transcript, so the page is already on
        // screen. Suppress the follow-up scroll only — the border still moves,
        // because `ReaderActivePageSync` never suppresses the highlight (#4373).
        // Without this, clicking a visible page yanks it to the top of the
        // viewport and moves the text out from under the pointer.
        suppressActivePageSyncUntil = Date().addingTimeInterval(0.25)
        Task { @MainActor in
            guard let state = readerPageActivationState else { return }
            if !state.activate(pageNumber: pageNumber) {
                readerPageActivationLogger.error(
                    "Reader page click carried an out-of-range page number \(pageNumber, privacy: .public)"
                )
            }
        }
    }

    func focusKGSource(
        documentId: String?,
        entityId: String?,
        claimId: String?,
        body: [String: Any]
    ) {
        guard let parent else { return }
        let sourceDocumentId = documentId ?? parent.documentId
        let pageLabel = pageLabel(from: body)
        postOpenClaimSource(sourceDocumentId: sourceDocumentId, pageLabel: pageLabel, entityId: entityId, claimId: claimId, body: body)
        Task { @MainActor in
            if let claimId, !claimId.isEmpty {
                parent.kgFocusState.focusClaim(
                    claimId: claimId,
                    entityId: entityId,
                    sourceDocumentId: sourceDocumentId,
                    sourcePageLabel: pageLabel
                )
            } else {
                parent.kgFocusState.focusEntity(
                    entityId: entityId,
                    sourceDocumentId: sourceDocumentId,
                    sourcePageLabel: pageLabel
                )
            }
        }
    }

    func postOpenClaimSource(
        sourceDocumentId: String, pageLabel: String?, entityId: String?, claimId: String?, body: [String: Any]
    ) {
        // #4834 slice E: a claim click in the KG graph tab web pane means
        // "show me the evidence" — both highlight channels, selection unchanged.
        guard let request = ClaimSummaryCard.openClaimSourceRequest(
            documentId: sourceDocumentId,
            pageLabel: pageLabel,
            charStart: body["charStart"] as? Int,
            charEnd: body["charEnd"] as? Int,
            claimId: claimId,
            excerpt: body["excerpt"] as? String,
            destination: .both
        ) else { return }
        _ = entityId
        claimSourceNavigationState?.request(request)
    }

    func pageLabel(from body: [String: Any]) -> String? {
        documentKGPageLabelMacOS(from: body)
    }

    func pageNumber(from body: [String: Any]) -> Int? {
        documentKGPageNumberMacOS(from: body)
    }
}

private func documentKGPageLabelMacOS(from body: [String: Any]) -> String? {
    if let pageLabel = body["pageLabel"] as? String,
       !pageLabel.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
        return pageLabel
    }
    if let sourcePageLabel = body["sourcePageLabel"] as? String,
       !sourcePageLabel.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
        return sourcePageLabel
    }
    if let pageNumber = body["pageNumber"] as? Int {
        return String(pageNumber)
    }
    if let pageNumber = body["pageNumber"] as? Double {
        return String(Int(pageNumber))
    }
    if let pageNumber = body["pageNumber"] as? NSNumber {
        return String(pageNumber.intValue)
    }
    return nil
}

private func documentKGPageNumberMacOS(from body: [String: Any]) -> Int? {
    if let pageNumber = body["pageNumber"] as? Int {
        return pageNumber
    }
    if let pageNumber = body["pageNumber"] as? Double {
        return Int(pageNumber)
    }
    if let pageNumber = body["pageNumber"] as? NSNumber {
        return pageNumber.intValue
    }
    return nil
}

extension DocumentKGWebPaneCoordinatorMacOS {
    /// A claim or entity edit made anywhere reaches the stores by the engine's change stream; the page is
    /// told once, 300 ms after the last change, to re-read and redraw in place -- never a reload (#1857).
    func followKnowledgeStores() {
        guard let library, followedKnowledgeLibrary !== library else { return }
        followedKnowledgeLibrary = library
        knowledgeChains.reset()
        knowledgeChains.observe(
            signature: { [weak library] in
                [library?.claimStore.changeToken ?? 0, library?.entityStore.rowsRevision ?? 0]
            },
            onChange: { [weak self] in
                guard let self else { return }
                self.knowledgeRefreshTask?.cancel()
                self.knowledgeRefreshTask = Task { @MainActor [weak self] in
                    try? await Task.sleep(for: .milliseconds(300))
                    guard !Task.isCancelled, let self else { return }
                    _ = try? await self.webView?.evaluateJavaScript(DocumentKGPaneRoute.refreshKnowledgeScript)
                }
            }
        )
    }
}

#endif
