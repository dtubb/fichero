@testable import Fichero
import Foundation
import Testing

/// `engine.silent.originals-unreachable-shows-thumbnail` (#6306): when the thumbnail stands in for an original that
/// could not be read, the preview marks it "Small copy", so a person can tell the small copy from the page; a
/// thumbnail shown while the original still loads, the original itself, and no pixels at all are not marked.
struct SmallCopyBadgeTests {
    @Test("only the thumbnail standing in for a failed original is marked as the small copy")
    func onlyTheStandInIsMarked() {
        #expect(DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: true, failed: true).marksSmallCopy)
        #expect(!DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: true, failed: false).marksSmallCopy)
        #expect(!DocumentCanvas.sourceFrame(hasFullImage: true, hasThumbnail: true, failed: false).marksSmallCopy)
        #expect(!DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: false, failed: true).marksSmallCopy)
        #expect(!DocumentCanvas.sourceFrame(hasFullImage: false, hasThumbnail: false, failed: false).marksSmallCopy)
    }
}
