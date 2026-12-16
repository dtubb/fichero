@testable import Fichero
import XCTest

/// What an authority candidate's match rests on is shown in words, never a bare score (#7819).
final class AuthorityCandidateEvidenceTests: XCTestCase {
    private func candidate(label: String, sourceURL: String?) -> AuthorityCandidate {
        AuthorityCandidate(
            authority: "wikidata", authorityId: "Q42", label: label, description: nil, sourceURL: sourceURL
        )
    }

    func testTheEntitysOwnNameIsSaidToBeTheSameName() {
        let evidence = candidate(label: "Douglas Adams", sourceURL: nil)
            .evidence(forName: "douglas adams", aliases: [])
        XCTAssertEqual(String(localized: evidence), "Same name")
    }

    func testAnAliasMatchIsSaidToBeAnAlias() {
        let evidence = candidate(label: "DNA", sourceURL: nil)
            .evidence(forName: "Douglas Adams", aliases: ["dna"])
        XCTAssertEqual(String(localized: evidence), "Matches an alias")
    }

    func testADifferentNameAsksThePersonToCheck() {
        let evidence = candidate(label: "Adams", sourceURL: nil)
            .evidence(forName: "Douglas Adams", aliases: [])
        XCTAssertTrue(String(localized: evidence).hasPrefix("Different name"))
    }

    func testAWikipediaHitNamesTheArticle() {
        let evidence = candidate(label: "Douglas Adams", sourceURL: "https://en.wikipedia.org/wiki/Douglas_Adams")
            .evidence(forName: "Douglas Adams", aliases: [])
        XCTAssertEqual(String(localized: evidence), "Same name; from the Wikipedia article")
    }
}
