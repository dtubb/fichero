import SwiftUI

extension DocumentInspector {
    // Tab content for the selected tab. One arm per inspector tab; complexity
    // scales with the (intentionally flat) tab list, not nested branching.
    @ViewBuilder func tabContent(for doc: Document, selectedTab: InspectorTab) -> some View {
        switch selectedTab {
        case .content:
            contentTab(for: doc)
        case .artifacts:
            ArtifactsInspectorPane(document: doc)
        case .annotations:
            DocumentInspectorAnnotationsTab(document: doc)
        case .notes:
            DocumentNotesTab(document: doc)
        case .interpretations:
            withInspectorBar(doc) { DocumentInterpretationsTab(document: doc) }
        case .entities:
            withInspectorBar(doc) { entitiesTab(for: doc) }
        case .knowledgeGraph:
            knowledgeGraphTab(for: doc)
        case .citations:
            CitationsInspectorPane(document: doc)
        case .related:
            withInspectorBar(doc) {
                DocumentInspectorRelatedTab(
                    document: doc,
                    onNavigateToSource: onNavigateToSource
                )
            }
        case .edits:
            withInspectorBar(doc) { editsTab(for: doc) }
        case .info:
            withInspectorBar(doc) { infoTab(for: doc) }
        }
    }

    /// EVERY inspector sub-pane carries the shared bottom mini toolbar
    /// (Daniel, 2026-08-23: "sometimes has one, sometimes doesn't, different
    /// heights — should be consistent"). Panes with their own bar (Artifacts,
    /// Notes, Annotations, KG, Citations) keep it; the rest get this shell
    /// with no status line: the head and toolbar already name the selection
    /// (`panes.chrome.bars-do-not-name-the-selection`, owner 2026-11-13).
    @ViewBuilder
    private func withInspectorBar<C: View>(_ doc: Document, @ViewBuilder _ content: () -> C) -> some View {
        VStack(spacing: 0) {
            content()
            InspectorBottomMiniToolbar(statusText: "") {
                EmptyView()
            }
        }
    }

    @ViewBuilder
    private func contentTab(for doc: Document) -> some View {
        // Source section = a Content / Outline mode toggle (#3440). The native
        // document Outline is a hierarchy mode within Source, not a new tab.
        // A selected folder's Source is the folder's own, not its first file's (#5300).
        // It draws its own bar, Metadata · Filter for the mode shown (`panes.chrome.one-filter-pattern`).
        SourceSectionView(document: doc)
    }

    @ViewBuilder
    private func entitiesTab(for doc: Document) -> some View {
        DocumentInspectorEntitiesTab(
            document: doc,
            documentId: doc.id,
            selectedEntityId: kgFocusState.focusedEntityId,
            onEntitySelect: { entityId in
                kgFocusState.focusEntity(entityId: entityId)
            }
        )
    }

    @ViewBuilder
    private func knowledgeGraphTab(for doc: Document) -> some View {
        // No outer ScrollView — KnowledgeGraphInspectorSection owns its own
        // scroll + pinned bottom mini-toolbar (#3461).
        KnowledgeGraphInspectorSection(
            documentId: doc.id,
            documentScope: doc.docType == .page ? .page : .folder,
            entityService: entityService,
            artifactService: artifactService,
            kgCurationService: kgCurationService,
            onNavigateToSource: onNavigateToSource,
            onClaimSelect: { claimId, claimText, sourceDocId, pageLabel, charStart, charEnd in
                // Direct observable call — no NotificationCenter round-trip
                // (#3034). Passes the full payload the old .claimSelectedInInspector
                // bus carried but the ContentView handler dropped (it forwarded
                // only claimId), so the other panes now get text/source/range too.
                claimFocusState.selectClaim(
                    claimId: claimId,
                    claimText: claimText,
                    sourceDocumentId: sourceDocId,
                    pageLabel: pageLabel,
                    charStart: charStart,
                    charEnd: charEnd
                )
            }
        )
    }

    @ViewBuilder
    private func editsTab(for doc: Document) -> some View {
        if doc.fileType == .image || doc.fileType == .pdf || doc.docType == .page {
            DocumentInspectorImageEditsTab(document: doc)
        } else {
            Text("Edits are available for images and PDF pages.")
                .font(.subheadline)
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .center)
                .padding()
        }
    }

    @ViewBuilder
    // Kept for switch exhaustiveness — `.info` is no longer a selectable tab (#3876,
    // folded into SourceSectionMode). Delegates to the one shared Info body so there
    // is no divergent copy.
    private func infoTab(for doc: Document) -> some View {
        SourceInfoView(document: doc)
    }
}

private struct DocumentInspectorImageEditsTab: View {
    let document: Document

    @Environment(APIClient.self) private var apiClient
    @Environment(StorageService.self) private var storageService
    @State private var model = ImageEditorModel()

    /// Optional: the inspector column does not inherit the window's environment (#4703).
    @Environment(DocumentStore.self) private var documentStore: DocumentStore?
    @State private var showThroughFailure: String?

    var body: some View {
        VStack(spacing: 0) {
            if let documentStore, ShowThroughOnly.isMarked(document) {
                ShowThroughPageRow(
                    page: document, documents: documentStore.currentDocuments, store: documentStore, failure: $showThroughFailure)
                    .padding(10)
            }
            if model.isBusy {
                ProgressView()
                    .controlSize(.small)
                    .padding(.top, 10)
            }

            ImageEditChainPanel(
                chain: model.chain,
                isBusy: model.isBusy,
                selectedStepIndex: Binding(
                    get: { model.selectedStepIndex },
                    set: { model.selectedStepIndex = $0 }
                ),
                onRemove: { index in Task { await model.removeOperation(at: index) } },
                onReset: { Task { await model.resetAll() } },
                onRotate: { angle in Task { await model.rotate(by: angle) } },
                onStraighten: { Task { await model.straighten() } },
                onEnhance: { brightness, contrast, sharpen, auto in
                    Task { await model.enhance(brightness: brightness, contrast: contrast, sharpen: sharpen, autoLevels: auto) }
                },
                onCrop: { left, top, width, height in
                    Task { await model.crop(left: left, top: top, width: width, height: height) }
                },
                onRemoveBackground: { Task { await model.removeBackground() } },
                onFuzzyClean: { Task { await model.fuzzyClean() } },
                onSegment: { Task { await model.segment() } },
                // In-place step editing (2026-09-02): without this wiring the
                // Inspector's steps panel fell back to remove-and-append,
                // which re-ordered the chain (the editor host already wires
                // it — the two panels must behave identically).
                onUpdateStep: { index, params in
                    Task { await model.updateOperation(at: index, params: params) }
                }
            )
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        }
        .task(id: document.id) {
            // Evict the storage-display cache after each edit so the Preview
            // canvas re-fetches the edited bytes (#3593) — same hook the
            // Preview-hosted editor uses (ImageEditorView). Set BEFORE the
            // configure so an edit committed during the first load still
            // evicts.
            model.onEditApplied = { [storageService] id in
                storageService.invalidateImageCache(for: id)
            }
            await model.configure(
                apiClient: apiClient,
                documentId: document.id,
                epoch: storageService.imageEpoch(for: document.id),
                // This facet draws the STEP LIST, never the picture — the
                // canvas beside it owns the pixels.
                loadsPreviews: false
            )
        }
        // An edit committed on the CANVAS (the toolbar's rotate, crop, enhance)
        // never touched this model, so the step list sat empty while the image
        // changed under it (Daniel, 2026-09-03). The storage epoch is the one
        // signal both models share; a bump means "somebody edited this
        // document" and the list re-fetches.
        .onChange(of: storageService.imageEpoch(for: document.id)) { _, epoch in
            Task { await model.syncIfExternallyEdited(epoch: epoch) }
        }
    }
}
