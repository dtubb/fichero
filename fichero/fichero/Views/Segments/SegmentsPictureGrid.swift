import SwiftUI

/// The Segments pane's STRIP and GRID (`source.segments-pane.views`, #4942): the level's segments as
/// their pictures, cut from the page by the engine, with their words beneath, in the page's order
/// (the same `ReadingOrderStore` the list shows). A click selects, as a list row does; a double click
/// opens a segment that holds others.
struct SegmentsPictureGrid: View {
    let segmentIds: [String]
    let segments: [String: Segment]
    /// Strip: one row that scrolls sideways. Grid: rows that wrap.
    let isStrip: Bool
    let selected: String?
    let pick: (String) -> Void
    let open: (String) -> Void
    let opens: (String) -> Bool
    /// Each segment's region hue and shade (`RegionColours.tones`): the swatch beside its words is the colour
    /// its box is drawn in, as the list's rows carry it (#5426).
    var tones: [String: RegionColours.Tone] = [:]

    @Environment(SegmentService.self) private var segmentService: SegmentService?
    @State private var pictures: [String: PlatformImage] = [:]

    /// A segment's resolved direction, from its page's text (#5199).
    private func direction(of id: String) -> String? {
        guard let segmentService, let documentId = segments[id]?.documentId else { return nil }
        return SegmentStore.shared(for: segmentService).direction(of: id, documentId: documentId)
    }

    /// The segment's flag from the teacher-line check, read from the one store the list reads (#5446).
    private func flag(of id: String) -> FlaggedLines.Line? {
        guard let segmentService, let documentId = segments[id]?.documentId else { return nil }
        return FlaggedLineStore.shared(for: segmentService).flag(segmentId: id, documentId: documentId)
    }

    /// The page a picture's segment verbs act on: its segment's page; nil while the segment is not loaded.
    static func verbsPage(of id: String, in segments: [String: Segment]) -> String? { segments[id]?.documentId }

    var body: some View {
        ScrollView(isStrip ? .horizontal : .vertical) {
            if isStrip {
                LazyHStack(alignment: .top, spacing: 8) { cells }.padding(8)
            } else {
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 140), spacing: 8)], spacing: 8) { cells }.padding(8)
            }
        }
    }

    private var cells: some View {
        ForEach(Array(segmentIds.enumerated()), id: \.element) { index, id in
            cell(id, at: index)
        }
    }

    private func cell(_ id: String, at index: Int) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Group {
                if let image = pictures[id] {
                    Image(platformImage: image).resizable().scaledToFit()
                } else {
                    Rectangle().fill(.quaternary)
                        .overlay { Image(systemName: "photo").foregroundStyle(.secondary) }
                }
            }
            .frame(width: 140, height: 90)
            .clipShape(RoundedRectangle(cornerRadius: 4))
            // A line the teacher-line check flagged (#5446), as the list marks it.
            .overlay(alignment: .topTrailing) {
                if let line = flag(of: id) { FlaggedLineMark(line: line).padding(4) }
            }
            HStack(alignment: .firstTextBaseline, spacing: 4) {
                Circle()
                    .fill(SelectionStyle.regionSwatch(tones[id]))
                    .frame(width: 8, height: 8)
                    .accessibilityHidden(true)
                Text(SegmentsPane.rowLabel(segments[id], at: index, direction: direction(of: id)))
                    .font(BundledFonts.shared.font(.caption)).lineLimit(2)
            }
            .frame(width: 140, alignment: .leading)
            if opens(id) {
                Text("Double-click to open").font(.caption2).foregroundStyle(.tertiary)
            }
        }
        .padding(4)
        .background(selected == id ? Color.accentColor.opacity(0.2) : .clear, in: RoundedRectangle(cornerRadius: 6))
        .contentShape(Rectangle())
        .onTapGesture(count: 2) { if opens(id) { open(id) } }
        .onTapGesture { pick(id) }
        // A second route to Open, for touch (iPad has no double-click) and for the keyboard-less.
        .contextMenu {
            if opens(id) { OpenSegmentMenuItem(target: openTarget(id)) }
            // The segment verbs every list offers (Convert to Region, Join, Move Into…), the one shared menu
            // (`source.editor.segment-verbs-are-the-same-everywhere`; the owner, 2026-11-28: no Convert to Region here).
            if let documentId = Self.verbsPage(of: id, in: segments) {
                SegmentVerbMenu(ids: [id], documentId: documentId)
            } else {
                RunStepOnSegmentsMenu(ids: [id])
            }
        }
        // Page › Segments › Open on the selected picture (#5652), the same item as its menu.
        .focusedSceneValue(\.lineVerbs, selected == id ? openTarget(id) : nil)
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(selected == id ? [.isButton, .isSelected] : .isButton)
        .task(id: id) { await load(id) }
    }

    /// A picture's segment, with Open when it holds others.
    private func openTarget(_ id: String) -> LineVerbsTarget {
        var target = LineVerbsTarget(segment: segments[id])
        if opens(id) { target.open = { open(id) } }
        return target
    }

    private func load(_ id: String) async {
        guard pictures[id] == nil, let segmentService,
              let data = try? await SegmentPictureService(client: segmentService.client).picture(segmentId: id),
              let image = PlatformImage(data: data) else { return }
        pictures[id] = image
    }
}

#if DEBUG
#Preview("Segments grid — three regions, the first selected") {
    let ids = ["r1", "r2", "r3"]
    SegmentsPictureGrid(
        segmentIds: ids, segments: [:], isStrip: false, selected: "r1",
        pick: { _ in }, open: { _ in }, opens: { $0 == "r1" },
        tones: ["r1": .init(hue: 0, strength: 1), "r2": .init(hue: 1, strength: 1), "r3": .init(hue: 2, strength: 1)]
    )
    .frame(width: 480, height: 260)
}
#endif
