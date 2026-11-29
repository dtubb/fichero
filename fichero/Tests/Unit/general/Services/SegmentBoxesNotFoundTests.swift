@testable import Fichero
import Testing

/// A 404 from the segments-on-a-rendition request is a page with no such rendition, not a failure to log on every page change.
struct SegmentBoxesNotFoundTests {
    @Test("a 404 is no rendition; other failures are still failures")
    func only404IsQuiet() {
        #expect(SegmentService.isNoRendition(SegmentServiceError.unexpectedResponse(404)))
        #expect(!SegmentService.isNoRendition(SegmentServiceError.unexpectedResponse(500)))
        #expect(!SegmentService.isNoRendition(SegmentServiceError.serverError("x")))
    }
}
