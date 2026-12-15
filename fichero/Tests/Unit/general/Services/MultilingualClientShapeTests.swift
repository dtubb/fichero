@testable import Fichero
import Foundation
import XCTest

/// The multilingual calls in `EntityService+Claims.swift` send the field and query names the engine's
/// OpenAPI document declares (#7819): `source_language` on claims, `entity_type`/`limit` on entity
/// search, `stemming` on normalize, a required `language` on transliterate, and no `languages` field.
@MainActor
final class MultilingualClientShapeTests: XCTestCase {
    private func source() throws -> String {
        try String(
            contentsOf: AppSource.root().appendingPathComponent("Services/EntityService+Claims.swift"),
            encoding: .utf8
        )
    }

    private func openAPI() throws -> [String: Any] {
        let url = try AppSource.root()
            .deletingLastPathComponent()
            .appendingPathComponent("fichero-api-client/Sources/FicheroAPIClient/openapi.json")
        let object = try JSONSerialization.jsonObject(with: Data(contentsOf: url))
        return try XCTUnwrap(object as? [String: Any])
    }

    private func properties(_ schema: String) throws -> Set<String> {
        let schemas = try XCTUnwrap((try openAPI()["components"] as? [String: Any])?["schemas"] as? [String: Any])
        let body = try XCTUnwrap(schemas[schema] as? [String: Any])
        return Set(((body["properties"] as? [String: Any]) ?? [:]).keys)
    }

    func testClaimsQueryUsesSourceLanguage() throws {
        let paths = try XCTUnwrap(try openAPI()["paths"] as? [String: Any])
        let get = try XCTUnwrap((paths["/api/multilingual/claims"] as? [String: Any])?["get"] as? [String: Any])
        let names = ((get["parameters"] as? [[String: Any]]) ?? []).compactMap { $0["name"] as? String }
        XCTAssertTrue(names.contains("source_language"))
        XCTAssertTrue(try source().contains("URLQueryItem(name: \"source_language\""))
    }

    func testSearchBodyHasNoStaleLanguagesField() throws {
        XCTAssertEqual(try properties("CrossLanguageSearchRequest"), ["query", "entity_type", "limit"])
        let text = try source()
        XCTAssertFalse(text.contains("\"languages\""))
        XCTAssertTrue(text.contains("body[\"entity_type\"]"))
    }

    func testNormalizeSendsStemming() throws {
        XCTAssertTrue(try properties("NormalizeRequest").contains("stemming"))
        XCTAssertTrue(try source().contains("\"stemming\": stemming"))
    }

    func testTransliterateRequiresLanguage() throws {
        XCTAssertTrue(try properties("TransliterationRequest").contains("language"))
        XCTAssertTrue(try source().contains("transliterateMultilingualText(_ text: String, language: String)"))
    }
}
