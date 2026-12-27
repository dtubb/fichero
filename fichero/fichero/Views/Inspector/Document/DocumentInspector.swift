import FicheroAPIClient
import OSLog
import SwiftUI

private let entityInspectorArmLogger = Logger(subsystem: "app.fichero.fichero", category: "EntityInspectorArm")

/// Shared Tahoe glass-strip background for the inspector chrome strips (#3061 /
/// #2550): Liquid Glass on macOS/iOS, `.regularMaterial` on visionOS — mirrors
/// `MiniToolbar.body`. Applied as a TRAILING modifier so each strip's row content
/// is untouched (segment-selection styling, heights, and XCUITest a11y hooks stay
/// exactly as-is — this slice is visual-only).
private struct InspectorGlassStrip: ViewModifier {
    func body(content: Content) -> some View {
        #if os(visionOS)
        content
            .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 8))
        #else
        GlassEffectContainer {
            content
                .glassEffect(.regular, in: RoundedRectangle(cornerRadius: 8))
        }
        #endif
    }
}

extension View {
    /// Apply the inspector chrome-strip Tahoe glass treatment (#3061).
    func inspectorGlassStrip() -> some View {
        modifier(InspectorGlassStrip())
    }

    /// Make custom list rows behave like full-width native hit targets.
    func inspectorListRowTarget() -> some View {
        frame(maxWidth: .infinity, alignment: .leading)
            .contentShape(Rectangle())
    }
}

/// Shared bottom mini-toolbar shell for list-style inspector panes (#3414).
/// Keeps the glass treatment, fixed height, and left-status / right-actions
/// rhythm consistent while letting each pane supply its own native controls.
struct InspectorBottomMiniToolbar<Actions: View>: View {
    let statusText: String
    let actions: Actions

    init(statusText: String, @ViewBuilder actions: () -> Actions) {
        self.statusText = statusText
        self.actions = actions()
    }

    /// Whether the bar draws a status line: a count or state, never an empty one.
    static func showsStatus(_ text: String) -> Bool { !text.trimmingCharacters(in: .whitespaces).isEmpty }

    var body: some View {
        MiniToolbar {
            if Self.showsStatus(statusText) {
                Text(statusText)
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }

            Spacer()

            actions
        } trailing: {
            EmptyView()
        }
    }
}

/// Inspector panel showing document metadata and details
struct DocumentInspector: View {
    let document: Document?
    /// Click-through callback for KG entity rows: receives a source page
    /// document id; ContentView resolves it to the parent file and selects
    /// it so the user can read the source. Optional so the previews and
    /// any non-ContentView host still compile. (#833)
    var onNavigateToSource: ((String) -> Void)?

    @SceneStorage("inspectorSelectedTab") var selectedTab: InspectorTab = .content
    @Environment(DocumentStore.self) var documentStore
    @Environment(EntityService.self) var entityService
    @Environment(ClaimFocusState.self) var claimFocusState
    /// The observable data layer for claims (#5098: `entityArm` used to reach
    /// `LibraryManager.shared.globalLibrary?.claimStore` directly — the singleton
    /// reach the rule exists to stop, and exactly where a stale library reference
    /// would show as the wrong document's data). Optional for the same reason
    /// `EntityDigestView`'s is (#3300): a non-optional read traps in a host with
    /// no library open, and `entityArm`'s own comment already says it falls back
    /// to a direct fetch when there is none.
    @Environment(ClaimStore.self) var claimStore: ClaimStore?
    @State private var focusedArtifact = FocusedArtifact.shared
    /// Cross-view KG focus. Entity selection now routes into the Entities tab's
    /// lower detail pane instead of replacing the whole inspector. (#3400)
    @Environment(KGFocusState.self) var kgFocusState
    @Environment(EntityStore.self) var entityStore: EntityStore?

    var body: some View {
        Group {
            switch Self.inspectorArm(
                hasDocument: document != nil,
                focusedEntityId: kgFocusState.focusedEntityId
            ) {
            case .document:
                if let doc = document { documentDetail(doc) }
            case .entity:
                // No document is selected but an entity is focused (Entities
                // collection / Knowledge Graph mode). Show that entity rather
                // than "No selection". (spec: kg-entity-inspector, F2)
                if let entityId = kgFocusState.focusedEntityId {
                    entityArm(entityId)
                }
            case .empty:
                emptyState
            }
        }
        .frame(minWidth: 220, maxWidth: .infinity, maxHeight: .infinity)
        .environment(claimFocusState)
        .onChange(of: claimFocusState.selectedClaimId) { _, claimId in
            if claimId != nil {
                selectedTab = .knowledgeGraph
            }
        }
        .onChange(of: kgFocusState.focusedEntityId) { _, entityId in
            if entityId != nil {
                selectedTab = .entities
            }
        }
        .onChange(of: focusedArtifact.id) { _, _ in
            routeArtifactFocus()
        }
        .onChange(of: focusedArtifact.documentId) { _, _ in
            routeArtifactFocus()
        }
    }

    // MARK: - Document Detail

    private func documentDetail(_ doc: Document) -> some View {
        let effectiveTab = Self.clampedSelectedTab(selectedTab, for: doc)
        // Tab bar sits at the very top (matching every other pane header).
        // The attribute strip moved below the tabs and now lives *inside* the
        // Content tab only — it described the document, which is the Content
        // tab's concern, and it shouldn't crowd the Knowledge Graph /
        // Citations / Info tabs. (#1228)
        // While the image editor is open the inspector shows ONLY the edit
        // steps (Daniel, 2026-09-01). `.edits` IS edit mode — `EditorView`
        // derives `isEditing` from this same scene value — so the section bar
        // and the facet picker would be offering to walk away from a canvas
        // that is mid-edit, with the chain the only thing that applies. The
        // way out is the editor's own Done button, which returns to Content.
        let isEditingImage = effectiveTab == .edits
        return VStack(spacing: 0) {
            if !isEditingImage {
                sectionBar
                facetPicker(for: doc, selectedTab: effectiveTab)
            }
            Divider()
            tabContent(for: doc, selectedTab: effectiveTab)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .frame(maxHeight: .infinity)
        .onChange(of: doc.id, initial: true) { _, _ in
            let clamped = Self.clampedSelectedTab(selectedTab, for: doc)
            if selectedTab != clamped {
                selectedTab = clamped
            }
        }
    }

    // MARK: - Empty State

    private var emptyState: some View {
        PaneEmptyState.inspector.view
    }

    /// The entity arm, with the library's claim store injected so the digest's
    /// statements load through the observable data layer (spec: F3). Store
    /// resolved from THIS view's own `@Environment` (#5098; used to reach
    /// `LibraryManager.shared.globalLibrary?.claimStore`, the singleton this
    /// view is presented for one specific library to avoid) — if no library
    /// is open the digest falls back to a direct fetch rather than trapping.
    @ViewBuilder
    private func entityArm(_ entityId: String) -> some View {
        let arm = EntityInspectorArm(entityId: entityId, entityService: entityService) {
            await entityStore?.entityGone(entityId, focus: kgFocusState)
        }
        if let claimStore {
            arm.environment(claimStore)
        } else {
            arm
        }
    }

    // MARK: - Which arm

    /// Which inspector arm to show. A shown document wins (an entity focused
    /// alongside it routes to that document's Entities tab, not away from it);
    /// with no document but a focused entity, the entity arm; otherwise the empty
    /// state. Pure so the rule is testable without a rendered inspector.
    /// (spec: kg-entity-inspector, kg.entity.select.inspector-shows-entity — F2)
    enum InspectorArm: Equatable { case document, entity, empty }

    static func inspectorArm(hasDocument: Bool, focusedEntityId: String?) -> InspectorArm {
        if hasDocument { return .document }
        return focusedEntityId != nil ? .entity : .empty
    }

    /// The inspector's entity arm: the focused entity resolved to its record and
    /// shown via `EntityDigestContent` — the same entity surface the Entities tab
    /// renders inside a document, so statements + source click-through come for
    /// free. Re-keyed on `entityId` so a focus change re-fetches and the pane
    /// belongs to the new entity. (spec: kg-entity-inspector, F2 / rekey.on-focus-change)
    private struct EntityInspectorArm: View {
        let entityId: String
        let entityService: EntityService
        /// The entity is gone from the engine (404): the owner drops it from its lists and clears the focus.
        let onGone: () async -> Void
        @State private var entity: Components.Schemas.KnowledgeEntity?
        @State private var loadFailed = false
        @State private var loadFailureReason: String?

        var body: some View {
            Group {
                if let entity {
                    EntityDigestContent(entity: entity, entityService: entityService)
                } else if loadFailed {
                    ContentUnavailableView(
                        "Entity Unavailable",
                        systemImage: "person.crop.circle.badge.exclamationmark",
                        description: Text(loadFailureReason ?? "Could not load this entity.")
                    )
                } else {
                    ProgressView()
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            }
            .task(id: entityId) {
                loadFailed = false
                loadFailureReason = nil
                entity = nil
                let libraryPath = entityService.client.currentLibraryPath ?? "no library open"
                switch await EntityArmLoad.run(entityId: entityId, libraryPath: libraryPath, fetch: {
                    try await entityService.getEntity(entityId)
                }) {
                case .loaded(let loaded): entity = loaded
                case .failed(let reason):
                    loadFailureReason = reason
                    loadFailed = true
                case .gone: await onGone()
                case .superseded: return
                }
            }
        }
    }

    // MARK: - Helpers

    private func copyToClipboard(_ text: String) {
        PlatformPasteboard.writeString(text)
    }

    private func routeArtifactFocus() {
        guard let doc = document,
              focusedArtifact.id != nil,
              focusedArtifact.documentId == doc.id else { return }
        selectedTab = .artifacts
    }
}

/// The entity arm's fetch, as a value a test can drive (#4850).
enum EntityArmLoad {
    enum Outcome {
        case loaded(Components.Schemas.KnowledgeEntity)
        /// The reason shown to the user; it names the library the request used, so a cross-library
        /// mismatch is visible instead of a bare "Entity Unavailable".
        case failed(String)
        /// The engine answered 404: the list showed an id a re-run of the names step has since replaced (#8610).
        case gone
        /// The focused entity changed again (or the arm was torn down) before the fetch returned.
        /// Not a failure: never shown as an error.
        case superseded
    }

    /// `@MainActor` so the caller's closure never leaves its isolation domain. The
    /// only caller is a `.task` on a view, and the closure it passes captures an
    /// `EntityService` and calls it — neither of which is `Sendable`. As a
    /// `nonisolated` function this compiled as "sending a non-Sendable closure",
    /// which is a data race, not a style note. Staying on the main actor costs
    /// nothing here: the fetch is a main-actor service call either way, and the
    /// outcome is assigned straight to `@State`.
    @MainActor
    static func run(
        entityId: String, libraryPath: String,
        fetch: () async throws -> Components.Schemas.KnowledgeEntity
    ) async -> Outcome {
        do {
            return .loaded(try await fetch())
        } catch {
            guard !Task.isCancelled else { return .superseded }
            if case EntityService.ServiceError.unexpectedResponse(404) = error { return .gone }
            entityInspectorArmLogger.error(
                """
                Failed to load entity \(entityId, privacy: .public) from library \
                \(libraryPath, privacy: .public): \(String(describing: error), privacy: .public)
                """
            )
            return .failed("Couldn't load this entity from \(libraryPath) — \(error.localizedDescription)")
        }
    }
}

// MARK: - Preview

#Preview("Empty") {
    let libraryManager = LibraryManager.shared
    let library = libraryManager.globalLibrary!

    DocumentInspector(document: nil)
        .libraryServiceEnvironment(library)
        .environment(KGFocusState.shared)
        .environment(ClaimFocusState.shared)
        .frame(width: 280, height: 400)
}

#Preview("With Document") {
    let libraryManager = LibraryManager.shared
    let library = libraryManager.globalLibrary!

    let mockDocument = Document(
        id: UUID().uuidString,
        parentId: nil,
        docType: .file,
        fileType: .pdf,
        name: "Sample Document.pdf",
        path: nil,
        sequence: nil,
        bbox: nil,
        status: .completed,
        metadata: [:],
        pageContent: nil,
        createdAt: Date(),
        updatedAt: Date()
    )

    DocumentInspector(document: mockDocument)
        .libraryServiceEnvironment(library)
        .environment(KGFocusState.shared)
        .environment(ClaimFocusState.shared)
        .frame(width: 280, height: 400)
}
