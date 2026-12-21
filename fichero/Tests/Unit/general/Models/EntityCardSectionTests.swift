@testable import Fichero
import XCTest

/// The card's taxonomy lines (#7936): a proposal reads as proposed, a rejection does not appear.
final class EntityCardSectionTests: XCTestCase {
    func testKindsWordAndCategoriesWithTheirState() {
        let lines = EntityCardSection.lines(
            kinds: ["object"], sourceWord: "casulla",
            memberships: [("Chasubles", "accepted"), ("Albs", "proposed"), ("Lamps", "rejected")])
        XCTAssertEqual(lines, ["Kind: object", "Sources' word: casulla", "Category: Chasubles", "Category: Albs (proposed)"])
    }

    func testNothingKnownIsNoLines() {
        XCTAssertEqual(EntityCardSection.lines(kinds: [], sourceWord: nil, memberships: []), [])
    }
}
