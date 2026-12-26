import SwiftUI

/// The Inspector's drawing verbs on the selected segment (#7083): Add Line on a region, Add Word on a line (the polygon tool
/// armed at that level, the shape going into the segment it is drawn in), and Change Kind (region ↔ line ↔ word, one
/// `segment.convert_level`, one ⌘Z).
struct InspectorDrawVerbsView: View {
    let selected: [Segment]
    let documentId: String
    /// Why Change Kind did not happen, said by the host under its head; nil after one did.
    var onNote: (String?) -> Void = { _ in }

    @Environment(WindowState.self) private var windowState: WindowState?
    @Environment(SegmentService.self) private var segmentService: SegmentService?
    @Environment(ActionStore.self) private var actionStore: ActionStore?
    @Environment(WindowSteps.self) private var windowSteps: WindowSteps?

    var body: some View {
        if let level = SegmentShapes.addLevel(for: selected) {
            Button(level == .word ? "Add Word" : "Add Line") { windowState?.armDraw(level) }
                .buttonStyle(.borderless)
                .fixedSize()  // one line at any Inspector width (#8320)
                .font(.caption)
                .help("Draw a \(level.rawValue) inside the selected \(selected.first?.kind.lowercased() ?? "segment")")
        }
        if SegmentShapes.offersChangeKind(selected) {
            Menu("Change Kind") {
                ForEach(SegmentShapes.changeKinds(for: selected), id: \.self) { kind in
                    Button(SegmentShapes.kindTitle(kind)) { change(to: kind) }
                }
                // A region's type: one `segment.update_many` setting its kind_raw, one ⌘Z (#8402).
                let types = SegmentShapes.regionTypeChoices(for: selected, types: regionTypes)
                if !types.isEmpty {
                    Divider()
                    ForEach(types) { type in
                        Button(type.label) { changeType(to: type.label) }
                    }
                }
            }
            .menuStyle(.button)
            .buttonStyle(.borderless)
            .fixedSize()
            .font(.caption)
            .help("Make the selection a region, a line or a word")
        }
    }

    /// The page's region types, loaded by the store with the segments (`SegmentStore.regionTypesByDocument`).
    private var regionTypes: [RegionTypeChoice] {
        guard let segmentService else { return [] }
        return SegmentStore.shared(for: segmentService).regionTypesByDocument[documentId] ?? []
    }

    private func change(to kind: String) {
        guard let segmentService else { return }
        let store = SegmentStore.shared(for: segmentService)
        let chosen = selected
        let parent = kind == "word"
            ? SegmentShapes.wordParent(forSelection: chosen, among: store.workingSegments(documentId: documentId)) : nil
        run(SegmentEdit.convertLevel(chosen, to: kind, parent: parent), name: "Change Kind")
    }

    private func changeType(to label: String) {
        run(SegmentEdit.set(.type(label), on: selected), name: "Change Type")
    }

    /// Runs one refused-or-built call through the one runner every Change Kind and Change Type choice shares.
    private func run(_ built: Result<SegmentEdit.Call, SegmentEdit.Refusal>, name: String) {
        guard let segmentService, let actionsService = actionStore?.actionsService else { return }
        let store = SegmentStore.shared(for: segmentService)
        let (documentId, steps, note) = (documentId, windowSteps, onNote)
        Task {
            switch built {
            case .failure(let refusal): note(SegmentMover.problem(refusal))
            case .success(let call):
                do {
                    _ = try await SegmentEditRunner(actionsService: actionsService, store: store).run(
                        call, documentId: documentId, actionName: name, steps: steps
                    )
                    note(nil)
                } catch { note("That did not happen: \(error.localizedDescription)") }
            }
        }
    }
}

#Preview("Draw verbs: a region selected") {
    InspectorDrawVerbsView(
        selected: [Segment(
            id: "r1", provisional: false, documentId: "page-1", passId: "p", kind: "region", kindRaw: nil,
            provenanceKind: .workflow, anchor: SourceAnchorValue(generated: .init(documentId: "page-1")),
            baseline: nil, text: nil, confidence: nil, language: nil, script: nil, direction: nil,
            sourceArtifactId: nil, boxIndex: nil, pageIndex: nil, metadata: nil
        )],
        documentId: "page-1"
    )
    .padding()
}
