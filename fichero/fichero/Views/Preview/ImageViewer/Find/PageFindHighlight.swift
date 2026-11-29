import SwiftUI

/// The found boxes, washed in the find highlight over the page image. Draws nothing it is not given and takes no
/// clicks, so selection and drawing below it work as before.
struct PageFindHighlightOverlay: View {
    let boxes: [OCRGeometryBox]
    let visible: CGRect

    var body: some View {
        Canvas { context, size in
            for box in boxes {
                guard let rect = BoundingBoxGeometry.viewRect(normalized: box.bbox, in: size, visible: visible) else {
                    continue
                }
                let path = Path(roundedRect: rect, cornerRadius: 2)
                context.fill(path, with: .color(.yellow.opacity(0.35)))
                context.stroke(path, with: .color(.orange.opacity(0.8)), lineWidth: 1)
            }
        }
        .allowsHitTesting(false)
        .accessibilityLabel("^[\(boxes.count) match](inflect: true) on the page")
    }
}

#Preview("Page find highlight") {
    PageFindHighlightOverlay(
        boxes: [
            OCRGeometryBox(text: "Dear Sir,", bbox: [0.1, 0.1, 0.6, 0.05], level: "line", confidence: nil),
            OCRGeometryBox(text: "your letter of the 4th", bbox: [0.1, 0.2, 0.7, 0.05], level: "line", confidence: nil)
        ],
        visible: CGRect(x: 0, y: 0, width: 1, height: 1)
    )
    .frame(width: 300, height: 200)
    .background(Color.white)
}
