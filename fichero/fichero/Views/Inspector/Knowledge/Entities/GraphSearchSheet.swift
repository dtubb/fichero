import SwiftUI

/// Search the knowledge graph (#4604, #5725, #6770; dev tier): one field, names and statements as their own
/// rows. A name opens its mentions (the same search the entity rows use); a statement opens its page line.
struct GraphSearchSheet: View {
    let entityService: EntityService

    @Environment(\.dismiss) private var dismiss
    @Environment(EntitySearchState.self) private var entitySearchState: EntitySearchState?
    @Environment(ClaimSourceNavigationState.self) private var claimSourceNavigationState: ClaimSourceNavigationState?
    @State private var model: GraphSearchModel?
    @State private var openError: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("Search the Graph").font(.headline)
                Spacer()
                Button("Close") { dismiss() }
            }
            if let model { content(model) }
        }
        .padding()
        .frame(minWidth: 560, minHeight: 420)
        .task {
            let service = entityService
            model = GraphSearchModel(fetch: { try await service.searchKnowledgeGraph($0, limit: 50, types: ["entity", "claim"]) })
        }
        .alert("Couldn't open this", isPresented: Binding(
            get: { openError != nil }, set: { if !$0 { openError = nil } })) {
            Button("OK") { openError = nil }
        } message: { Text(openError ?? "") }
    }

    @ViewBuilder
    private func content(_ model: GraphSearchModel) -> some View {
        @Bindable var bound = model
        TextField("Names and statements", text: $bound.query)
            .textFieldStyle(.roundedBorder)
            .onSubmit { Task { await model.search() } }
            .accessibilityIdentifier("kg.graph-search.field")
        if let line = model.emptyLine {
            HStack {
                Text(line).foregroundStyle(.secondary)
                if case .failed = model.phase { Button("Try Again") { Task { await model.search() } } }
            }
            Spacer()
        } else {
            List {
                if !model.names.isEmpty {
                    Section("Names") { ForEach(model.names) { row($0) } }
                }
                if !model.statements.isEmpty {
                    Section("Statements") { ForEach(model.statements) { row($0) } }
                }
            }
        }
    }

    private func row(_ hit: GraphSearchHit) -> some View {
        Button { Task { await open(hit) } } label: {
            VStack(alignment: .leading, spacing: 2) {
                Text(hit.title).lineLimit(2)
                if !hit.snippet.isEmpty { Text(hit.snippet).font(.caption).foregroundStyle(.secondary).lineLimit(2) }
            }
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("kg.graph-search.row.\(hit.id)")
    }

    private func open(_ hit: GraphSearchHit) async {
        switch hit.kind {
        case .name:
            entitySearchState?.request(name: hit.title, entityType: nil)
        case .statement:
            do {
                let claim = try await entityService.getClaim(hit.hitId)
                guard let request = ClaimSourceRequest.request(for: claim, destination: .both) else {
                    openError = "This statement has no page to open."
                    return
                }
                claimSourceNavigationState?.request(request)
            } catch {
                openError = "Couldn't open this statement: \(error.localizedDescription)"
            }
        }
    }
}

#Preview("Search the Graph") {
    let library = LibraryManager.shared.globalLibrary!

    GraphSearchSheet(entityService: library.entityService)
        .libraryServiceEnvironment(library)
}
