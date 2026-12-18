import FicheroAPIClient
import MapKit
import SwiftUI

/// Map visualization of geo-located claims (#1267). Each claim that carries
/// a `claimGeo` point is plotted as a pin coloured by its subject entity's
/// kind, using the shared KG palette so it lines up with the Graph, Chart,
/// and Timeline views.
///
/// Asserted vs inferred locations are distinguished visually (see
/// `KGSpatial.provenance`): asserted (a precise fix from a trustworthy
/// source) renders as a solid filled pin; inferred (a coarse radius or a
/// low-trust confidence origin) renders as a dimmed open pin. Tapping a pin
/// selects its entity, cross-filtering the entity list, detail pane, and the
/// focus-neighborhood Graph view through the shared `selectedEntityId`.
///
/// Scope: honours the upstream entity-kind filter (a claim is plotted only
/// when its subject resolves to a visible entity); a "Focus" toggle narrows
/// to the selected entity's located claims. Claims with only `claimLocation`
/// text and no coordinate can't be mapped — they're counted in the header so
/// the map isn't silently partial. Degrades to an explanatory empty state
/// when no claim has spatial data yet (#1266 pending).
struct KGMapView: View {
    let entities: [Components.Schemas.KnowledgeEntity]
    @Binding var selectedEntityId: String?
    var sourceDocumentId: String?

    /// THIS surface's entity service — the library the map is ABOUT.
    ///
    /// `load()` reached for `LibraryManager.shared.globalLibrary`, which is not
    /// "the current library" but the one holding the reserved global id. Open a
    /// map on any other library and it listed the GLOBAL library's claims: no
    /// error, no pins, an empty map over a corpus full of places (Daniel,
    /// 2026-09-04). Same wrong-scope defect as #4461, and the same one the
    /// reader's Node Graph had this morning. The old lookup stays as the
    /// fallback for hosts that inject no service.
    @Environment(EntityService.self) private var entityService: EntityService?
    @Environment(ClaimSourceNavigationState.self) private var claimSourceNavigationState: ClaimSourceNavigationState?

    @State private var claims: [Components.Schemas.KnowledgeClaim] = []
    @State private var isLoading = false
    @State private var loadError: String?
    @State private var focusOnSelection = false
    /// Off by default: only places the sources name are pinned. Geocoded and
    /// coarse points are inferred and stay hidden until this is on (#6776).
    @State private var showInferred = false
    @State private var openedPlaceId: String?
    @State private var cameraPosition: MapCameraPosition = .automatic

    var body: some View {
        VStack(spacing: 0) {
            header
            Divider()
            content
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color(.controlBackgroundColor))
        .task { await load() }
    }

    // MARK: - Header

    private var header: some View {
        HStack(spacing: 12) {
            Text("Map")
                .font(.headline)
            Text(countText)
                .font(.caption)
                .foregroundStyle(.secondary)
            Spacer(minLength: 0)
            provenanceLegend
            Toggle("Show Inferred", isOn: $showInferred)
                .toggleStyle(.switch)
                .controlSize(.mini)
                .help("Also pin places a geocoder or a coarse guess supplied, drawn open")
                .accessibilityIdentifier("kgMap.showInferred")
            if selectedEntityId != nil {
                Toggle("Focus", isOn: $focusOnSelection)
                    .toggleStyle(.switch)
                    .controlSize(.mini)
                    .help("Show only the selected entity's located claims")
            }
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
    }

    private var countText: String {
        var text = "\(mapPlaces.places.count) places · \(unmappedInScopeCount) unmapped"
        if mapPlaces.hiddenInferredCount > 0 {
            text += " · \(mapPlaces.hiddenInferredCount) inferred hidden"
        }
        if claims.count >= Self.claimLimit { text += " · first \(Self.claimLimit) statements" }
        return text
    }

    private static let claimLimit = 500

    private var provenanceLegend: some View {
        HStack(spacing: 10) {
            HStack(spacing: 4) {
                Image(systemName: "mappin.circle.fill").font(.caption2).foregroundStyle(.secondary)
                Text("Asserted").font(.caption2).foregroundStyle(.secondary)
            }
            HStack(spacing: 4) {
                Image(systemName: "mappin.circle").font(.caption2).foregroundStyle(.secondary)
                Text("Inferred").font(.caption2).foregroundStyle(.secondary)
            }
        }
    }

    // MARK: - Content states

    @ViewBuilder
    private var content: some View {
        if isLoading {
            ProgressView("Loading map…")
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if let loadError {
            errorState(loadError)
        } else if mapPlaces.places.isEmpty && mapPlaces.unplaced.isEmpty {
            emptyState
        } else {
            HStack(spacing: 0) {
                map
                if !unplacedNames.isEmpty {
                    Divider()
                    unplacedPanel
                }
            }
        }
    }

    /// The places this map could NOT plot, listed rather than counted.
    ///
    /// They are never approximated onto the map. A pin is a claim about where
    /// something was, and a manuscript reader has no way to discover that a
    /// confident-looking one was a guess — the same rule the claim-source
    /// highlight follows.
    private var unplacedPanel: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("Unplaced")
                .font(.caption)
                .foregroundStyle(.secondary)
            Text("Named in the text, with no coordinate to plot")
                .font(.caption2)
                .foregroundStyle(.tertiary)
                .fixedSize(horizontal: false, vertical: true)
            List(unplacedNames, id: \.self) { name in
                Label(name, systemImage: "mappin.slash")
                    .font(.callout)
                    .lineLimit(1)
                    .help(name)
            }
            .listStyle(.inset)
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 8)
        .frame(width: 200)
        .accessibilityIdentifier("kgMap.unplaced")
    }

    private var emptyState: some View {
        ContentUnavailableView {
            Label("No mapped claims", systemImage: "mappin.slash")
        } description: {
            Text(claims.isEmpty
                    ? "Claims will appear here once extraction has run"
                    : "Claims need coordinates (claimGeo) to plot on the map")
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private func errorState(_ message: String) -> some View {
        ContentUnavailableView {
            Label("Couldn't load map", systemImage: "exclamationmark.triangle")
        } description: {
            Text(message)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    // MARK: - Map

    private var map: some View {
        Map(position: $cameraPosition) {
            ForEach(mapPlaces.places) { place in
                Annotation(place.label, coordinate: place.coordinate) {
                    pin(for: place)
                        .onTapGesture { openedPlaceId = place.id }
                        .popover(isPresented: popoverBinding(for: place.id)) { statements(at: place) }
                }
            }
        }
        .mapStyle(.standard(elevation: .flat))
    }

    private func popoverBinding(for id: String) -> Binding<Bool> {
        Binding(get: { openedPlaceId == id }, set: { if !$0, openedPlaceId == id { openedPlaceId = nil } })
    }

    /// The statements behind a pin; a row opens that statement and its passage.
    private func statements(at place: KGMapPlaces.Place) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(place.label).font(.headline)
            List(Array(place.claims.enumerated()), id: \.offset) { _, claim in
                Button { open(claim) } label: {
                    Text(claim.text).lineLimit(2).frame(maxWidth: .infinity, alignment: .leading)
                }
                .buttonStyle(.plain)
            }
            .listStyle(.inset)
        }
        .padding(10)
        .frame(width: 320, height: min(300, CGFloat(60 + 44 * place.claims.count)))
        .accessibilityIdentifier("kgMap.statements")
    }

    /// Select the claim's entity and open its statement in the Reader AND the
    /// Preview, the way the Claims lens does.
    private func open(_ claim: Components.Schemas.KnowledgeClaim) {
        if let entityId = claim.subjectEntityId ?? (claim.entityIds ?? []).first {
            selectedEntityId = entityId
        }
        if let request = ClaimSourceRequest.request(for: claim, destination: .both) {
            claimSourceNavigationState?.request(request)
        }
    }

    private func pin(for place: KGMapPlaces.Place) -> some View {
        let primary = place.claims.lazy.compactMap { $0.subjectEntityId ?? ($0.entityIds ?? []).first }.first
        let isSelected = primary != nil && primary == selectedEntityId
        return Image(systemName: place.provenance == .asserted ? "mappin.circle.fill" : "mappin.circle")
            .font(.system(size: isSelected ? 28 : 20))
            .foregroundStyle(kgEntityColor(for: primary.flatMap { entityKindById[$0] }))
            .opacity(place.provenance == .inferred ? 0.6 : 1.0)
            .background(
                Circle()
                    .fill(Color(.windowBackgroundColor))
                    .padding(2)
            )
            .overlay(
                Circle()
                    .stroke(Color.accentColor, lineWidth: isSelected ? 2 : 0)
            )
            .help(place.claims.count > 1 ? "\(place.label) · \(place.claims.count) statements" : place.label)
    }

    // MARK: - Data

    private var entityKindById: [String: Components.Schemas.EntityTypeOutput] {
        var map: [String: Components.Schemas.EntityTypeOutput] = [:]
        for entity in entities {
            if let id = entity.id { map[id] = entity.entityType }
        }
        return map
    }

    /// What the map draws: in-scope claims, inferred ones only when asked for.
    private var mapPlaces: KGMapPlaces {
        KGMapPlaces(claims: claims.filter(isInScope), showInferred: showInferred)
    }

    /// In-scope claims that name a place but have no coordinate to map.
    private var unmappedInScopeCount: Int { unplacedNames.count }

    /// The PLACES that could not be mapped, by name (never guessed onto the
    /// map: an honest panel, not a count — Daniel, 2026-09-04).
    private var unplacedNames: [String] { mapPlaces.unplaced }

    private func isInScope(_ claim: Components.Schemas.KnowledgeClaim) -> Bool {
        // `claims` are already document-scoped by listClaims(sourceDocumentId:,
        // includeDescendants:), so every loaded claim is in scope by
        // construction. The previous additional entity-overlap filter (claim's
        // entities ∩ this document's entity list) dropped every geocoded place
        // claim whose place entity wasn't in the doc-only entity list, so the
        // map always read "No mapped claims" even with geocoded data (#1471).
        // Only narrow by entity when the user explicitly focuses on a selection.
        guard focusOnSelection, let selectedEntityId else { return true }
        let ids = Set([claim.subjectEntityId].compactMap { $0 }).union(claim.entityIds ?? [])
        return ids.contains(selectedEntityId)
    }

    @MainActor
    private func load() async {
        guard let service = entityService
                ?? LibraryManager.shared.globalLibrary?.entityService else {
            loadError = "No project"
            return
        }
        isLoading = true
        loadError = nil
        defer { isLoading = false }
        do {
            claims = try await service.listClaims(
                sourceDocumentId: sourceDocumentId,
                includeDescendants: sourceDocumentId != nil,
                limit: Self.claimLimit
            )
            // Reframe to fit the freshly-loaded pins.
            cameraPosition = .automatic
        } catch {
            loadError = error.localizedDescription
        }
    }
}
