import SwiftUI

// MARK: - The preview pane's floating head (split for file_length)
//
// Restructured 2026-08-29 (Daniel, Preview.app as the model):
//   • pages ‹ › (with an up-to-parent step) sit LEFT of the breadcrumb,
//     inside the identity capsule;
//   • region show/hide + the renditions MENU sit top-right by the
//     breadcrumb, the reader's transcript/translation menu grammar;
//   • the head's PENCIL toggle slides the markup row out UNDER the head —
//     annotation overlays Preview, not a separate mode.

extension ContentView {
    /// The canvas pane's head + chrome plumbing, in one place (also keeps
    /// ContentView+DetailLayout under its file-length budget):
    /// the floating head (Daniel, 2026-08-23), the head ↔ canvas chrome seam,
    /// the outline fetch that feeds the crumbs, the quiet bar's ⓘ, and the
    /// edit-lens ↔ Edits-facet sync (all Daniel, 2026-08-29).
    func previewHeadPlumbing(
        around content: some View,
        pinnedPreviewDocument: Binding<Document?>
    ) -> some View {
        content
            .environment(previewChrome)
            .safeAreaInset(edge: .top, spacing: 0) {
                previewPaneHead(pinnedPreviewDocument: pinnedPreviewDocument)
            }
            // Mandate 1, consumer 1: the shown item's outline feeds the
            // head's crumb chain (entry → page → spread parents included).
            .task(id: detailDocument?.id) {
                if let id = detailDocument?.id {
                    await documentStore.loadOutline(for: id)
                }
            }
            // Quiet-bar info button: metadata lives in the inspector.
            .onReceive(
                NotificationCenter.default.publisher(for: .previewShowInfo)
            ) { _ in
                showInspectorSidebar.toggle()
            }
            // Multi-selection shows the stack — no pages/renditions to
            // serve, so a departing canvas's chrome must not linger.
            .onChange(of: browserSelection) { _, selection in
                if selection.count > 1 { previewChrome.reset() }
            }
            // Keep the head's lens honest when edit mode is entered from
            // the Inspector's Edits facet instead of the lens menu — and
            // OPEN the inspector when edit mode arrives (Daniel, 2026-08-30:
            // the edit history lives in the Edits facet, so entering edit
            // with the inspector closed hid the history entirely).
            .onChange(of: previewEditorTab) { _, tab in
                if tab == .edits && !showInspectorSidebar {
                    showInspectorSidebar = true
                }
                let lens: PreviewLens = (tab == .edits) ? .edit : .preview
                if previewLens != lens { previewLens = lens }
                // The Inspector's Edits facet is the Image mode; leaving it leaves Image.
                if tab == .edits { windowState.previewMode = .image } else if windowState.previewMode == .image {
                    windowState.previewMode = .read
                }
            }
    }

    /// Explicitly typed (the reader's type-checker rule applied here).
    /// `selectionIsFolder` dims the "Show folder as" section while the pane is not showing a folder.
    func previewSelector(selectionIsFolder: Bool) -> PaneKindSelector<PreviewWorkMode> {
        PaneKindSelector(
            kindTitle: SourcePane.name,
            kindIcon: ToolbarSymbols.previewPane,
            currentKind: .preview,
            // Read, Segments, Image (`source.editor.preview-has-three-modes`): the lens menu IS the mode. Only
            // Read where the shown thing has no segments to edit.
            lenses: previewChrome.canEditSegments ? PreviewWorkMode.allCases : [.read],
            lensTitle: { (mode: PreviewWorkMode) in mode.title },
            lensIcon: { (mode: PreviewWorkMode) in mode.icon },
            extraLensMenu: { AnyView(PreviewFolderViewMenuSection(selectionIsFolder: selectionIsFolder)) },
            lens: previewLensBinding
        )
    }

    /// Picking Edit ENTERS edit mode (Daniel, 2026-08-29): the lens writes the
    /// same per-window key the Inspector's Edits facet and EditorView already
    /// share, so the head, the inspector and the canvas cannot disagree.
    var previewLensBinding: Binding<PreviewWorkMode> {
        Binding(
            get: { windowState.previewMode },
            set: { mode in
                windowState.previewMode = mode
                // Image is the old Edit lens (the pixels); Read and Segments are the old Preview lens.
                previewLens = (mode == .image) ? .edit : .preview
                previewEditorTab = (mode == .image) ? .edits : .content
            }
        )
    }

    /// The library ancestry of the shown document as crumbs; empty when nothing is shown.
    func shownDocumentCrumbs(_ shown: Document?) -> [PaneCrumb] {
        guard let doc = shown else { return [] }
        let ancestry = libraryPathCrumbs(anchorId: doc.id, resolve: { documentStore.resolveDocument($0) })
        return ancestry.isEmpty ? [PaneCrumb(doc)] : ancestry.map(PaneCrumb.init)
    }

    /// The head's crumbs for the shown document, and the crumb one level above it (the spread a page came from).
    func previewHeadCrumbs(_ shown: Document?) -> (crumbs: [PaneCrumb], parent: PaneCrumb?) {
        var crumbs = shownDocumentCrumbs(shown)
        // The one-click return to the SPREAD a region/page-part came from
        // (Daniel, 2026-08-29: the crumb is orientation; this lives with the
        // paging controls). Present only when the shown document has a
        // navigable parent in its ancestry.
        let parentCrumb: PaneCrumb? = crumbs.count >= 2 ? crumbs[crumbs.count - 2] : nil
        // Breadcrumb honesty (Daniel, 2026-08-29): with N>1 items selected
        // the head must SAY so — the ancestry for context, then "N items" —
        // never present one document as if it were the whole selection.
        if browserSelection.count > 1 {
            if !crumbs.isEmpty { crumbs.removeLast() }
            crumbs.append(.multiSelection(count: browserSelection.count))
        } else if shown?.docType != .folder {
            crumbs += previewDetailCrumbs(shown)
        }
        return (crumbs, parentCrumb)
    }

    func previewPaneHead(pinnedPreviewDocument: Binding<Document?>) -> some View {
        // The crumb names what the preview SHOWS — the image / spread /
        // page / region itself, never the folder it lives in (Daniel,
        // 2026-08-23). Same resolution the content branches use.
        let shown = CanvasDocumentPolicy.documentForCanvas(
            selectedDocumentIds: browserSelection,
            documents: selectedDocuments,
            detailDocument: detailDocument,
            inspectorDocument: inspectorDocument
        ) ?? detailDocument
        let (crumbs, parentCrumb) = previewHeadCrumbs(shown)
        let selectionIsFolder = browserSelection.count <= 1 && shown?.docType == .folder
        // Tools slot retired 2026-08-30: the markup row graduated to the
        // WINDOW-level annotation bar (below the toolbar, above the workflow
        // bar) — annotation is not a preview-pane feature.
        return PaneHead<PreviewHeadSelectorGroup, PreviewHeadLensControls, EmptyView>(
            crumbs: crumbs,
            onClose: { setPaneVisible(.canvas, false) },
            isPinned: Binding(
                get: { PreviewPanePin.isPinned(pinned: pinnedPreviewDocument.wrappedValue) },
                set: { pin in pinnedPreviewDocument.wrappedValue = pin ? shown : nil }
            ),
            onCrumb: { PaneCrumb.reveal($0) },
            crumbChildren: { PaneCrumb.children(of: $0, in: documentStore) },
            crumbDragPayload: { crumb in
                paneCrumbDragPayload(crumb, store: documentStore, libraryId: windowState.libraryId)
            },
            selector: {
                PreviewHeadSelectorGroup(
                    selector: self.previewSelector(selectionIsFolder: selectionIsFolder),
                    chrome: self.previewChrome,
                    onUpToParent: parentCrumb.flatMap { (parent: PaneCrumb) -> (() -> Void)? in
                        guard parent.isNavigable, browserSelection.count <= 1 else { return nil }
                        // The same step as clicking the parent's crumb (#5633): one way to go there.
                        return { PaneCrumb.reveal(parent) }
                    }
                )
            },
            controls: {
                PreviewHeadLensControls(
                    chrome: self.previewChrome, documentId: browserSelection.count > 1 ? nil : shown?.id,
                    onEnterFullScreen: previewFullScreenAction(shown)
                )
            },
            tools: { EmptyView() },
            canSplit: previewPaneCanSplit,
            switchableRoots: PaneCrumb.otherLibraries(than: windowState.libraryId),
            // On a page the head's own viewfinder opens the page reader, which IS Focus on a Source page
            // (`panes.focus.any-pane-fills-the-screen`): one full-screen button, never two.
            showsFocusButton: previewFullScreenAction(shown) == nil
        )
        .environment(\.offersTranscriptionFont, true)
        // Full Screen, in the menu only (owner 2026-11-28), opens the page full screen as ⌃⌘R does.
        .environment(\.paneFullScreenAction, shown.flatMap { page in
            previewFullScreenAction(page).map { PaneFullScreenAction(id: page.id, run: $0) }
        })
    }

    /// The head's View Full Screen (#6560): the shown page or image in the full-window reader; nil where there is none.
    private func previewFullScreenAction(_ shown: Document?) -> (() -> Void)? {
        guard PreviewFullScreen.canEnter(shown: shown, selectionCount: browserSelection.count) else { return nil }
        return { enterImmersiveReading(showing: shown) }
    }

    /// What the page is showing past the page itself (owner 2026-11-10): the region selected on it, and the
    /// rendition on screen, as plain crumbs after the page: "Page 3 › Region 2 › Crop". Neither navigates.
    @MainActor
    private func previewDetailCrumbs(_ shown: Document?) -> [PaneCrumb] {
        var out: [PaneCrumb] = []
        if let shown, let region = selectedRegionName(on: shown.id) {
            out.append(PaneCrumb(id: "shown-region", title: region, icon: "rectangle.dashed", isNavigable: false))
        }
        // A page with one rendition has nothing to name: the menu is hidden then too.
        let names = previewChrome.renditionNames
        if names.count > 1, names.indices.contains(previewChrome.renditionIndex) {
            out.append(PaneCrumb(
                id: "shown-rendition", title: names[previewChrome.renditionIndex], icon: "photo", isNavigable: false
            ))
        }
        return out
    }

    /// "Region 2": the region the focused selection is in on this page (the one segment selected, or its nearest
    /// region), counted among the page's regions as every other surface counts them. Nil for none or for several.
    @MainActor
    private func selectedRegionName(on documentId: String) -> String? {
        guard let segmentService else { return nil }
        let store = SegmentStore.shared(for: segmentService)
        let ids = InspectorPath.selectedSegmentIds(
            selection: windowState.sharedRegionSelection, documentId: documentId, store: store
        )
        let segments = store.workingSegments(documentId: documentId)
        let byId = Dictionary(segments.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        let regions = Set(ids.compactMap { id -> String? in
            var cursor = byId[id]
            var hops = 0
            while let current = cursor, current.kind != "region", hops < 32 {
                cursor = current.parentSegmentId.flatMap { byId[$0] }
                hops += 1
            }
            return cursor?.kind == "region" ? cursor?.id : nil
        })
        guard regions.count == 1, let regionId = regions.first,
              let place = segments.filter({ $0.kind == "region" }).firstIndex(where: { $0.id == regionId }) else { return nil }
        return "Region \(place + 1)"
    }

    /// #4705 increment 2: routes through `PaneSurface.allowsSplit`, the ONE
    /// pure split policy — `.workflow` is the only mode today whose Preview
    /// rendition (`.workflowCanvas`) refuses a split (two `WorkflowEditor`s
    /// on one `editingWorkflow` would race their autosave tasks). #4882:
    /// reads `activeWorkflowItem`, not `viewMode` — a Library-driven active
    /// workflow mounts the SAME `WorkflowEditor` on the SAME
    /// `editingWorkflow` binding, so it needs the SAME split refusal.
    private var previewPaneCanSplit: Bool {
        if activeWorkflowItem != nil {
            return PaneSurface.workflowCanvas.allowsSplit
        }
        return true
    }
}
