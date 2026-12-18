@testable import Fichero
import OpenAPIRuntime
import XCTest

final class APIErrorTests: XCTestCase {
    func testErrorDescriptionsClassifyEachFailure() {
        XCTAssertEqual(APIError.invalidResponse.errorDescription, "Invalid response from server")
        XCTAssertEqual(APIError.badRequest("missing name").errorDescription, "Bad request: missing name")
        XCTAssertEqual(APIError.notFound("document").errorDescription, "Not found: document")
        XCTAssertEqual(APIError.serverError("offline").errorDescription, "Server error: offline")
        XCTAssertEqual(APIError.httpError(statusCode: 503, message: "busy").errorDescription, "HTTP 503: busy")
        XCTAssertTrue(APIError.connectionFailed.errorDescription?.contains("fichero serve") == true)
    }

    /// An undocumented status keeps its code and says the engine's words, else the caller's own (#3931).
    func testRefusedKeepsTheStatusAndSaysTheEnginesWords() async {
        let body = UndocumentedPayload(body: HTTPBody(#"{"detail":"This Mac is not sharing any library."}"#))
        let said = await APIError.refused(409, body, else: "Share failed").errorDescription
        XCTAssertEqual(said, "HTTP 409: This Mac is not sharing any library.")
        let bare = await APIError.refused(503, UndocumentedPayload(), else: "Share failed").errorDescription
        XCTAssertEqual(bare, "HTTP 503: Share failed")
    }

    /// A local-models refusal says the engine's words; a bare status keeps its code (#3931).
    func testLocalModelsRefusalSaysTheEnginesWords() async {
        let body = UndocumentedPayload(body: HTTPBody(#"{"detail":"The models folder is not readable."}"#))
        let said = await LocalModelsError.refused(500, body).errorDescription
        XCTAssertEqual(said, "The models folder is not readable.")
        let bare = await LocalModelsError.refused(503, UndocumentedPayload()).errorDescription
        XCTAssertEqual(bare, "Unexpected response: HTTP 503")
    }

    /// A search or model refusal says the engine's words; a bare status keeps its code (#3931).
    func testSearchAndModelRefusalsSayTheEnginesWords() async {
        func body() -> UndocumentedPayload {
            UndocumentedPayload(body: HTTPBody(#"{"detail":"This project has no search index yet."}"#))
        }
        let search = await SearchServiceError.refused(409, body()).errorDescription
        XCTAssertEqual(search, "This project has no search index yet.")
        let model = await ModelServiceError.refused(409, body()).errorDescription
        XCTAssertEqual(model, "This project has no search index yet.")
        let bareSearch = await SearchServiceError.refused(503, UndocumentedPayload()).errorDescription
        XCTAssertEqual(bareSearch, "Unexpected response: HTTP 503")
        let bareModel = await ModelServiceError.refused(503, UndocumentedPayload()).errorDescription
        XCTAssertEqual(bareModel, "Unexpected response from model service (status: 503)")
    }
}
