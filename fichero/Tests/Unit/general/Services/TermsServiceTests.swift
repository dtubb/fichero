@testable import Fichero
import XCTest

final class TermsServiceTests: XCTestCase {
    func testTermsServiceCallsTheVocabularyAndConcordanceOperations() throws {
        let url = try AppSource.root().appendingPathComponent("Services/TermsService.swift")
        let source = try String(contentsOf: url, encoding: .utf8)

        XCTAssertTrue(source.contains("client.api.termsVocabulary"))
        XCTAssertTrue(source.contains("client.api.termsConcordance"))
    }
}
