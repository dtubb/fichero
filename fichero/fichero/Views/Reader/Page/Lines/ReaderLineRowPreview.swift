import FicheroAPIClient
import SwiftUI

#if DEBUG
#Preview("Lines: a Syriac line and a vertical Chinese line") {
    let anchor = SourceAnchorValue(generated: Components.Schemas.SourceAnchorOutput(documentId: "p1"))
    let syriac = Segment(
        id: "l1", provisional: false, documentId: "p1", passId: "p", kind: "line", kindRaw: nil,
        parentSegmentId: nil, provenanceKind: .externalImport, anchor: anchor, baseline: nil,
        text: "ܐܒܪܗܡ ܐܘܠܕ ܠܐܝܣܚܩ", confidence: nil, sourceArtifactId: nil, boxIndex: 0, pageIndex: nil, metadata: nil
    )
    var chinese = syriac
    chinese.id = "l2"
    chinese.text = "登庸九年"
    return VStack(alignment: .leading, spacing: 12) {
        ReaderLineRow(segment: syriac, direction: "rtl", zoom: 1.2, isSelected: true)
        ReaderLineRow(segment: chinese, direction: "ttb", zoom: 1.2)
    }
    .padding()
    .frame(width: 480)
}
#endif
