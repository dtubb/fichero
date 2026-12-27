import FicheroAPIClient
import SwiftUI

/// A researcher-focused view providing a clean digest of entities and their
/// provenance across the library. Unlike the OntologyBrowser, this view
/// prioritizes readability and a "published" feel over curation tools.
struct EntityDigestView: View {
    @Environment(EntityStore.self) private var entityStore
    @Environment(EntityService.self) private var entityService
    @State private var selectedEntityId: String?
    @State private var selectedEntityIds: Set<String> = []
    @State private var searchText = ""
    @State private var entities: [Components.Schemas.KnowledgeEntity] = []
    @State private var claimCounts: [String: Int] = [:]
    @State private var isLoading = false
    @State private var loadError: String?
    @State private var entitiesToDelete: [Components.Schemas.KnowledgeEntity] = []
    @State private var showingDeleteConfirmation = false
    @State private var searchFailure: FailureAlertPrompt?

    var body: some View {
        HStack(spacing: 0) {
            // Column 1: The Entity Index
            entityIndexSidebar
                .frame(width: 300)

            Divider()

            // Column 2: The Entity Digest
            if let entityId = selectedEntityId,
               let entity = entities.first(where: { $0.id == entityId }) {
                EntityDigestContent(
                    entity: entity,
                    entityService: entityService
                )
                .frame(maxWidth: .infinity)
            } else {
                emptyState
                    .frame(maxWidth: .infinity)
            }
        }
        .task {
            await loadEntities()
        }
        .onChange(of: searchText) { _, _ in
            Task { await searchEntities() }
        }
        .failureAlert($searchFailure)
        .alert("Delete Entities?", isPresented: $showingDeleteConfirmation) {
            Button("Cancel", role: .cancel) {
                entitiesToDelete = []
            }
            Button("Delete", role: .destructive) {
                let selection = entitiesToDelete
                if !selection.isEmpty {
                    Task { await deleteSelectedEntities(selection) }
                }
            }
        } message: {
            if entitiesToDelete.count == 1, let entity = entitiesToDelete.first {
                Text("Are you sure you want to delete \"\(entity.canonicalName)\"? This action cannot be undone.")
            } else if !entitiesToDelete.isEmpty {
                Text(
                    "Are you sure you want to delete \(entitiesToDelete.count) entities? This action cannot be undone."
                )
            }
        }
    }

    private var entityIndexSidebar: some View {
        VStack(spacing: 0) {
            // Search Header
            HStack {
                Image(systemName: "magnifyingglass")
                    .foregroundStyle(.secondary)
                TextField("Search index...", text: $searchText)
                    .textFieldStyle(.plain)
                Spacer()
                Button(role: .destructive) {
                    promptDeleteSelectedEntities()
                } label: {
                    Image(systemName: "trash")
                }
                .buttonStyle(.borderless)
                .disabled(selectedEntityIds.isEmpty)
                .help("Delete selected entities")
                .accessibilityLabel("Delete Selected Entities")
            }
            .padding(12)
            .background(Color(.controlBackgroundColor))

            Divider()

            // Entity List
            List(selection: $selectedEntityIds) {
                // Spinner only before FIRST content — refreshes splice in place
                // (stale-while-revalidate, 2026-08-20 flash sweep).
                if isLoading && entities.isEmpty {
                    HStack {
                        Spacer()
                        ProgressView()
                        Spacer()
                    }
                    .listRowBackground(Color.clear)
                } else if let error = loadError {
                    Text(error)
                        .font(.caption)
                        .foregroundStyle(.red)
                        .padding()
                        .listRowBackground(Color.clear)
                } else {
                    ForEach(entities, id: \.id) { entity in
                        indexRow(entity)
                            .tag(entity.id ?? "")
                    }
                }
            }
            .listStyle(.sidebar)
            .onChange(of: selectedEntityIds) { _, newValue in
                selectedEntityId = newValue.first
            }
            #if os(macOS)
            .onDeleteCommand(perform: promptDeleteSelectedEntities)
            #endif
        }
    }

    private func indexRow(_ entity: Components.Schemas.KnowledgeEntity) -> some View {
        // Shares the canonical EntityRow renderer in its `.digest`
        // presentation so the researcher index and the OntologyBrowser
        // sidebar stay on one code path (#1690).
        EntityRow(
            entity: entity,
            claimCount: claimCounts[entity.id ?? ""] ?? 0,
            style: .digest
        )
        .contentShape(Rectangle())
        .contextMenu {
            Button(role: .destructive) {
                if selectedEntityIds.contains(entity.id ?? "") {
                    promptDeleteSelectedEntities()
                } else {
                    confirmDelete([entity])
                }
            } label: {
                Label("Delete", systemImage: "trash")
            }
        }
    }

    private var emptyState: some View {
        ContentUnavailableView {
            Label("No Entity Selected", systemImage: "book.closed")
        } description: {
            Text("Browse the index to see reconstructed biographies and source annotations.")
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private func loadEntities() async {
        isLoading = true
        loadError = nil
        defer { isLoading = false }

        do {
            // Use LibraryManager for the service if not provided via environment
            let service = entityService
            async let entityList = service.listEntities(limit: 500)
            async let counts = service.fetchClaimCounts()
            entities = try await entityList
            claimCounts = (try? await counts) ?? [:]
            let validIds = Set(entities.compactMap(\.id))
            selectedEntityIds = selectedEntityIds.intersection(validIds)
            selectedEntityId = selectedEntityIds.first
        } catch {
            loadError = error.localizedDescription
        }
    }

    private func searchEntities() async {
        guard !searchText.isEmpty else {
            await loadEntities()
            return
        }
        do {
            entities = try await entityService.listEntities(query: searchText, limit: 500)
            let validIds = Set(entities.compactMap(\.id))
            selectedEntityIds = selectedEntityIds.intersection(validIds)
            selectedEntityId = selectedEntityIds.first
        } catch {
            // The list shown stays as it was; the alert says why the search did not run.
            searchFailure = .failed("The search could not run", object: "\"\(searchText)\"", error: error)
        }
    }

    private func promptDeleteSelectedEntities() {
        let selection = entities.filter { entity in
            guard let id = entity.id else { return false }
            return selectedEntityIds.contains(id)
        }
        confirmDelete(selection)
    }

    /// Prompt to delete a specific set of entities (e.g. a right-clicked row
    /// that isn't part of the current multi-selection).
    private func confirmDelete(_ entities: [Components.Schemas.KnowledgeEntity]) {
        guard !entities.isEmpty else { return }
        entitiesToDelete = entities
        showingDeleteConfirmation = true
    }

    private func deleteSelectedEntities(_ selection: [Components.Schemas.KnowledgeEntity]) async {
        let ids = selection.compactMap(\.id)
        guard !ids.isEmpty else { return }
        do {
            try await entityStore.delete(entityIds: ids)
            selectedEntityIds.subtract(ids)
            selectedEntityId = selectedEntityIds.first
            entitiesToDelete = []
            showingDeleteConfirmation = false
            await loadEntities()
        } catch {
            loadError = error.localizedDescription
        }
    }
}
