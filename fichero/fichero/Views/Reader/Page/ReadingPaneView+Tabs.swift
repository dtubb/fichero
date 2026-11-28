import SwiftUI

// Reader tab routing (Page/Knowledge/Notes), the Page + Notes tab content, and
// the shared WebKit surface. Split out of ReadingPaneView to keep the type body
// under the SwiftLint threshold.
extension ReadingPaneView {
    /// Routes the selected reader tab to its content, native chrome over the
    /// WebKit/native surfaces (reader IA fold). Page = read the source (image /
    /// PDF with loupe #2419 / transcript); Knowledge = the WebKit KG surface;
    /// Notes = the reading layer (highlights/notes/bookmarks).
    ///
    /// #4705 "4b-1" (`m2p.reader-consults-the-plan`, #4803): gated FIRST on
    /// `readerCell.readerPageRoute`, ahead of the Page/Knowledge/Notes split
    /// — the #4803 bug was that NONE of the three tabs ever asked whether
    /// the current selection has a reader view at all, so a
    /// schedule/trigger/chain/batches/automation/activity selection kept
    /// showing whichever tab's content the PREVIOUSLY selected document had
    /// (fix-then-sweep-for-siblings: Page alone was the reported case, but
    /// Notes/Knowledge shared the identical `effectiveDocument`-driven
    /// fallback and the same stale risk). `.documentDriven` is the ONLY
    /// route that reaches the existing per-tab content below, byte-for-byte
    /// unchanged — `doc.isWorkflowNode`/`loadReaderWorkflow()` are untouched.
    @ViewBuilder
    var readerTabContent: some View {
        switch readerCell.readerPageRoute {
        case .documentDriven:
            switch readerTab {
            case .page:
                pageTabContent
            case .lines:
                linesTabContent
            case .disagreement:
                disagreementTabContent
            case .knowledge:
                knowledgeTabContent
            case .notes:
                notesTabContent
            }
        case .runHistory:
            // #4705 "4b-2" (#4741): `readerSubject` (nil for a nothing-
            // selected schedule/trigger/activity, per 4a's own answer to the
            // same question for Preview) picks WHICH entity; the dispatcher
            // below picks WHICH component. `.id(subject)` forces a fresh
            // mount on identity change — this is a LONG-LIVED pane, so
            // selecting schedule A then B must reload, never keep showing
            // A's rows under B's title.
            if let subject = readerSubject {
                runHistoryContent(for: subject)
                    .id(subject)
            } else {
                PaneEmptyStateView(
                    reason: readerRunHistoryEmptyReason ?? "Select an item to see its run history."
                )
            }
        case .empty(let reason):
            PaneEmptyStateView(reason: reason)
        case .unmounted(let surface):
            // 4b-1: nothing produces this yet beyond `.runHistory` above. An
            // honest placeholder that NAMES the surface, never a blank, per
            // the same rule `.empty` follows above.
            PaneEmptyStateView(reason: "The Reader has no \(surface.rawValue) rendition yet.")
        }
    }

    /// #4705 "4b-2": dispatches to the SAME component the Preview
    /// `.nodeDetail` detail view already mounts for this kind — one
    /// renderer, two mounts, zero duplication (iterate, never replace).
    @ViewBuilder
    private func runHistoryContent(for subject: PaneContentPlan.ReaderSubject) -> some View {
        switch subject {
        case .schedule(let scheduleId):
            ScheduleRunHistoryView(scheduleId: scheduleId)
        case .trigger(let triggerId):
            TriggerRunHistoryView(triggerId: triggerId)
        case .activityRun(let run):
            ActivityDetailsLogPane(selection: run)
        }
    }

    /// Page tab — the REAL multi-page WebKit transcript (#3765).
    ///
    /// This is the whole point of the Reader. The engine assembles the
    /// `page_content` of EVERY child page, in sequence, into one transcript
    /// (`views.py:37-49`), serves it into `document_view.html`, and
    /// `DocumentKGSurface` renders it in the shared WKWebView with per-page
    /// anchors driving scroll↔page sync (#3226). That capability was UNREACHABLE:
    /// the Knowledge surface excluded `.transcript`, and what the Reader called
    /// "Transcript" was a different, single-page NATIVE pane — the name lied.
    ///
    /// The source is NOT here and never will be: source is always Preview
    /// (2026-07-14, #3765 Q4). Reading the transcript beside the page is
    /// TWO PANES — Reader + Preview — not an embedded source view.
    @ViewBuilder
    private var pageTabContent: some View {
        if isComparingArtifacts {
            // The compare lens outranks every other reading of the page: it is
            // the most specific thing the user asked for, and it is dismissed
            // from the same menu that started it.
            artifactCompareContent
        } else if let doc = effectiveDocument,
                  let proxy = folderProxy(for: doc),
                  artifactLens == nil, readerRepresentation == nil {
            // A selected FOLDER reads as ITSELF (Daniel, 2026-09-05), not as
            // the assembled transcript of its descendants — a folder-of-folders
            // has no "page 1" to assemble, so that path went blank. The proxy
            // shows the folder's name + icon and its own ficha; the head's
            // breadcrumb already names the folder you are working on. Pointing
            // the pane at one of the folder's artifacts (artifactLens) or a
            // representation still falls through to the shared renderer below —
            // that is an explicit request for THAT, not a substitution.
            folderProxyContent(proxy)
        } else if let readerMarkdownText, readerRepresentation == nil, artifactLens == nil {
            // A Markdown document reads as MARKDOWN (Daniel, 2026-09-04),
            // through `MarkdownText` — the renderer the chat bubbles and the
            // preview canvas already use. Rendering it as HTML here would be a
            // second Markdown implementation, free to disagree with those two
            // about what a heading or a list looks like.
            ScrollView {
                MarkdownText(readerMarkdownText)
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(12)
            }
        } else if let readerCSVHTML, readerRepresentation == nil, artifactLens == nil {
            // A CSV document reads as a TABLE (Daniel, 2026-09-04). Only over
            // the document's own content: pointing the pane at a
            // representation or a named artifact is a request for THAT, and a
            // table drawn over it would be answering a different question.
            ReaderHTMLPane(html: readerCSVHTML)
        } else if let doc = effectiveDocument, doc.isWorkflowNode {
            // A workflow node cannot HAVE a transcript (Daniel, 2026-08-29):
            // the engine view's generic empty says one isn't available "yet",
            // which promises what cannot arrive. #4705 increment 2 (spec
            // Q2): the Reader shows the workflow's RUN LOG instead — it has
            // no transcript, but it does have a readable run history.
            workflowRunLogContent(doc)
        } else if multiDocuments.count > 1 {
            // N pages of ONE parent ride the SAME WebKit transcript the
            // single-document reader uses — the surface's `?pages=` filter
            // tells the renderer which pages to assemble (2026-08-25). The
            // guard against `effectiveDocument`'s own mapping keeps the
            // filter honest: the ids must be children of the document the
            // surface is about to render. Mixed selections (across parents,
            // or non-pages) keep the native archival-order list.
            if let parentId = multiReaderCommonPageParent(multiDocuments),
               effectiveKGDocumentId == parentId {
                surfaceView(tab: .transcript, pageIds: multiDocuments.map(\.id))
            } else {
                MultiSelectionReaderView(documents: multiDocuments)
            }
        } else {
            surfaceView(tab: .transcript)
        }
    }

    /// Lines tab (#5414): the shown page's lines, each picture above its editable reading, zoomed by
    /// the Reader's own zoom. The page is the one the Reader is on: the selected page, else the document.
    @ViewBuilder
    private var linesTabContent: some View {
        if let pageId = effectivePageId ?? effectiveDocument?.id {
            ReaderLinesView(documentId: pageId, zoom: webZoom, onPinchZoom: { webZoom = $0 })
        } else {
            readerEmptyState
        }
    }

    /// Where the readers disagree (#5665): the page's words tinted by agreement.
    @ViewBuilder
    private var disagreementTabContent: some View {
        if let pageId = effectivePageId ?? effectiveDocument?.id {
            ReaderDisagreementView(pageId: pageId)
        } else {
            readerEmptyState
        }
    }

    /// Notes tab — the human reading layer. A sub-mode toggle (#3513) switches
    /// between anchored **Marks** (highlights / notes / bookmarks via the shared
    /// `AnnotationsInspectorPane`) and free-text document **Notes** (NoteStore
    /// via `DocumentNotesTab`), so both loose notes and page-anchored marks live
    /// under one tab.
    @ViewBuilder
    private var notesTabContent: some View {
        if let doc = effectiveDocument {
            VStack(spacing: 0) {
                Picker("Notes mode", selection: notesModeBinding) {
                    ForEach(ReaderNotesMode.allCases) { mode in
                        Label(mode.title, systemImage: mode.icon)
                            .help(mode.help)
                            .tag(mode)
                    }
                }
                .pickerStyle(.segmented)
                .labelStyle(.titleAndIcon)
                .fixedSize()
                .padding(.horizontal, 8)
                .padding(.vertical, 4)
                .accessibilityIdentifier("readerNotesMode")

                Divider()

                switch notesMode {
                case .annotations:
                    AnnotationsInspectorPane(
                        document: doc,
                        annotations: annotationStore?.annotations ?? [],
                        focused: focusedAnnotation
                    )
                    .task(id: doc.id) {
                        await annotationStore?.loadAnnotations(for: annotationScope(for: doc), force: true)
                    }
                case .notes:
                    DocumentNotesTab(document: doc)
                }
            }
        } else {
            readerEmptyState
        }
    }

    private func annotationScope(for doc: Document) -> AnnotationScope {
        switch doc.docType {
        case .folder: return .folder(doc.id)
        case .page: return .page(doc.id)
        default: return .document(doc.id)
        }
    }

    /// A workflow node's run log — Reader content for `.workflow` (#4705
    /// increment 2, spec Q2). Three states, panes never collapse or go
    /// blank: still fetching the full `Workflow` (`loadReaderWorkflow()`,
    /// needed because `WorkflowStore.workflows` is the lightweight
    /// `WorkflowSidebarItem` list only) shows a spinner; loaded shows
    /// `WorkflowOutputLog`, which has its OWN honest "No output yet" state
    /// when nothing has run; a failed/not-yet-loaded fetch falls back to the
    /// old honest empty state rather than a silent blank.
    @ViewBuilder
    private func workflowRunLogContent(_ doc: Document) -> some View {
        if let workflow = readerWorkflow, workflow.id == doc.id {
            WorkflowOutputLog(workflow: workflow)
        } else if isLoadingReaderWorkflow {
            ProgressView("Loading workflow…")
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(Color(.textBackgroundColor))
        } else {
            workflowNodeEmptyState(doc)
        }
    }

    /// A workflow node's honest FALLBACK empty state (Daniel, 2026-08-29,
    /// repurposed #4705 increment 2): reached only when the run-log fetch
    /// has not produced a workflow (never mid-load — that's the spinner
    /// above). No longer offers "Open in Workflow Editor" (dropped, spec
    /// `m2p.workflow-reader-is-run-log`): the editor is ALREADY beside this
    /// pane in Source/Preview for the exact same selection — the button
    /// pointed at a surface that is already on screen, independent of
    /// whether THIS pane's own fetch happened to succeed.
    private func workflowNodeEmptyState(_ doc: Document) -> some View {
        ContentUnavailableView {
            Label("Workflows Have No Transcript", systemImage: "arrow.triangle.branch")
        } description: {
            Text("\(DocumentTitle.displayName(for: doc)) is a workflow, not a document — there is no page text to read.")
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color(.textBackgroundColor))
        .accessibilityIdentifier("readerWorkflowNodeEmptyState")
    }

    private var readerEmptyState: some View {
        PaneEmptyState.reader.view
            .background(Color(.textBackgroundColor))
    }

    /// The in-reader find bar (#4338), hosted by the shared `PaneFilterBar`
    /// (top edge on Mac, bottom on touch — #4362): query field, "n of m"
    /// status, previous/next match, clear. The query and current match drive
    /// the shared WebKit surface's CSS-highlight finder; the surface reports
    /// the match count back.
    @ViewBuilder
    var readerFindBar: some View {
        // The app's one filter field (#7102), not a field of the Reader's own: its glyph, its font, its clear button.
        PaneFilterField(
            text: Binding(
                get: { searchState.query },
                // Emptied (the field's clear button, or the text deleted): the find ends, its highlights with it.
                set: { text in if text.isEmpty { searchState.dismiss() } else { searchState.query = text } }
            ),
            prompt: "Find in document",
            accessibilityID: "readerFindField"
        )
        .onSubmit { searchState.next() }
        .frame(minWidth: 90, maxWidth: 360)

        if !searchState.query.isEmpty {
            Text(searchState.statusText)
                .font(.caption)
                .foregroundStyle(.secondary)
                .monospacedDigit()
            Button {
                searchState.previous()
            } label: {
                Image(systemName: ToolbarSymbols.findPrevious)
                    .readerIconTarget()
            }
            .buttonStyle(.plain)
            .disabled(searchState.matchCount == 0)
            .help("Previous match")
            .accessibilityLabel("Previous match")
            Button {
                searchState.next()
            } label: {
                Image(systemName: ToolbarSymbols.findNext)
                    .readerIconTarget()
            }
            .buttonStyle(.plain)
            .disabled(searchState.matchCount == 0)
            .help("Next match")
            .accessibilityLabel("Next match")
        }
        Spacer(minLength: 0)
        // The bar's Metadata menu (`PaneMetadataButton`, every bar's): the transcription font, which left the pane
        // menu's Pane Options (#7103).
        PaneMetadataButton { TranscriptionFontMenu() }
    }

    /// The page children of the document this reader shows, live from the store.
    /// Page children live in `childrenCache` (the sidebar's cache) and, when the
    /// parent folder is the selection, in `currentDocuments` — read both so the
    /// per-page progress works from either surface (#4357).
    var readerPageChildren: [Document] {
        guard let doc = effectiveDocument else { return [] }
        let parentId = (doc.docType == .page ? doc.parentId : doc.id) ?? doc.id
        let cached = documentStore.childrenCache[parentId] ?? []
        let selected = documentStore.currentDocuments.filter { $0.parentId == parentId }
        var seen = Set<String>()
        return (cached + selected).filter { seen.insert($0.id).inserted }
    }

    /// Pages a run is writing right now — the run's target set via the store's
    /// existing busy state (#4295), not a second notion of "working" (#4357).
    var busyReaderPageNumbers: Set<Int> {
        ReaderPageProgress.busyPageNumbers(children: readerPageChildren) { pageId in
            documentStore.isDocumentBusy(pageId)
        }
    }

    /// Live text for the pages a run has touched, patched into the reader in
    /// place — never a reload (#4357).
    var readerPageContentPatches: [Int: String] {
        ReaderPageProgress.livePageContent(
            children: readerPageChildren,
            pages: ReaderPageProgress.trackedPages(
                alreadyTracked: trackedRunPages,
                busy: busyReaderPageNumbers
            )
        )
    }

    /// What this reader currently shows, for the highlight-layer precedence
    /// (#4355). `showsPageImage` is the Preview pane's business and is not yet
    /// plumbed across panes, so the geometry-mirroring arm stays dormant here.
    var readerVisibleSplit: ReaderVisibleSplit {
        ReaderVisibleSplit(
            showsTranscript: readerTab == .page,
            showsKnowledge: readerTab == .knowledge,
            isFinding: !searchState.query.isEmpty
        )
    }

    /// The claim to tint, or nil when another layer owns the surface. While find
    /// is running, the knowledge tint stands down: the same visual surface must
    /// not mean "match" and "claim" at once (#4355).
    var highlightedClaimId: String? {
        guard ReaderHighlightPrecedence.isVisible(.entityClaim, in: readerVisibleSplit) else {
            return nil
        }
        return kgFocusState.focusedClaimId ?? claimFocusState.selectedClaimId
    }

    /// The shared WebKit surface, driven by an explicit tab. The Page tab passes
    /// `.transcript` (the assembled multi-page transcript) and the Knowledge tab
    /// passes its viz sub-mode — one WKWebView, two readings of the same document.
    /// The document id the surface would render for the current
    /// `effectiveDocument` — a page maps to its parent, everything else to
    /// itself. Exposed so `pageTabContent` can verify a multi-page filter
    /// belongs to the document about to be rendered.
    var effectiveKGDocumentId: String? {
        guard let doc = effectiveDocument else { return nil }
        return Self.kgDocumentId(for: doc)
    }

    /// A page maps to its parent; a REGION node (a zone carrying
    /// `regionInParent` — a diary entry, a segment) maps to its parent too
    /// (Daniel, 2026-08-29): a region-scoped reader shows ALL regions of that
    /// view through the one WebKit renderer, so the view is OF the parent.
    static func kgDocumentId(for doc: Document) -> String {
        guard let parentId = doc.parentId else { return doc.id }
        return (doc.docType == .page || doc.regionInParent != nil) ? parentId : doc.id
    }

    @ViewBuilder
    func surfaceView(tab: KGSurfaceTab, pageIds: [String] = []) -> some View {
        if let doc = effectiveDocument,
           let libraryPath = apiClient.currentLibraryPath, !libraryPath.isEmpty {
            // A single selected REGION asks for the region's OWN id: the
            // engine re-anchors the view to the parent and lists the whole
            // cohort — same page, same output type — so one region selected
            // reads as ALL its sibling regions (Daniel, 2026-08-29). A
            // multi-selection (`pageIds`) anchors on the parent and filters.
            let kgDocId = (pageIds.isEmpty && doc.regionInParent != nil)
                ? doc.id
                : Self.kgDocumentId(for: doc)
            DocumentKGSurface(
                documentId: kgDocId,
                documentScope: doc.docType == .page ? .page : .folder,
                libraryPath: libraryPath,
                pageIds: pageIds,
                // The representation switcher applies to the PAGE reading of
                // the document; the knowledge sub-modes read the live graph.
                // The artifact lens outranks the representation switcher
                // (Daniel, 2026-08-30): the SAME WebKit renderer reads one
                // named artifact via the "artifact:<id>" channel — tables
                // parse, translations read as prose, split panes each hold
                // their own.
                representation: tab == .transcript
                    ? (artifactLens.map { "artifact:\($0.artifactId)" } ?? readerRepresentation)
                    : nil,
                selectedEntityId: kgFocusState.focusedEntityId,
                selectedClaimId: highlightedClaimId,
                activePageNumber: effectivePageNumber,
                activePageId: effectivePageId,
                pageCount: effectivePageCount,
                onPageSelected: isPinned ? { _ in } : onPageSelected,
                scrollSync: scrollSync,
                zoom: webZoom,
                onPinchZoom: { webZoom = $0 },
                externalActiveTab: tab,
                // Only the Knowledge tab owns the sub-mode. A tab change published
                // while the transcript is showing must not silently rewrite it.
                onTabSelected: { newTab in
                    if tab != .transcript { activeTab = newTab }
                },
                document: doc,
                // In-reader find (#4338): 0-based select index for the JS side.
                searchQuery: searchState.query,
                searchSelectionIndex: searchState.currentIndex - 1,
                onSearchMatchCount: { count in searchState.recordMatches(count) },
                // Per-document work shown in place (#4357): the run's pages get
                // a spinner, and their text lands live.
                busyPageNumbers: busyReaderPageNumbers,
                pageContentPatches: readerPageContentPatches
            )
        } else {
            readerEmptyState
        }
    }
}
