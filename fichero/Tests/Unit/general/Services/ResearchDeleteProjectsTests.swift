@testable import Fichero
import FicheroAPIClient
import XCTest

/// A failed project delete is shown, not swallowed (the same `error` surface a
/// failed create uses, #1614), and only the projects the engine deleted leave
/// the caller's selection. Only the transport is stubbed.
@MainActor
final class ResearchDeleteProjectsTests: XCTestCase {
    override func setUp() {
        super.setUp()
        setenv("FICHERO_AUTH_TOKEN", "test-token", 1)
        ActivityMockTransport.reset([])
    }

    private func service() -> ResearchService {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ActivityMockTransport.self]
        let client = FicheroClient(
            baseURL: URL(string: "https://127.0.0.1:8765")!,
            libraryPath: "/tmp/ResearchDeleteProjectsTests.fichero",
            session: URLSession(configuration: configuration)
        )
        return ResearchService(ficheroClient: client)
    }

    func testFailedDeleteSetsErrorAndIsNotReportedDeleted() async {
        let research = service()
        let deleted = await research.deleteProjects(ids: ["p1", "p2"])
        XCTAssertTrue(deleted.isEmpty, "A refused delete must not count as deleted")
        XCTAssertNotNil(research.error, "A refused delete must reach the user, not vanish")
    }

    func testSuccessfulDeleteIsReportedAndLeavesNoError() async {
        ActivityMockTransport.reset([
            ActivityStubbedResponse(
                pathSuffix: "/api/research/projects/p1",
                method: "DELETE",
                status: 200,
                body: Data(#"{"status":"deleted","id":"p1"}"#.utf8)
            )
        ])
        let research = service()
        let deleted = await research.deleteProjects(ids: ["p1"])
        XCTAssertEqual(deleted, ["p1"])
        XCTAssertNil(research.error)
    }
}
