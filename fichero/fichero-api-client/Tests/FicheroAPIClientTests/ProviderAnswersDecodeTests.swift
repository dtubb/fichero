@testable import FicheroAPIClient
import Foundation
import XCTest

/// The engine's real `GET /api/providers/catalog` and `GET /api/providers` answers (contract fixtures captured from
/// the route functions) decode into the generated types the Models window reads (#6588).
final class ProviderAnswersDecodeTests: XCTestCase {
    private func fixture(_ name: String) throws -> Data {
        // Walk UP to the repository root (the folder holding fichero-server) instead of counting path components.
        var dir = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        while !FileManager.default.fileExists(atPath: dir.appendingPathComponent("fichero-server").path) {
            let parent = dir.deletingLastPathComponent()
            guard parent != dir else {
                throw CocoaError(.fileNoSuchFile, userInfo: [NSFilePathErrorKey: "no fichero-server above \(#filePath)"])
            }
            dir = parent
        }
        let url = dir.appendingPathComponent("fichero-server/tests/contracts/fixtures/\(name).json")
        return try Data(contentsOf: url)
    }

    func testTheCatalogAnswerDecodes() throws {
        let body = try JSONDecoder().decode(Components.Schemas.ProviderCatalogListResponse.self, from: fixture("providers_catalog"))
        XCTAssertEqual(body.items.count, body.count)
        XCTAssertTrue(body.items.contains { $0._type == "openrouter" })
        for type in ["kraken", "yolo", "whisper", "mock"] {
            XCTAssertTrue(body.items.contains { $0._type == type }, type)
        }
    }

    func testTheProvidersAnswerDecodes() throws {
        let body = try JSONDecoder().decode(Components.Schemas.ProviderListResponse.self, from: fixture("providers_list"))
        XCTAssertEqual(Set(body.items.map(\.place)), ["this_mac", "own_machine"])
    }
}
