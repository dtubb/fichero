import FicheroAPIClient
import SwiftUI

/// The Preview's double-click popover (`preview.segment.double-click-popover`): the segment's picture
/// large, its reading below, editable -- one row of the Lines mode, the same view.
struct ReaderLinePopover: View {
    let segmentId: String
    let documentId: String

    @Environment(SegmentService.self) private var segmentService: SegmentService?

    var body: some View {
        Group {
            if let segmentService, let row = Self.row(segmentId: segmentId, documentId: documentId,
                                                       store: SegmentStore.shared(for: segmentService)) {
                row
            } else {
                Text("This segment cannot be read here.").font(.callout).foregroundStyle(.secondary).padding()
            }
        }
        .frame(minWidth: 320, idealWidth: 520, maxWidth: 720)
    }

    /// The row the popover shows: the Lines mode's row for that segment, at the popover's zoom.
    @MainActor
    static func row(segmentId: String, documentId: String, store: SegmentStore) -> ReaderLineRow? {
        guard let segment = store.segments(documentId: documentId).first(where: { $0.id == segmentId }) else { return nil }
        return ReaderLineRow(
            segment: segment, direction: store.direction(of: segmentId, documentId: documentId),
            zoom: ReaderLines.popoverZoom
        )
    }
}

#Preview("Segment that cannot be read here") {
    ReaderLinePopover(segmentId: "segment-1", documentId: "document-1")
}
