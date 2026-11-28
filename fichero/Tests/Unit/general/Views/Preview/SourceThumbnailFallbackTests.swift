@testable import Fichero
import Foundation
import Testing

/// #7101: while only the grid's thumbnail is in hand (the display image still loading, or its load failed), the
/// Source view is the live one over the thumbnail, never a picture with a disabled stand-in bar.
struct SourceThumbnailFallbackTests {
    @Test func aCachedThumbnailMountsTheLiveViewWhileTheFullImageIsHeld() {
        #expect(DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: true, failed: false) == .live(sayingUnavailable: false))
        #expect(DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: true, failed: true) == .live(sayingUnavailable: true))
        #expect(DocumentCanvas.sourceFrame(hasFullImage: true, hasThumbnail: true, failed: false) == .live(sayingUnavailable: false))
    }

    @Test func withNoPixelsAtAllTheStandInHoldsTheFrame() {
        #expect(DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: false, failed: false) == .skeleton)
        #expect(DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: false, failed: true) == .failed)
    }

    /// The live view is `ZoomableImagePreview`: its bar hands the What to Show (metadata glyph) menu its switches, so
    /// the menu is enabled, and it publishes Edit Segments to the pane head.
    @Test func theLiveViewOverTheThumbnailEnablesTheMetadataMenuAndOffersEditSegments() throws {
        let canvas = try AppSource.text("Views/Preview/DocumentCanvas.swift")
        #expect(canvas.contains("image ?? storageService.cachedThumbnailPixels(for: documentId)"))
        let live = try #require(canvas.range(of: "case .live(let sayingUnavailable):")).upperBound
        #expect(canvas[live...].prefix(700).contains("content: .imageRendered("),
                "the thumbnail is not handed to the live preview: its toolbar, overlays and Edit Segments are gone again")
        #expect(!canvas.contains("thumbnail\n                        .resizable()"), "a bare thumbnail picture is back")

        let bar = try AppSource.text("Views/Preview/ImageViewer/ZoomableImagePreviewMac+Overlays.swift")
        #expect(bar.contains("imageEnabled: imageVisibleBinding"))
        #expect(ReaderToolbar.whatToShowHasSwitches(hasTextBoxes: true, hasAnnotations: true, hasImage: true))
        let head = try AppSource.text("Views/Preview/ImageViewer/ZoomableImagePreviewMac.swift")
        #expect(head.contains("paneChrome.canEditSegments = true"))
    }
}

/// #7101: the Source bar has no Filter button that filters nothing.
struct SourceBarHasNoPlaceholderFilterTests {
    @Test func thePlaceholderFilterMenuIsGone() throws {
        let bar = try AppSource.text("Views/Reader/ReaderToolbar.swift")
        #expect(!bar.contains("No filters yet"))
        #expect(!bar.contains("previewFilterMenu"))
    }
}
