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
    /// the menu is enabled, and its head offers Edit Segments. The inert stand-in bar is mounted only without it.
    @Test func overAThumbnailTheRealBarIsUpNotTheStandIn() {
        #expect(!DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: true, failed: false).showsStandInBar)
        #expect(!DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: true, failed: true).showsStandInBar)
        #expect(DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: false, failed: false).showsStandInBar)
        #expect(DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: false, failed: true).showsStandInBar)
        #expect(SourceShowSwitches(wordBoxes: .constant(true), annotations: .constant(true), image: .constant(true)).hasSwitches)
    }
}
