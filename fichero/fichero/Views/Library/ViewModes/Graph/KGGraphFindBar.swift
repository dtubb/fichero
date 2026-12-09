import FicheroAPIClient
import SwiftUI

/// Find field and Back/Forward controls above the graph. Picking a match
/// refocuses the graph through `KGFocusState`, which records the focus history
/// that Back and Forward walk.
struct KGGraphFindBar: View {
    let entities: [Components.Schemas.KnowledgeEntity]
    @Environment(KGFocusState.self) private var kgFocusState
    @Environment(EntityService.self) private var entityService: EntityService?
    @State private var query = ""
    @State private var chain: [String]?
    @State private var chainError: String?

    private func name(of id: String) -> String {
        entities.first { $0.id == id }?.canonicalName ?? id
    }

    /// The previous and the current focus: the two names the chain joins.
    private var chainEnds: (from: String, current: String)? {
        guard kgFocusState.canGoBack, let current = kgFocusState.focusedEntityId else { return nil }
        let from = kgFocusState.focusHistory[kgFocusState.historyIndex - 1]
        return from == current ? nil : (from, current)
    }

    private func connect() async {
        guard let ends = chainEnds, let entityService else { return }
        chainError = nil
        do {
            let data = try await entityService.kgGraphPath(from: ends.from, to: ends.current)
            chain = try KGPathChain.decode(data).path
        } catch {
            chain = nil
            chainError = String(localized: "No chain: \(error.localizedDescription)")
        }
    }

    /// Entities whose name contains `query`, case- and diacritic-insensitive, best first
    /// (names starting with the query before the rest), at most `limit`.
    nonisolated static func matches(
        _ query: String, in entities: [(id: String, name: String)], limit: Int = 8
    ) -> [(id: String, name: String)] {
        let needle = query.trimmingCharacters(in: .whitespaces)
        guard !needle.isEmpty else { return [] }
        let options: String.CompareOptions = [.caseInsensitive, .diacriticInsensitive]
        let hits = entities.filter { $0.name.range(of: needle, options: options) != nil }
        let prefixed = hits.filter { $0.name.range(of: needle, options: options.union(.anchored)) != nil }
        let rest = hits.filter { hit in !prefixed.contains { $0.id == hit.id } }
        return Array((prefixed + rest).prefix(limit))
    }

    private var found: [(id: String, name: String)] {
        Self.matches(query, in: entities.compactMap { entity in
            entity.id.map { (id: $0, name: entity.canonicalName) }
        })
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 6) {
                Button { kgFocusState.goBack() } label: { Image(systemName: "chevron.left") }
                    .disabled(!kgFocusState.canGoBack)
                    .help("Back to the previous name")
                    .accessibilityLabel("Back")
                Button { kgFocusState.goForward() } label: { Image(systemName: "chevron.right") }
                    .disabled(!kgFocusState.canGoForward)
                    .help("Forward to the next name")
                    .accessibilityLabel("Forward")
                TextField("Find a name in the graph", text: $query)
                    .textFieldStyle(.roundedBorder)
                    .onSubmit { if let first = found.first { pick(first.id) } }
            }
            Button("How Are These Connected") { Task { await connect() } }
                .disabled(chainEnds == nil || entityService == nil)
                .help("Draws the shortest chain from the previous name to this one")
            if let chain {
                if chain.isEmpty {
                    Text("No chain joins these names.").font(.caption).foregroundStyle(.secondary)
                } else {
                    HStack(spacing: 4) {
                        ForEach(Array(chain.enumerated()), id: \.offset) { index, id in
                            if index > 0 { Image(systemName: "arrow.right").font(.caption2) }
                            Button(name(of: id)) { kgFocusState.focusEntity(entityId: id) }
                                .linkStyle()
                        }
                    }
                }
            }
            if let chainError { Text(chainError).font(.caption).foregroundStyle(.red) }
            ForEach(found, id: \.id) { hit in
                Button(hit.name) { pick(hit.id) }.linkStyle()
            }
        }
        .padding(.horizontal, 8)
        .padding(.vertical, 4)
    }

    private func pick(_ entityId: String) {
        kgFocusState.focusEntity(entityId: entityId)
        query = ""
    }
}

private extension View {
    /// `.link` on macOS; iOS has no such style, so it uses `.borderless`.
    func linkStyle() -> some View {
        #if os(macOS)
        buttonStyle(.link)
        #else
        buttonStyle(.borderless)
        #endif
    }
}

#Preview {
    KGGraphFindBar(entities: [])
        .environment(KGFocusState())
        .environment(EntityService(ficheroClient: FicheroClient(
            baseURL: EngineConfig.host, transportMode: EngineConfig.transportMode
        )))
}
