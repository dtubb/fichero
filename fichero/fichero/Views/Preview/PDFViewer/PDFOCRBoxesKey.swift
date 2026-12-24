#if canImport(AppKit)
import CoreGraphics

/// The inputs that decide every OCR-box annotation on a page (#8285).
struct PDFOCRBoxesKey: Equatable {
    let boxes: [OCRGeometryBox]
    let showsBoundingBoxes: Bool
    let selected: OCRGeometryBox?
    let isEditing: Bool
    let pageDocumentId: String?
    let scale: CGFloat
}
#endif
