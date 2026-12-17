@testable import Fichero
import OpenAPIRuntime
import Testing

/// A 404 from the segments-on-a-rendition request is a page with no such rendition, not a failure to log on every page change.
struct SegmentBoxesNotFoundTests {
    @Test("a 404 is no rendition; other failures are still failures")
    func only404IsQuiet() {
        #expect(SegmentServiceError.unexpectedResponse(404).isNotFound)
        #expect(!SegmentServiceError.unexpectedResponse(500).isNotFound)
        #expect(!SegmentServiceError.serverError("x").isNotFound)
    }

    @Test("a segment refusal says the engine's words; a 404 stays not-found and a bare status keeps its code (#3931)")
    func refusalSaysTheEnginesWords() async {
        let body = UndocumentedPayload(body: HTTPBody(#"{"detail":"This run is locked; unlock it to change its lines."}"#))
        #expect(await SegmentServiceError.refused(409, body).errorDescription == "This run is locked; unlock it to change its lines.")
        let gone = UndocumentedPayload(body: HTTPBody(#"{"detail":"Rendition not found"}"#))
        #expect(await SegmentServiceError.refused(404, gone).isNotFound)
        #expect(await SegmentServiceError.refused(503, UndocumentedPayload()).errorDescription?.contains("503") == true)
    }
}
