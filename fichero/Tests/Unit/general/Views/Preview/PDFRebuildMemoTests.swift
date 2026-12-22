#if canImport(AppKit)
import AppKit
import PDFKit
import Testing

@testable import Fichero

/// A 30-frame pinch re-applies the same boxes at the same scale twice a frame; only a changed input rebuilds (#8285).
@MainActor
struct PDFRebuildMemoTests {
    private func key(scale: CGFloat, selected: OCRGeometryBox? = nil) -> PDFOCRBoxesKey {
        PDFOCRBoxesKey(
            boxes: [], showsBoundingBoxes: true, selected: selected, isEditing: false, pageDocumentId: "p", scale: scale
        )
    }

    @Test func repeatedAppliesAtOneScaleRebuildOnce() {
        var memo = PDFRebuildMemo<PDFOCRBoxesKey>()
        let page = PDFPage()
        var rebuilds = 0
        for _ in 0..<60 {
            if memo.isStale(key(scale: 1.5), on: page) { rebuilds += 1 }
        }
        #expect(rebuilds == 1)
    }

    @Test func aChangedScaleSelectionOrPageRebuilds() {
        var memo = PDFRebuildMemo<PDFOCRBoxesKey>()
        let page = PDFPage()
        let first = memo.isStale(key(scale: 1), on: page)
        let zoomed = memo.isStale(key(scale: 2), on: page)
        let same = memo.isStale(key(scale: 2), on: page)
        let otherPage = memo.isStale(key(scale: 2), on: PDFPage())
        #expect(first && zoomed && !same && otherPage)
    }

    @Test func regionMarksRebuildOnlyWhenTheyChange() {
        var memo = PDFRebuildMemo<[AnnotationMark]>()
        let page = PDFPage()
        let marks = [AnnotationMark(id: "a", kind: .highlight, rect: [0, 0, 0.5, 0.5])]
        let first = memo.isStale(marks, on: page)
        let same = memo.isStale(marks, on: page)
        let cleared = memo.isStale([], on: page)
        #expect(first && !same && cleared)
    }
}
#endif
