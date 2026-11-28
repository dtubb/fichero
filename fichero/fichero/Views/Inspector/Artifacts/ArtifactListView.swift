import SwiftUI

/// A native `List(selection:)` of artifacts (#2003, EPIC #2002).
///
/// Replaces the "stacked text boxes" overview: each row is a *lightweight*
/// summary (type icon + title + provider/model + a small version/reviewed
/// badge), NOT the artifact's full content. Selecting a row drives the shared
/// `FocusedArtifact`, which the detail view (inline and detached window)
/// observes — so the detail "follows selection".
///
/// Conventions honoured:
/// - Native `List(selection:)`, not a hand-rolled `VStack` of tappable rows,
///   so single-click selection, keyboard arrows, and multi-window selection
///   sync all come for free (and we don't fight `List` with custom gestures —
///   see the `no-wholesale-list-rerender` rule).
/// - Semantic system fonts only (`.body`, `.caption`), so rows scale with the
///   system text size.
/// - Rows key off the stable `Artifact.id`, so a single artifact's update
///   re-renders that row in place rather than reloading the whole list.
struct ArtifactListView: View {
    /// The reactive data source — the document-scoped store (#1997). The list
    /// reads `store.items`; it never fetches independently.
    let store: ArtifactStore
    let inspectedDocument: Document
    let documentsById: [String: Document]

    /// Shared selection holder the rows write to.
    @Bindable var focused: FocusedArtifact

    /// Open the selected artifact in a separate, draggable window. `nil` hides
    /// the affordance (e.g. if a host doesn't support the detached scene).
    var onOpenInWindow: (() -> Void)?

    /// Translate the inspected document into a language, from the row context
    /// menu (#3426). `nil` hides the affordance. Document-scoped, not per-artifact
    /// — the menu is labelled "Translate Document" to make that clear.
    var onTranslate: ((TranslationLanguage) -> Void)?

    /// Native multi-selection set the `List` drives (#2519). Single-click selects
    /// one (and the detail follows via `focused`); ⇧/⌘-click extend; ⌫ / the
    /// context-menu "Delete" remove the whole selection. Kept in sync with the
    /// shared `focused` id below so detail-follow and multi-window selection
    /// still work — we don't fight `List(selection:)` with custom gestures.
    /// Optional: "Set as Document Content" needs the write seam; the list
    /// renders fine without it (detached windows may not inject it).
    @Environment(DocumentStore.self) private var documentStore: DocumentStore?
    /// Optional deliberately: artifact lists also render in detached windows
    /// whose scenes may not inject the workflow store — there the step
    /// identifier (r1) shows instead of its label, which is degraded, not
    /// wrong.
    @Environment(WorkflowStore.self) private var workflowStore: WorkflowStore?

    @State private var selectedIDs: Set<String> = []
    @State private var collapsedGroups: Set<ArtifactKindGroup> = []
    /// The page's orders and flows, for the Layout and Orders group, and the sheet a click on them opens.
    @Environment(ReadingOrderService.self) private var readingOrderService: ReadingOrderService?
    @State private var ordersModel = ManageOrdersModel(orders: [])
    @State private var ordersStore: ReadingOrderStore?
    @State private var managingOrders = false
    @State private var artifactsToDelete: [Artifact] = []
    @State private var showingDeleteConfirmation = false
    /// The engine's reason a delete left something in place (#5066), shown rather than dropped.
    @State private var deleteRefusal: String?

    /// Resolve a workflow id to its display name for run-group headers.
    /// `nil` (or an unresolved id) falls back to a generic "Workflow Run".
    var workflowNameForId: ((String) -> String?)?

    /// Groups by kind (`inspector.artifacts-grouped-by-kind`, #7109): Readings and Transcriptions, Layout and
    /// Orders, Knowledge, Exports, Other. The run grouping (#4319) stays in `ArtifactRunGrouping` for the Reader's menu.
    private var kindSections: [ArtifactKindGroup.Section] {
        ArtifactKindGroup.sections(from: store.items)
    }

    /// The page's orders and flow continuations, shown under Layout and Orders; a click opens the sheet.
    private var layoutLines: [String] { ordersModel.outlineLines }

    private var groupsShown: [ArtifactKindGroup] {
        ArtifactKindGroup.allCases.filter { group in
            kindSections.contains { $0.group == group } || (group == .layout && !layoutLines.isEmpty)
        }
    }

    var body: some View {
        List(selection: $selectedIDs) {
            ForEach(groupsShown) { group in
                Section(isExpanded: Binding(
                    get: { !collapsedGroups.contains(group) },
                    set: { open in if open { collapsedGroups.remove(group) } else { collapsedGroups.insert(group) } }
                )) {
                    ForEach(kindSections.first { $0.group == group }?.artifacts ?? []) { artifact in
                        row(for: artifact)
                    }
                    if group == .layout {
                        ForEach(layoutLines, id: \.self) { line in
                            Button(line) { managingOrders = true }.buttonStyle(.plain)
                        }
                    }
                } header: {
                    let count = (kindSections.first { $0.group == group }?.count ?? 0) + (group == .layout ? layoutLines.count : 0)
                    Text("\(group.rawValue) (\(count))").font(.caption).foregroundStyle(.secondary)
                }
            }
        }
        .listStyle(.inset)
        .task(id: inspectedDocument.id) { await loadOrders() }
        .sheet(isPresented: $managingOrders, onDismiss: { Task { await loadOrders() } }, content: {
            if let ordersStore { ManageOrdersSheet(documentId: inspectedDocument.id, store: ordersStore) }
        })
        .overlay {
            if store.items.isEmpty {
                emptyState
            }
        }
        #if os(macOS)
        .onDeleteCommand(perform: promptDeleteSelection)
        #endif
        .alert("Delete Artifacts?", isPresented: $showingDeleteConfirmation) {
            Button("Cancel", role: .cancel) {}
            Button("Delete", role: .destructive) {
                let selection = artifactsToDelete
                Task { await deleteArtifacts(selection) }
            }
        } message: {
            Text(deletionPrompt)
        }
        .alert("Couldn't Delete", isPresented: Binding(
            get: { deleteRefusal != nil }, set: { if !$0 { deleteRefusal = nil } }
        )) {
            Button("OK", role: .cancel) {}
        } message: {
            Text(deleteRefusal ?? "")
        }
        .onAppear {
            // Seed the multi-selection from whatever the shared focus already holds.
            if let id = focused.id { selectedIDs = [id] }
        }
        // Selection → shared focus: the detail follows a single selection; during
        // a multi-select (for delete) keep the last single focus rather than
        // jumping. The detached window reads the resolved snapshot, so resolve too.
        .onChange(of: selectedIDs) { _, ids in
            let newFocus = ArtifactSelection.focusedID(for: ids, current: focused.id)
            if newFocus != focused.id {
                focused.select(newFocus, in: store.items)
            } else {
                focused.resolve(in: store.items)
            }
        }
        // Shared focus → selection: another window (or the detail) changing the
        // focus reflects here. Guard prevents a feedback loop with the above.
        .onChange(of: focused.id) { _, id in
            if let id, !selectedIDs.contains(id) {
                selectedIDs = [id]
            }
            focused.resolve(in: store.items)
        }
        // And keep the snapshot current when the store reloads (workflow re-run,
        // live edit echoed back) without the selection id itself changing.
        .onChange(of: store.items) { _, items in
            focused.resolve(in: items)
        }
        // Warm the step-label cache for every workflow these artifacts came
        // from, so subtitles can say "Review 3 — Final Layer" instead of "r3".
        // Keyed on the id set: reloading the same artifacts refetches nothing,
        // and the store's own cache makes repeats free.
        .task(id: artifactWorkflowIds) {
            guard let workflowStore else { return }
            for workflowId in artifactWorkflowIds {
                await workflowStore.loadSteps(for: workflowId)
            }
        }
    }

    private func loadOrders() async {
        guard let readingOrderService, inspectedDocument.docType == .page else { return }
        let ordersStore = ordersStore ?? ReadingOrderStore(transport: readingOrderService)
        self.ordersStore = ordersStore
        try? await ordersStore.load(documentId: inspectedDocument.id)
        ordersModel.orders = ordersStore.orders
        ordersModel.flows = (try? await readingOrderService.flowContinuations(documentId: inspectedDocument.id))
            ?? ManageOrdersModel.Flows()
    }

    /// The distinct workflows the listed artifacts were produced by, sorted so
    /// the `.task(id:)` key is stable across re-renders.
    private var artifactWorkflowIds: [String] {
        Array(Set(store.items.compactMap(\.workflowId))).sorted()
    }

    /// Plain-click select. `.modifiers([])` keeps ⌘/⇧ clicks with the List's
    /// own multi-select on macOS; iOS has no click modifiers (or the API).
    private func plainSelectTap(_ artifactID: String) -> some Gesture {
        #if os(macOS)
        return TapGesture(count: 1).modifiers([]).onEnded { selectedIDs = [artifactID] }
        #else
        return TapGesture(count: 1).onEnded { selectedIDs = [artifactID] }
        #endif
    }

    /// One selectable row, tagged by artifact id, with an "Open in Window"
    /// context action. Extracted from the `ForEach` body so each expression
    /// stays cheap for the type-checker.
    @ViewBuilder
    private func row(for artifact: Artifact) -> some View {
        ArtifactRow(
            artifact: artifact,
            provenance: ArtifactProvenance.display(
                for: artifact,
                inspectedDocument: inspectedDocument,
                documentsById: documentsById,
                // "Review 3 — Final Layer" instead of "r3": the node label
                // from the workflow's graph, via the store's step cache.
                stepLabelResolver: { workflowId, stepName in
                    workflowStore?.steps(for: workflowId)?
                        .first { $0.id == stepName }?.label
                }
            )
        )
            .tag(artifact.id)
            // Row target BEFORE the gestures (#4386). `inspectorListRowTarget()`
            // is what widens the row to full width and sets its hit shape;
            // anything attached before it claims only the label's own bounds,
            // which sit left of centre in a wide row. `DocumentInspectorEntitiesTab`
            // already had this order — these two did not.
            .inspectorListRowTarget()
            .draggable(LibraryItemDrag(
                kind: .artifact,
                id: artifact.id,
                documentId: artifact.documentId,
                text: artifact.content?.isEmpty == false
                    ? artifact.content ?? artifact.artifactTypeDisplayName
                    : artifact.artifactTypeDisplayName,
                name: artifact.artifactTypeDisplayName
            ))
            // simultaneousGesture, NOT onTapGesture (Daniel, 2026-08-21: "I
            // cannot click on artifact, except by clicking on space beside
            // name"): a plain double-tap recognizer CLAIMS single clicks over
            // the label while ruling out a double, so List selection only
            // survived on the row margin. Simultaneous lets the single click
            // select while the double still opens the window.
            .simultaneousGesture(TapGesture(count: 2).onEnded {
                guard let onOpenInWindow else { return }
                focused.select(artifact.id, in: store.items)
                onOpenInWindow()
            })
            // Plain-click fallback ON THE LABEL (Daniel, 2026-08-25: "you
            // can't just click on the name, you have to click to the left") —
            // the sidebar's cure for the same disease: over the label the
            // drag machinery claims the press and List selection never
            // commits; the margin worked because nothing contested it there.
            // Plain clicks only — modifier clicks stay with the List so
            // ⌘/⇧ multi-select keeps working.
            .simultaneousGesture(plainSelectTap(artifact.id))
            .contextMenu {
                runWorkflowMenuItem(artifact)
                if let onOpenInWindow {
                    Button("Open in Window") {
                        focused.select(artifact.id, in: store.items)
                        onOpenInWindow()
                    }
                }
                // "Replace content for that item" (Daniel, 2026-08-25): the
                // reviewed transcription an artifact holds becomes the
                // document's page_content — the same seam the content editor
                // uses, so the user-edit marker stamps and later workflow
                // runs never clobber the choice.
                if artifact.content?.isEmpty == false {
                    Button("Set as Document Content") {
                        let content = artifact.content ?? ""
                        let targetId = artifact.documentId
                        Task { @MainActor in
                            _ = try? await documentStore?.documentService.updateDocument(
                                targetId, pageContent: content
                            )
                            await documentStore?.refresh()
                        }
                    }
                }
                Button("Delete", role: .destructive) {
                    // Right-clicking a row outside the selection acts on that row;
                    // right-clicking within a multi-selection acts on the whole set.
                    let targets = selectedIDs.contains(artifact.id)
                        ? ArtifactSelection.resolve(selectedIDs, in: store.items)
                        : [artifact]
                    confirmDelete(targets)
                }
                translateMenuItems()
            }
    }

    /// A door to the run the workflow bar already knows how to do (Daniel,
    /// 2026-09-03: "even better, let me run a workflow on it") — NOT a second
    /// run pipeline. Aiming the bar IS the whole action: the bar is still
    /// where the workflow and its models get chosen, with the subject chip
    /// now naming this artifact and what produced it.
    private func runWorkflowMenuItem(_ artifact: Artifact) -> some View {
        Button("Run Workflow on This") {
            focused.pinForRun(artifact.id, documentId: artifact.documentId, in: store.items)
        }
    }

    /// The "Translate Document" contextual submenu (#3426). Shared by the row
    /// context menu and the empty-state, so a document with zero artifacts can
    /// still be translated (that is exactly when you translate to CREATE one).
    @ViewBuilder
    private func translateMenuItems() -> some View {
        if let onTranslate {
            Divider()
            Menu("Translate Document") {
                ForEach(TranslationLanguage.common) { lang in
                    Button(lang.name) { onTranslate(lang) }
                }
            }
        }
    }

    // MARK: - Multi-select delete (#2519)

    private var deletionPrompt: String {
        let count = artifactsToDelete.count
        return count == 1
            ? "Delete this artifact? This can't be undone."
            : "Delete \(count) artifacts? This can't be undone."
    }

    private func promptDeleteSelection() {
        confirmDelete(ArtifactSelection.resolve(selectedIDs, in: store.items))
    }

    private func confirmDelete(_ targets: [Artifact]) {
        guard !targets.isEmpty else { return }
        artifactsToDelete = targets
        showingDeleteConfirmation = true
    }

    private func deleteArtifacts(_ targets: [Artifact]) async {
        guard !targets.isEmpty else { return }
        if await store.delete(targets) > 0 {
            deleteRefusal = store.deleteRefusal ?? "Fichero Server refused."
        }
        // Drop the deleted ids from the selection; clear focus if it was deleted.
        let deletedIDs = Set(targets.map(\.id))
        selectedIDs.subtract(deletedIDs)
        if let id = focused.id, deletedIDs.contains(id) {
            focused.select(selectedIDs.first, in: store.items)
        }
        artifactsToDelete = []
    }

    private var emptyState: some View {
        // Standardized on ContentUnavailableView (#3039).
        ContentUnavailableView(
            "No artifacts yet",
            systemImage: "sparkles",
            description: Text("Run a workflow to generate transcriptions, catalogues, or summaries.")
        )
        // Right-click still offers Translate so an artifact-less document can be
        // translated to create its first artifact (#3426).
        .contextMenu { translateMenuItems() }
    }
}

/// Pure selection helpers for the artifacts browser (#2519), factored out so the
/// "delete acts on the FULL selection" and "detail follows a single selection"
/// rules are unit-testable without a `List`.
enum ArtifactSelection {
    /// The artifacts a selection set refers to, in `items` order. Ids not present
    /// in `items` (already deleted, stale) are dropped; an empty set → `[]`.
    static func resolve(_ ids: Set<String>, in items: [Artifact]) -> [Artifact] {
        items.filter { ids.contains($0.id) }
    }

    /// The id the detail should focus for a given selection: the sole element of
    /// a single selection, `nil` when empty, and the unchanged `current` while
    /// 2+ rows are multi-selected (so the detail doesn't jump during a batch
    /// delete).
    static func focusedID(for selection: Set<String>, current: String?) -> String? {
        if selection.isEmpty { return nil }
        if selection.count == 1 { return selection.first }
        return current
    }
}

/// One lightweight artifact row — icon, title, provenance subtitle, and a
/// small trailing badge. Deliberately renders no content body (that's the
/// detail's job), so a long document's many artifacts stay scannable.
private struct ArtifactRow: View {
    let artifact: Artifact
    let provenance: ArtifactProvenanceDisplay

    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: artifact.artifactTypeIcon)
                .foregroundStyle(.secondary)
                .frame(width: 18)
            VStack(alignment: .leading, spacing: 1) {
                Text(title)
                    .font(.body)
                    .lineLimit(1)
                if let subtitle {
                    Text(subtitle)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                        .truncationMode(.middle)
                }
            }
            Spacer(minLength: 4)
            Text(artifact.createdAt, format: .relative(presentation: .named))
                .font(.caption2)
                .foregroundStyle(.tertiary)
                .lineLimit(1)
            if artifact.reviewed {
                Image(systemName: "checkmark.seal.fill")
                    .font(.caption)
                    .foregroundStyle(.green.opacity(0.7))
                    .help("Reviewed")
                    .accessibilityLabel("Reviewed")
            } else if let provider = artifact.provider, !provider.isEmpty {
                // AI-generated and not yet human-reviewed — mark it as an
                // instrument output, not vetted fact (#2151/#2152, #3325 step 4).
                Image(systemName: "sparkles")
                    .font(.caption2)
                    .foregroundStyle(.purple.opacity(0.7))
                    .help("AI-generated · not yet reviewed")
                    .accessibilityLabel("AI-generated, not reviewed")
            }
            if artifact.version > 1 {
                Text("v\(artifact.version)")
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                    .padding(.horizontal, 5)
                    .padding(.vertical, 1)
                    .background(.quaternary, in: Capsule())
            }
            if let translationBadgeLabel {
                Text(translationBadgeLabel)
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                    .padding(.horizontal, 5)
                    .padding(.vertical, 1)
                    .background(.quaternary, in: Capsule())
            }
        }
        .padding(.vertical, 2)
        .inspectorListRowTarget()
    }

    /// Title-cased artifact type (e.g. `key_people` → "Key People"). Matches
    /// `ArtifactPanel.title`.
    private var title: String {
        switch artifact.artifactType {
        case "translation":
            return "Translation"
        case "translation_review":
            return "Translation Review"
        default:
            return artifact.artifactType
                .split(separator: "_")
                .map { $0.prefix(1).uppercased() + $0.dropFirst() }
                .joined(separator: " ")
        }
    }

    private var subtitle: String? {
        provenance.rowSubtitle
    }

    private var translationBadgeLabel: String? {
        switch artifact.artifactType {
        case "translation":
            return "Translated"
        case "translation_review":
            return "Reviewed"
        default:
            return nil
        }
    }
}
